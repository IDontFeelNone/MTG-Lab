"""Discovery and independent checks using project-authored Fictional Duel only."""
import json
import unittest
from unittest.mock import patch

from card_intelligence.planning.fictional import fictional_request
from card_intelligence.procedures.fictional import fictional_request as procedure
from card_intelligence.state_mana.model import Invalid
from gameplay_rules import CardGameplaySemantics, GameplayContractError
from gameplay_rules.session import GameplaySession
from tests.test_mechanical_fictional import change, inputs


class Discovery(unittest.TestCase):
    def setUp(self):
        self.rules, self.definitions, self.state = inputs()

    def request(self, state):
        return fictional_request(self.rules, self.definitions, state, actor='A', spell='ember-scroll')

    def test_all_candidates_stable_and_read_only(self):
        def setup(body):
            resource = body['objects'][0]
            body['objects'].extend([
                dict(resource, object_id='other-player', controller='B'),
                dict(resource, object_id='already-used', tapped=True),
                dict(resource, object_id='in-hand', zone_id='A:hand'),
                dict(resource, object_id='borrowed', owner='B', zone_id='B:battlefield'),
                dict(resource, object_id='uncertain', tapped=None),
            ])

        state = change(self.state, setup)
        before = state.to_dict()
        with patch.object(GameplaySession, 'submit', side_effect=AssertionError):
            request = self.request(state)
            self.assertEqual(request, self.request(change(state, lambda b: b['objects'].reverse())))
        expected = procedure(self.rules, self.definitions, state, actor='A', spell='ember-scroll',
                             activations=[(o, 'make-red') for o in
                                          ('borrowed', 'pebble-resource', 'uncertain')])
        expected.update(version='mechanical-planning-v1', goals=[expected.pop('proposal')],
                        objective=dict(mandatory=[], preserve={}, rank=['activations', 'spent'], budget=256))
        self.assertEqual(request, expected)
        self.assertNotIn('unobserved-library-object', json.dumps(request))
        request['state']['objects'].clear()
        self.assertEqual(state.to_dict(), before)

    def test_native_and_projection_guards(self):
        with self.assertRaisesRegex(Invalid, 'UNSUPPORTED_FICTIONAL_PROFILE'):
            fictional_request(*inputs('turn_lifecycle_v1', 'initial-state.json'),
                              actor='A', spell='ember-scroll')
        with self.assertRaisesRegex(GameplayContractError, 'session_semantics_binding'):
            self.request(change(self.state, lambda b: b['objects'][0].update(
                semantics_id='sha256:' + '0' * 64)))
        for mutate, reason in (
                (lambda b: b['objects'][0].update(knowledge='unknown'), 'UNSUPPORTED_FICTIONAL_STATE'),
                (lambda b: b['zones'][2].update(visibility='hidden'), 'PUBLIC_RESOURCE_REQUIRED')):
            with self.subTest(reason=reason), self.assertRaisesRegex(Invalid, reason):
                self.request(change(self.state, mutate))

    def test_no_arbitrary_ability_or_subset(self):
        def too_many(body):
            for i in range(6):
                body['objects'].append(dict(body['objects'][0], object_id='copy' + str(i)))

        with self.assertRaisesRegex(Invalid, 'FICTIONAL_ACTIVATION_LIMIT'):
            self.request(change(self.state, too_many))
        old = next(d for d in self.definitions if d.card_id == 'pebble-resource')
        body = old.to_dict()
        body.pop('semantics_id')
        body['abilities'].append(dict(body['abilities'][0], ability_id='second'))
        new = CardGameplaySemantics.create(body)
        self.definitions = [new if d is old else d for d in self.definitions]
        state = change(self.state, lambda b: b['objects'][0].update(semantics_id=new.identity))
        with self.assertRaisesRegex(Invalid, 'MULTIPLE_FICTIONAL_ABILITIES'):
            self.request(state)


class SessionComparison(unittest.TestCase):
    def setUp(self):
        self.rules, self.definitions, self.state = inputs()

    def predict(self, state):
        from card_intelligence.planning.reports import evaluate

        request = fictional_request(self.rules, self.definitions, state, actor='A', spell='ember-scroll')
        with patch.object(GameplaySession, 'submit', side_effect=AssertionError):
            report = evaluate(request)
        self.assertTrue(report['complete'])
        return {s['id']: s['object'] for s in request['sources']}, report

    def test_tied_minimum_plans_against_independent_sessions(self):
        def setup(body):
            body['players'][0]['mana_pool'] = {'red': 1}
            body['objects'].append(dict(body['objects'][0], object_id='second'))

        state = change(self.state, setup)
        sources, report = self.predict(state)
        self.assertEqual(report['status'], 'FEASIBLE')
        best = [p for p in report['plans'] if p['id'] in report['best']]
        self.assertCountEqual([p['order'] for p in best], [['tap0'], ['tap1']])
        for plan in best:
            resource = sources[plan['order'][0]]
            with self.subTest(resource=resource):
                self.assertEqual(plan['score'], [1, 2])
                session = GameplaySession(self.rules, self.definitions, state)
                tap = session.action('activate_ability', 'A', object_id=resource, ability_id='make-red')
                self.assertEqual(session.submit(tap)['status'], 'LEGAL')
                cast = session.submit(session.action('cast_spell', 'A', object_id='ember-scroll'))
                self.assertEqual(cast['status'], 'LEGAL')
                allocation = plan['allocation']
                paid = sum(a['amount'] for a in allocation['assignments'])
                self.assertEqual(cast['legality']['payment']['payment'], {'red': paid})
                self.assertEqual(session.state.players[0]['mana_pool']['red'],
                                 sum(allocation['remaining'].values()))
                self.assertEqual(session.state.stack, ('ember-scroll',))
                self.assertEqual([o['object_id'] for o in session.state.objects if o['tapped']], [resource])

    def test_pool_only_optimum_and_exhausted_sources(self):
        funded = change(self.state, lambda b: b['players'][0].update(mana_pool={'red': 2}))
        sources, report = self.predict(funded)
        self.assertTrue(sources)
        self.assertEqual([p['order'] for p in report['plans'] if p['id'] in report['best']], [[]])
        session = GameplaySession(self.rules, self.definitions, funded)
        self.assertEqual(session.submit(session.action('cast_spell', 'A', object_id='ember-scroll'))['status'],
                         'LEGAL')
        self.assertFalse(session.state.objects[0]['tapped'])

        exhausted = change(self.state, lambda b: b['objects'][0].update(tapped=True))
        sources, report = self.predict(exhausted)
        self.assertFalse(sources)
        self.assertEqual(report['status'], 'INFEASIBLE')
        session = GameplaySession(self.rules, self.definitions, exhausted)
        cast = session.submit(session.action('cast_spell', 'A', object_id='ember-scroll'))
        self.assertEqual(cast['status'], 'ILLEGAL')
        self.assertIn('insufficient_colored_mana', cast['legality']['failed_requirements'])
        self.assertEqual(session.state.identity, exhausted.identity)
