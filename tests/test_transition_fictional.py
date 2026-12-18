"""Check the common projection against separate, replayed fictional submissions."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import unittest

from card_intelligence.transitions import reports
from gameplay_rules import (GameplayContractError, GameState, load_card_semantics,
                            load_game_state, load_rules_snapshot)
from gameplay_rules.session import GameplaySession, replay_session

FIX = Path(__file__).resolve().parent / 'fixtures' / 'stack_abilities_v1'
COLORS = {'red': 'R', 'blue': 'U'}


def changed(state, edit):
    body = state.to_dict()
    body.pop('state_id')
    edit(body)
    return GameState.create(body)


def scenario(spell=None):
    """Keep the pinned rules and definitions. Supply A's optional hand and life totals."""
    rules = load_rules_snapshot(FIX / 'rules-snapshot.json')
    definitions = [load_card_semantics(p) for p in sorted(FIX.glob('*.semantics.json'))]
    state = load_game_state(FIX / 'initial-state.json')
    objects = [dict(id='a-pulse', zone='battlefield', owner='A', controller='A', tapped=False)]
    actions = [dict(id='pulse', kind='activate', object='a-pulse', cost=['{R}'],
                    stack=True, retain_source=True,
                    extra=[dict(op='tap', objects=['a-pulse'])],
                    effects=[dict(op='life', delta=2)])]
    if spell:
        def setup(body):
            definition = next(d for d in definitions if d.card_id == spell)
            body['objects'].append(dict(object_id='scroll', card_id=spell, owner='A',
                                        zone_id='A:hand', controller='A', knowledge='known',
                                        semantics_id=definition.identity, tapped=False))
            if spell == 'ember-scroll':
                body['players'][1]['life'] = 2

        state = changed(state, setup)
        instant = spell == 'swift-lantern'
        objects.append(dict(id='scroll', zone='hand', owner='A',
                            mana_cost=['{U}'] if instant else ['{1}', '{R}']))
        actions.append(dict(id='cast', kind='cast', object='scroll',
                            speed='priority' if instant else 'main',
                            effects=[] if instant else [dict(op='life', delta=-2, player='opponent')]))
    request = dict(version='mechanical-transitions-v1', actor='A', passes='both',
                   window=dict(priority='YES', active='YES', main='YES', empty_stack='YES'),
                   life=10, opponent_life=state.players[1]['life'], state=dict(objects=objects),
                   pool=[dict(id='r', kind='R', amount=2, uses=[]),
                         dict(id='u', kind='U', amount=1, uses=[])],
                   actions=actions, listeners=[],
                   objective=dict(required=[a['id'] for a in actions], depth=4, budget=128))
    return request, GameplaySession(rules, definitions, state), rules, definitions


def pulse(session):
    return session.submit(session.action('activate_ability', 'A', object_id='a-pulse',
                                         ability_id='pulse'))


class FictionalTransitionOverlap(unittest.TestCase):
    def replay(self, session, rules, definitions):
        report = session.report()
        again = replay_session(rules, definitions, report, expected_session_id=report['session_id'])
        self.assertEqual(again.report(), report)
        self.assertEqual(again.state.to_dict(), session.state.to_dict())

    def compare(self, projected, native):
        """IDs live in separate namespaces. Compare source order and state at each boundary."""
        self.assertEqual([projected['life'], projected['opponent_life']],
                         [p['life'] for p in native.players])
        self.assertEqual(projected['terminal'], native.status == 'ended')
        self.assertEqual(native.priority_player, None if projected['terminal'] else 'A')
        self.assertEqual([(e['object'], e['kind']) for e in projected['stack']],
                         [(e['source_object_id'], 'cast' if e['kind'] == 'spell' else 'activate')
                          for e in native.stack_entries])
        by_id = {o['object_id']: o for o in native.objects}
        self.assertEqual({o['id'] for o in projected['objects']},
                         by_id.keys() & {'a-pulse', 'scroll'})
        for obj in projected['objects']:
            original = by_id[obj['id']]
            self.assertEqual(obj['zone'], original['zone_id'].split(':')[1])
            if obj['zone'] == 'battlefield':
                self.assertEqual(obj['tapped'], original['tapped'])
        pool = Counter()
        for lot in projected['pool']:
            pool[lot['kind']] += lot['amount']
        self.assertEqual(pool, Counter({COLORS[k]: v for k, v in
                                        native.players[0]['mana_pool'].items() if v}))

    def cycle(self, session):
        """Capture each checkpoint. One pass must leave the entire pending stack alone."""
        before = session.state.to_dict()
        first = session.submit(session.action('pass_priority', 'A'))
        self.assertEqual(first['status'], 'LEGAL')
        self.assertEqual(session.state.priority_player, 'B')
        for key in ('stack', 'stack_entries', 'players', 'objects'):
            self.assertEqual(session.state.to_dict()[key], before[key])
        second = session.submit(session.action('pass_priority', 'B'))
        self.assertEqual(second['status'], 'LEGAL')
        steps = first['transitions'] + second['transitions']
        self.assertEqual([t['action']['kind'] for t in steps],
                         ['pass_priority', 'pass_priority', 'perform_state_based_actions',
                          'resolve_top_of_stack', 'perform_state_based_actions'])
        for step in steps[1:-1]:
            self.assertIsNone(step['after_state']['priority_player'])
        self.assertEqual(steps[2]['after_state']['stack'], before['stack'])
        self.assertEqual(steps[3]['after_state']['stack'], before['stack'][:-1])
        self.assertEqual(steps[3]['after_state']['status'], 'in_progress')
        return steps[3]

    def native_history(self, spell, sequence):
        q, session, rules, definitions = scenario(spell)
        history = []
        for step in sequence:
            if step == 'resolve':
                transition = self.cycle(session)
                payment = None
            else:
                result = (pulse(session) if step == 'pulse' else
                          session.submit(session.action('cast_spell', 'A', object_id='scroll')))
                self.assertEqual(result['status'], 'LEGAL')
                transition, = result['transitions']
                payment = result['legality']['payment']['payment']
            history.append((transition, payment, session.state))
            if spell == 'ember-scroll' and sequence[0] == step == 'pulse':
                refused = session.submit(session.action('cast_spell', 'A', object_id='scroll'))
                self.assertIn('sorcery_requires_empty_stack', refused['legality']['failed_requirements'])
                self.assertEqual(session.state.identity, history[-1][2].identity)
        self.replay(session, rules, definitions)
        self.assertEqual(session.state.winner_ids, ('A',) if spell == 'ember-scroll' else ())
        return q, history

    def compare_history(self, q, plan, history):
        trace = reports.detail(q, plan)['trace']
        self.assertEqual(len(trace), len(history))
        self.assertEqual([row['decision'] for row in trace], plan['decisions'])
        for i, (row, (transition, payment, native)) in enumerate(zip(trace, history)):
            events = row['events']
            self.assertEqual([(e['object'], e['origin'], e['to']) for e in events if e['type'] == 'move'],
                             [(c['object_id'], c['from_zone'].split(':')[1], c['to_zone'].split(':')[1])
                              for c in transition['zone_changes']])
            self.assertEqual([(e['player'], e['delta']) for e in events if e['type'] == 'life'],
                             [('actor' if c['player_id'] == 'A' else 'opponent', c['after'] - c['before'])
                              for c in transition['resource_changes'] if c['resource'] == 'life'])
            if 'resolve' in row['decision']:
                self.assertIsNone(payment)
                self.assertEqual(row['checkpoints'], ['pass_actor', 'pass_other', 'before_resolution',
                                                      'resolve_top', 'after_resolution'])
                self.assertEqual(row['decision']['resolve'], trace[i-1]['after']['stack'][-1]['id'])
            else:
                paid = Counter()
                for item in row['decision']['payment']:
                    paid[item['kind']] += item['amount']
                self.assertEqual(paid, Counter({COLORS[k]: v for k, v in payment.items()}))
                self.assertCountEqual([(e['kind'], e['amount']) for e in events if e['type'] == 'spend'],
                                      paid.items())
            self.compare(row['after'], native)
        self.assertEqual(trace[-1]['after'], plan['final'])

    def test_pulse_spell_lifo_and_main_window_after_resolution(self):
        # Lethal resolution ends the game. Pulse may still respond to that spell.
        common = [('pulse', 'resolve', 'cast', 'resolve'),
                  ('cast', 'pulse', 'resolve', 'resolve')]
        instant_only = [('pulse', 'cast', 'resolve', 'resolve'),
                        ('cast', 'resolve', 'pulse', 'resolve')]
        for spell, orders in [('swift-lantern', common + instant_only), ('ember-scroll', common)]:
            with self.subTest(spell=spell):
                histories = {}
                for sequence in orders:
                    q, histories[sequence] = self.native_history(spell, sequence)
                result = reports.evaluate(q)
                self.assertTrue(result['complete'])
                self.assertEqual(result['status'], 'FEASIBLE')
                if spell == 'ember-scroll':
                    self.assertGreater(result['obstacles']['STACK_OCCUPIED'], 0)
                observed = [tuple(d.get('action', 'resolve') for d in p['decisions'])
                            for p in result['plans']]
                self.assertCountEqual(observed, orders)
                for sequence, plan in zip(observed, result['plans']):
                    self.compare_history(q, plan, histories[sequence])

    def test_refused_second_payment_preserves_pending_entry(self):
        q, session, rules, definitions = scenario()
        self.assertEqual(pulse(session)['status'], 'LEGAL')
        before = session.state
        refused = pulse(session)
        self.assertEqual(refused['status'], 'ILLEGAL')
        self.assertIn('tap_cost_object_already_tapped', refused['legality']['failed_requirements'])
        self.assertEqual(refused['transitions'], [])
        self.assertEqual(before.identity, session.state.identity)
        self.replay(session, rules, definitions)
        q['objective']['settled'] = False
        q['passes'] = 'none'
        plan, = reports.evaluate(q)['plans']
        self.compare(plan['final'], before)
        q['actions'][0]['limit'] = 2
        q['objective']['times'] = {'pulse': 2}
        old = deepcopy(q)
        rejected = reports.evaluate(q)
        self.assertEqual(q, old)
        self.assertEqual(rejected['status'], 'INFEASIBLE')
        self.assertEqual(rejected['plans'], [])
        failed, = [s for s in rejected['samples'] if s['reason'] == 'ALREADY_TAPPED']
        self.assertEqual((failed['prefix'], failed['attempted'], failed['committed']),
                         (['pulse'], 'pulse', False))

    def test_departed_source_refuses_resolution_at_different_boundaries(self):
        q, initial, rules, definitions = scenario()
        self.assertEqual(pulse(initial)['status'], 'LEGAL')

        # The departure itself is hypothetical. Seed only its resulting boundary
        # in the native session, which refuses even the first pass on this stack.
        def depart(body):
            obj = next(o for o in body['objects'] if o['object_id'] == 'a-pulse')
            obj['zone_id'] = 'A:graveyard'

        state = changed(initial.state, depart)
        session = GameplaySession(rules, definitions, state)
        refused = session.submit(session.action('pass_priority', 'A'))
        self.assertEqual(refused['status'], 'UNSUPPORTED')
        self.assertIn('stack_ability_source_state_not_supported',
                      refused['legality']['unsupported_dimensions'])
        self.assertEqual(state.identity, session.state.identity)
        self.replay(session, rules, definitions)

        q['actions'].append(dict(id='depart', kind='activate', object='a-pulse',
                                 respond_to='pulse',
                                 extra=[dict(op='sacrifice', objects=['a-pulse'])]))
        q['objective'].update(required=['pulse', 'depart'], settled=False)
        pending, = reports.evaluate(q)['plans']
        self.compare(pending['final'], state)
        q['objective']['settled'] = True
        blocked = reports.evaluate(q)
        self.assertEqual(blocked['plans'], [])
        self.assertGreater(blocked['obstacles']['SOURCE_DEPARTED'], 0)
        failed, = [s for s in blocked['samples'] if s['reason'] == 'SOURCE_DEPARTED']
        self.assertEqual((failed['prefix'], failed['committed']), (['pulse', 'depart'], False))

    def test_unknown_native_resolution_rolls_back_the_second_pass(self):
        # Active effect coverage belongs to the native kernel alone. Compare only the
        # pending prefix and keep this rollback control separate from pass uncertainty.
        q, initial, rules, definitions = scenario()
        state = changed(initial.state, lambda b: b['active_effects'].append(dict(
            effect_id='uncertain', capability='stack', affected_actions=['resolve_top_of_stack'],
            knowledge='unknown')))
        session = GameplaySession(rules, definitions, state)
        self.assertEqual(pulse(session)['status'], 'LEGAL')
        q['passes'] = 'unknown'
        q['objective']['settled'] = False
        pending, = reports.evaluate(q)['plans']
        self.compare(pending['final'], session.state)
        self.assertEqual(session.submit(session.action('pass_priority', 'A'))['status'], 'LEGAL')
        self.assertEqual(session.state.priority_player, 'B')
        self.assertEqual(session.state.players[0]['life'], 10)
        q['objective']['settled'] = True
        self.assertEqual(reports.evaluate(dict(q, passes='actor_only'))['status'], 'INFEASIBLE')
        before = session.report()
        with self.assertRaisesRegex(GameplayContractError, 'blocked_system_action.*active_effect:uncertain'):
            session.submit(session.action('pass_priority', 'B'))
        self.assertEqual(session.report(), before)
        self.replay(session, rules, definitions)
        unresolved = reports.evaluate(q)
        self.assertEqual(unresolved['status'], 'UNRESOLVED')
        self.assertEqual(unresolved['plans'], [])
