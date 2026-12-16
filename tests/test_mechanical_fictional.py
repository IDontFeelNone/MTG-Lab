"""Compare hypothetical procedures with separately submitted fictional actions."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from card_intelligence.procedures.fictional import fictional_request
from card_intelligence.state_mana.model import Invalid
from gameplay_rules import (CardGameplaySemantics, GameplayContractError, GameState,
                            load_card_semantics, load_game_state, load_rules_snapshot)
from gameplay_rules.session import GameplaySession

FIXTURES = Path(__file__).resolve().parent / 'fixtures'
TAP = ('pebble-resource', 'make-red')


def inputs(directory='gameplay_rules', filename='game-state.json'):
    root = FIXTURES / directory
    return (load_rules_snapshot(root / 'rules-snapshot.json'),
            [load_card_semantics(p) for p in sorted(root.glob('*.semantics.json'))],
            load_game_state(root / filename))


def change(state, mutate):
    body = state.to_dict()
    body.pop('state_id')
    mutate(body)
    return GameState.create(body)


class FictionalProjection(unittest.TestCase):
    def setUp(self):
        self.rules, self.definitions, self.state = inputs()

    def project(self, state, activations=(TAP,), spell='ember-scroll'):
        return fictional_request(self.rules, self.definitions, state, actor='A',
                                 activations=activations, spell=spell)

    def test_only_selected_objects_and_no_session_actions(self):
        before = self.state.to_dict()
        with patch.object(GameplaySession, 'submit', side_effect=AssertionError):
            req = self.project(self.state)
        self.assertEqual({o['id'] for o in req['state']['objects']}, {'pebble-resource', 'ember-scroll'})
        self.assertNotIn('unobserved-library-object', json.dumps(req))
        self.assertNotIn('swift-lantern', json.dumps(req))
        req['state']['objects'].clear()
        self.assertEqual(before, self.state.to_dict())
        self.assertEqual(len(self.project(self.state)['state']['objects']), 2)

    def test_other_valid_fictional_profile_and_unbound_state_refused(self):
        with self.assertRaisesRegex(Invalid, 'UNSUPPORTED_FICTIONAL_PROFILE'):
            fictional_request(*inputs('turn_lifecycle_v1', 'initial-state.json'),
                              actor='A', activations=[TAP], spell='ember-scroll')
        with self.assertRaisesRegex(GameplayContractError, 'session_semantics_binding'):
            self.project(change(self.state, lambda b: b['objects'][0].update(
                semantics_id='sha256:' + '0' * 64)))

    def test_unsupported_selections_and_unknown_active_state_refused(self):
        for activations, spell in (([('pebble-resource', 'other')], 'ember-scroll'),
                                   ([TAP] * 7, 'ember-scroll'), ([TAP, TAP], 'ember-scroll'),
                                   ([], 'moss-plot'), ([], 'unobserved-library-object')):
            with self.subTest(activations=activations, spell=spell), self.assertRaises(Invalid):
                self.project(self.state, activations, spell)
        for mutate in (lambda b: b['objects'][0].update(knowledge='unknown'),
                       lambda b: b['objects'][1].update(zone_id='B:hand'),
                       lambda b: b['players'][0].update(life=None),
                       lambda b: b['players'][0].update(mana_pool={'green': 1}),
                       lambda b: b.update(unknown_fields=['mana_pool'])):
            with self.assertRaises(Invalid):
                self.project(change(self.state, mutate), [])

    def test_bound_but_unsupported_definition_is_not_silently_dropped(self):
        old = next(d for d in self.definitions if d.card_id == 'pebble-resource')
        body = old.to_dict()
        body.pop('semantics_id')
        body['abilities'][0]['uses_stack'] = True
        new = CardGameplaySemantics.create(body)
        self.definitions = [new if d is old else d for d in self.definitions]
        state = change(self.state, lambda b: b['objects'][0].update(semantics_id=new.identity))
        with self.assertRaisesRegex(Invalid, 'UNSUPPORTED_FICTIONAL_SEMANTICS'):
            self.project(state)


class FictionalCrossCheck(unittest.TestCase):
    def setUp(self):
        self.rules, self.definitions, self.state = inputs()

    def predict(self, state, activations=(), spell='ember-scroll'):
        from card_intelligence.procedures.reports import evaluate
        return evaluate(fictional_request(self.rules, self.definitions, state, actor='A',
                                          activations=activations, spell=spell))

    def test_activation_payment_priority_and_resolution(self):
        session = GameplaySession(self.rules, self.definitions, self.state)
        before = session.report()
        report = self.predict(session.state, [TAP])
        self.assertEqual(session.report(), before)
        self.assertEqual(report['status'], 'FEASIBLE')
        plan = report['alternatives'][0]['allocation']
        self.assertEqual({a['requirement'] for a in plan['assignments']}, {'R', 'generic'})
        self.assertEqual({a['kind'] for a in plan['assignments']}, {'R'})
        paid = sum(a['amount'] for a in plan['assignments'])

        tap = session.submit(session.action('activate_ability', 'A', object_id=TAP[0], ability_id=TAP[1]))
        self.assertEqual(tap['status'], 'LEGAL')
        self.assertEqual(session.state.stack, ())
        self.assertEqual(session.state.players[0]['mana_pool']['red'], paid)
        self.assertTrue(session.state.objects[0]['tapped'])
        cast = session.submit(session.action('cast_spell', 'A', object_id='ember-scroll'))
        self.assertEqual(cast['status'], 'LEGAL')
        self.assertEqual(cast['legality']['payment']['payment'], {'red': paid})
        self.assertEqual(session.state.players[0]['mana_pool']['red'], sum(plan['remaining'].values()))
        self.assertEqual(session.state.stack, ('ember-scroll',))
        self.assertEqual(session.state.priority_player, 'A')
        session.submit(session.action('pass_priority', 'A'))
        self.assertEqual(session.state.stack, ('ember-scroll',))
        self.assertEqual(session.state.priority_player, 'B')
        self.assertEqual(session.state.players[1]['life'], 10)
        session.submit(session.action('pass_priority', 'B'))
        self.assertEqual(session.state.stack, ())
        self.assertEqual(session.state.priority_player, 'A')
        self.assertEqual(session.state.players[1]['life'], 8)
        self.assertEqual(session.state.objects[1]['zone_id'], 'A:graveyard')

    def test_infeasible_predictions_against_native_rejections(self):
        funded = change(self.state, lambda b: b['players'][0].update(mana_pool={'red': 2}))
        for state, reason in (
                (self.state, 'insufficient_colored_mana'),
                (change(funded, lambda b: b.update(priority_player='B')), 'actor_lacks_priority'),
                (change(funded, lambda b: b.update(active_player='B')), 'not_active_player'),
                (change(funded, lambda b: b.update(phase='ending', step='end')), 'not_main_action_window')):
            with self.subTest(reason=reason):
                session = GameplaySession(self.rules, self.definitions, state)
                self.assertEqual(self.predict(state)['status'], 'INFEASIBLE')
                cast = session.submit(session.action('cast_spell', 'A', object_id='ember-scroll'))
                self.assertEqual(cast['status'], 'ILLEGAL')
                self.assertIn(reason, cast['legality']['failed_requirements'])
                self.assertEqual(session.state.identity, state.identity)
        tapped = change(self.state, lambda b: b['objects'][0].update(tapped=True))
        self.assertEqual(self.predict(tapped, [TAP])['status'], 'INFEASIBLE')
        session = GameplaySession(self.rules, self.definitions, tapped)
        tap = session.submit(session.action('activate_ability', 'A', object_id=TAP[0], ability_id=TAP[1]))
        self.assertIn('tap_cost_object_already_tapped', tap['legality']['failed_requirements'])

    def test_stack_window_and_existing_pool_with_two_speeds(self):
        def setup(body):
            body['objects'].append(dict(body['objects'][1], object_id='copy'))
            body['players'][0]['mana_pool'] = {'red': 4, 'blue': 1}

        session = GameplaySession(self.rules, self.definitions, change(self.state, setup))
        session.submit(session.action('cast_spell', 'A', object_id='copy', payment={'red': 2}))
        self.assertEqual(self.predict(session.state)['status'], 'INFEASIBLE')
        denied = session.submit(session.action('cast_spell', 'A', object_id='ember-scroll'))
        self.assertIn('sorcery_requires_empty_stack', denied['legality']['failed_requirements'])
        self.assertEqual(self.predict(session.state, spell='swift-lantern')['status'], 'FEASIBLE')
        session.submit(session.action('cast_spell', 'A', object_id='swift-lantern'))
        self.assertEqual(session.state.stack, ('copy', 'swift-lantern'))
        session.submit(session.action('pass_priority', 'A'))
        session.submit(session.action('pass_priority', 'B'))
        self.assertEqual(session.state.stack, ('copy',))

    def test_multiple_renamed_resources_and_remaining_pool(self):
        def setup(body):
            body['objects'][0]['object_id'] = 'first'
            body['objects'].append(dict(body['objects'][0], object_id='second'))

        state = change(self.state, setup)
        session = GameplaySession(self.rules, self.definitions, state)
        report = self.predict(state, [('second', 'make-red'), ('first', 'make-red')])
        self.assertEqual(report['status'], 'FEASIBLE')
        for choice in ('second', 'first'):
            tap = session.action('activate_ability', 'A', object_id=choice, ability_id='make-red')
            self.assertEqual(session.submit(tap)['status'], 'LEGAL')
        session.submit(session.action('cast_spell', 'A', object_id='ember-scroll'))
        remaining = report['alternatives'][0]['allocation']['remaining']
        self.assertEqual(sum(remaining.values()), 2)
        self.assertEqual(sum(remaining.values()), session.state.players[0]['mana_pool']['red'])
