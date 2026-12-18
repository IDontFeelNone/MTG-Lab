"""Open panels, independent bounds and adversarial controls. Original fictional inputs."""
from copy import deepcopy
from itertools import permutations, product
import json
from pathlib import Path
import unittest

from card_rules_pilot import contract
from card_intelligence.state_mana.model import Invalid
from card_intelligence.transitions import engine, reports, search, state
from test_planning import fixture as prior

ROOT = Path(__file__).parent / 'fixtures' / 'mechanical_transitions_v1'


def fixture(name):
    return json.loads((ROOT / (name + '.json')).read_bytes())


PANEL = fixture('panel')


def case(name):
    return deepcopy(next(g['requests'][name] for g in PANEL.values() if name in g['requests']))


def options(q):
    d = search.domain(q)
    s = state.initial(d)
    before = deepcopy(s)
    run = search.Run()
    edges = list(engine.edges(d, s, 1, run))
    if s != before:
        raise AssertionError('An explored branch mutated its parent')
    return edges


def simple(**extra):
    return dict(version='mechanical-transitions-v1', actor='A', state=dict(objects=[
        dict(id='x', zone='battlefield', controller='A', tapped=False)]),
        actions=[dict(kind='activate', id='go', object='x', **extra)], pool=[],
        objective=dict(required=['go'], depth=10, budget=100))


def mana(color='C', n=1):
    return dict(op='mana', kind=color, amount=n)


class Development(unittest.TestCase):
    def test_sealed_decisions(self):
        coverage = reports.coverage_panel()
        self.assertIsNone(coverage['global_cr_denominator'])
        self.assertEqual(coverage['new_execution_profiles'], 0)
        actual = coverage['computational_questions']
        self.assertEqual({k: len(v) for k, v in actual.items()},
                         {'development': 22, 'interaction-panel': 7, 'supplement': 2})
        for section, row in PANEL.items():
            doc = row['sealed']
            for family in doc.get('families', [doc]):
                for k, _, answer, _ in family['cases'] + family.get('additional_cases', []):
                    with self.subTest(case=k):
                        result = actual[section][k]
                        self.assertEqual(result['status'], dict(YES='FEASIBLE', NO='INFEASIBLE',
                                                                UNKNOWN='UNRESOLVED')[answer])
                        self.assertEqual(result['complete'], k not in ('8C1', '8c'))
                        self.assertEqual(bool(result['first']), answer == 'YES')
        self.assertIn('ORDER_REQUIRED', actual['development']['8c']['obstacles'])

    def test_control_and_consumption(self):
        for key, order in [('1a', ['switch', 'lens', 'bell']), ('1d', ['switch', 'reflect', 'bell']),
                           ('I1a', ['switch', 'lens', 'bell']), ('3a', ['mill', 'open', 'bowl'])]:
            q = case(key)
            plan, = search.compute(q)['plans']
            self.assertEqual(plan['order'], order)
            self.assertEqual(sum(state.balances(plan['final']).values()), int(key == '1a'))
            if key == 'I1a':
                lens = next(o for o in plan['final']['objects'] if o['id'] == 'lens')
                self.assertEqual((lens['owner'], lens['controller']), ('B', 'A'))
        q = case('3b')
        d = search.domain(q)
        (_, after, _), = options(q)
        self.assertEqual(after['generations']['pearl'], 1)
        (_, result, _), = engine.edges(d, after, 2, search.Run())
        self.assertEqual(dict(state.balances(result)), {'U': 1})
        self.assertIn('PROTECTED_OBJECT', search.compute(case('3c'))['obstacles'])

    def test_observable_payment_prefixes(self):
        for key, k in [('2a', 'W'), ('2b', 'U')]:
            (_, s, _), = options(case(key))
            self.assertEqual(state.balances(s)[k], 1)
        q = case('I2a')
        routes = {d['payment'][0]['kind']: (state.balances(s), len(s['stack']))
                  for d, s, _ in options(q)}
        self.assertEqual(routes, {'R': ({'U': 1, 'R': 0}, 1), 'U': ({'R': 1, 'U': 0}, 0)})
        plan, = search.compute(q)['plans']
        trace = search.verify(q, plan)['trace']
        self.assertEqual(state.balances(trace[1]['after'])['C'], 1)
        self.assertEqual(sum(state.balances(plan['final']).values()), 0)
        self.assertEqual(len(options(case('I2b'))), 1)
        self.assertIn('NO_PASSES', search.compute(case('I2c'))['obstacles'])

    def test_price_lock_and_hand_exclusivity(self):
        q = case('4a')
        plan, = search.compute(q)['plans']
        self.assertEqual([sum(x['amount'] for x in d['payment']) for d in plan['decisions']], [2, 1, 0])
        self.assertIn('STALE_ORIGIN', search.compute(case('4b'))['obstacles'])
        self.assertFalse(options(case('4c')))
        q['actions'][0]['extra'][0]['objects'].append('kite')
        plan, = search.compute(q)['plans']
        self.assertEqual(plan['decisions'][0]['costs'], ['spare'])
        q = case('I7a')
        q['actions'][0]['extra'] = [dict(op='discard', objects=['dawn'])]
        self.assertIn('COST_ZONE', search.compute(q)['obstacles'])
        self.assertEqual(search.compute(q)['status'], 'INFEASIBLE')

    def test_incarnation_and_recheck(self):
        q = case('5a')
        plan, = search.compute(q)['plans']
        self.assertEqual(plan['final']['links']['arrival'], dict(object='gem', generation=2))
        self.assertIn('STALE_TARGET', search.compute(case('5b'))['obstacles'])
        mark = q['actions'][1]
        del mark['targets'][0]['link'], mark['requires']
        mark.update(stack=True)
        q['actions'][0]['respond_to'] = 'mark'
        q['objective']['settled'] = True
        q['passes'] = 'both'
        r = search.compute(q)
        self.assertEqual(r['status'], 'INFEASIBLE')
        self.assertIn('STALE_TARGET', r['obstacles'])

    def test_timing_and_checkpoint_order(self):
        q = case('6a')
        plan, = search.compute(q)['plans']
        trace = search.verify(q, plan)['trace']
        self.assertEqual([state.balances(r['after'])['R'] for r in trace], [0, 1, 0])
        self.assertFalse(options(case('6b')))
        q = case('7a')
        plan, = search.compute(q)['plans']
        self.assertEqual(plan['final']['opponent_life'], 8)
        self.assertEqual([x['action'] for x in plan['final']['stack']], ['second'])
        self.assertEqual(state.balances(plan['final'])['R'], 0)
        self.assertEqual(plan['final']['generations'], dict(ember=2, second=1))
        for name, reason in [('7b', 'OTHER_PRIORITY'), ('7c', 'NO_PASSES')]:
            q = case(name)
            (_, after, _), = options(q)
            self.assertEqual((after['stack'][0]['action'], state.balances(after)['R']), ('ember', 2))
            self.assertIn(reason, search.compute(q)['obstacles'])
        plans = search.compute(case('I7a'))['plans']
        self.assertCountEqual([p['order'] for p in plans], [['dawn', 'dusk'], ['dusk', 'dawn']])

    def test_permutation_proof_and_delayed_control(self):
        q = case('8C0')
        orders = [order for n in range(7) for order in permutations('abcdef', n)]
        self.assertEqual((len(orders), sum('a' in row for row in orders)), (1957, 1631))
        r = search.compute(q)
        cut, = r['cuts']
        self.assertEqual((cut['kind'], cut['optimistic'], cut['demand'], r['evaluated']), ('C', 0, 1, 0))
        self.assertTrue(search.verify_cut(q, cut))
        for changed in (dict(cut, kind='W'), dict(cut, optimistic=1), {}):
            with self.assertRaises(Invalid):
                search.verify_cut(q, changed)
        ref = search.compute(q, prune=False)
        self.assertEqual((ref['status'], ref['evaluated']), ('INCOMPLETE', 1024))
        delayed = case('8C1')
        with self.assertRaises(Invalid):
            search.verify_cut(delayed, cut)
        result = search.compute(delayed)
        self.assertFalse(result['cuts'] or result['best'] or result['complete'])
        plan = result['plans'][0]
        self.assertEqual(plan['order'], ['a', 'pin'])
        self.assertEqual(state.balances(plan['final'])['W'], 1)
        self.assertTrue(search.verify(delayed, plan)['verified'])

    def test_exclusion_against_independent_orders(self):
        for size in range(1, 4):
            for colors in product('WC', repeat=size):
                q = case('8C0')
                q['actions'] = q['actions'][:size] + q['actions'][-1:]
                for color, a in zip(colors, q['actions']):
                    a['definition']['outputs'][0]['kind'] = color
                for demand in range(1, 4):
                    spell = next(o for o in q['state']['objects'] if o['id'] == 'pin')
                    spell['mana_cost'] = ['{C}'] * demand
                    with self.subTest(kinds=colors, demand=demand):
                        expected = {order for n in range(size + 1) for order in
                                    permutations('abc'[:size], n)
                                    if sum(colors['abc'.index(k)] == 'C' for k in order) >= demand}
                        r, raw = search.compute(q), search.compute(q, prune=False)
                        self.assertTrue(r['complete'] and raw['complete'])
                        self.assertEqual(r['plans'], raw['plans'])
                        self.assertEqual({tuple(p['order'][:-1]) for p in r['plans']}, expected)
                        self.assertEqual(bool(r['cuts']), not expected)
                        if r['cuts']:
                            self.assertEqual(r['cuts'][0]['optimistic'], colors.count('C'))


class Integrity(unittest.TestCase):
    def test_fork_boundaries_and_refused_optional_order(self):
        q = simple()
        q.update(order='unknown', listeners=[dict(id=k, on='activate', optional=True, effects=[])
                                             for k in ('one', 'two')])
        result = search.compute(q)
        self.assertFalse(result['complete'])
        p, = result['plans']
        self.assertTrue(search.verify(q, p)['verified'])
        q = case('8c')
        q['order'] = 'choice'
        plan, = search.compute(q)['plans']
        self.assertEqual([e['resolve'].split(':')[-1] for e in plan['decisions'][1:3]], ['clear', 'set'])
        self.assertEqual(len(options(q)), 2)

    def test_queue_capacity_preserves_smaller_subsets(self):
        q = simple()
        q['state']['objects'] = [dict(id=k, controller='A', zone='battlefield', tapped=False)
                                 for k in 'abcdef']
        q['actions'] = [dict(id=k, object='a', kind='activate', stack=True,
                             extra=[dict(op='tap', objects=[ref]) for ref in group])
                        for k, group in [('go', 'abc'), ('finish', 'def')]]
        q['actions'][1].update(requires=['go'], cost=['{G}'])
        q['pool'] = [dict(id='p', kind='G', amount=1, uses=[])]
        q['listeners'] = [dict(id=k, on=event, effects=[], optional=k == 'bonus') for k, event in
                          zip(('a', 'b', 'c', 'bonus'), ('tap', 'activate', 'activate', 'spend'))]
        q['objective'].update(required=['go', 'finish'], depth=2, settled=False)
        r = search.compute(q)
        p, = r['plans']
        self.assertFalse(r['complete'])
        self.assertIn('STACK_LIMIT', r['obstacles'])
        self.assertEqual(len(p['final']['stack']), 12)
        self.assertTrue(search.verify(q, p)['verified'])

    def test_watcher_side_and_atomic_rejection(self):
        q = fixture('cascade')
        rule = q['listeners'][0]
        rule['watch'] = 'fuel'
        q['actions'][0].update(pay_life=1)
        q['life'] = 3
        self.assertEqual(search.compute(q)['status'], 'FEASIBLE')
        rule['observe'] = 'after'
        self.assertEqual(search.compute(q)['status'], 'INFEASIBLE')
        rule['observe'] = 'before'
        q['actions'][0]['extra'].append(dict(op='tap', objects=['fuel']))
        self.assertFalse(options(q))
        q['actions'][0]['extra'].reverse()
        self.assertEqual(len(options(q)), 1)
        q['actions'][0]['pay_life'] = 4
        self.assertFalse(options(q))
        q['actions'][0]['pay_life'] = 3
        (_, s, _), = options(q)
        self.assertTrue(s['terminal'])
        self.assertFalse(s['stack'])
        self.assertFalse(options(fixture('dry')))

    def test_reservations_payment_window_and_prior_choice(self):
        prior_q = prior('reverse')
        focus, gather = [dict(a, kind='produce') for a in prior_q.pop('sources')]
        focus['during'] = 'cast'
        q = dict(prior_q, version='mechanical-transitions-v1',
                 actions=[focus, gather, *prior_q.pop('goals')],
                 objective=dict(required=['cast'], depth=2, budget=32, settled=False))
        q['actions'][-1]['targets'] = [dict(object='second', zone='battlefield',
                                           where=[{'field': 'tapped', 'is': False}])]
        p, = search.compute(q)['plans']
        self.assertEqual(p['order'], ['gather', 'focus', 'cast'])
        timing = search.verify(q, p)['trace'][1]['checks']['focus']['timing']
        self.assertEqual(timing['decision'], 'PAYMENT_TIMING_EXCEPTION_APPLIES')
        q['actions'][-1]['targets'][0]['object'] = 'first'
        self.assertFalse(search.compute(q)['plans'])
        q = case('I2a')
        q['objective']['reserve'] = {'stockR': 1}
        self.assertEqual(search.compute(q)['status'], 'INFEASIBLE')

    def test_event_balance_and_dynamic_target(self):
        q = fixture('cascade')
        q['actions'][1].update(after=['spark'], seen=['sacrifice'], available={'U': 1})
        q['actions'][-1]['select'] = dict(candidates=['lens', 'fuel'], zone='battlefield',
                                         where=[{'field': 'tapped', 'is': True}])
        p, = search.compute(q)['plans']
        self.assertEqual(p['decisions'][-1]['selected'], 'lens')
        self.assertTrue(search.verify(q, p)['verified'])
        q['actions'][1]['available']['U'] = 2
        self.assertIn('BALANCE_REQUIRED', search.compute(q)['obstacles'])

    def test_lower_bounds_after_joint_deductions(self):
        for green, red, fee, g, r in product((999999, 1000000), (999999, 1000000),
                                            (1, 2, 3), range(4), range(4)):
            q = case('8C0')
            src = q['actions'][0]
            src['definition'].update(cost='{%d}, {T}' % fee, outputs=[
                dict(id=k, kind=k, quantity=dict(op='constant', value=n)) for k, n in [('G', g), ('R', r)]]
                + [dict(id='maybe', kind='C', quantity=dict(op='variable', name='X'))])
            q['actions'] = [src]
            q['objective']['required'] = ['a']
            q['pool'] = [dict(id=k, kind=k, amount=n, uses=[]) for k, n in [('G', green), ('R', red)]]
            # The two excesses must be covered by distinct units of the same fee.
            excess = max(0, green + g - 1000000) + max(0, red + r - 1000000)
            result = search.compute(q)
            self.assertFalse(result['plans'])
            self.assertEqual('PRODUCTION_FACTS' in result['obstacles'], excess <= fee)
            if excess > fee:
                self.assertEqual(result['status'], 'REFUSED')
                self.assertIn('QUANTITY_LIMIT', result['obstacles'])
        for ops in permutations([mana(), dict(op='life', delta=1)]):
            q = simple(effects=list(ops))
            q['pool'] = [dict(id='c', kind='C', amount=1000000, uses=[])]
            self.assertIn('QUANTITY_LIMIT', search.compute(q)['obstacles'])

    def test_repeat_evidence_never_prunes_or_claims_infinity(self):
        q = simple(effects=[dict(op='tap', object='x')])
        q.update(passes='both', listeners=[dict(id=op, on=on, effects=[dict(op=op, object='x')])
                                           for op, on in [('untap', 'tap'), ('tap', 'untap')]])
        r = search.compute(q)
        self.assertGreater(r['recurrences']['EQUIVALENT_PENDING'], 0)
        self.assertEqual(r['evaluated'], 10)
        self.assertFalse(r['infinite_claim'] or r['plans'])
        q['listeners'][0]['effects'].append(mana())
        r = search.compute(q)
        self.assertGreater(r['recurrences']['RESOURCE_CHANGING'], 0)
        self.assertNotIn('EQUIVALENT_PENDING', r['recurrences'])
        q['objective']['budget'] = 4
        self.assertEqual(search.compute(q)['status'], 'INCOMPLETE')
        q['listeners'].pop()
        r = search.compute(q)
        self.assertTrue(r['complete'] and r['plans'])
        self.assertEqual(r['recurrences'], {})

    def test_boundaries_and_unknowns(self):
        for bad in [dict(kind='execute'), dict(authority=True), dict(extra=[dict(op='tap', objects=[])]),
                    dict(limit=11), dict(effects=[mana(n=1000001)]), dict(pay_life=True),
                    dict(respond_to=['go']), dict(cost=['{broken}'])]:
            with self.subTest(value=bad), self.assertRaises(Invalid):
                q = simple()
                q['actions'][0].update(bad)
                reports.evaluate(q)
        q = simple(cost=['{X}'])
        self.assertEqual(search.compute(q)['status'], 'UNRESOLVED')
        q = simple(cost=['{S}'])
        self.assertEqual(search.compute(q)['status'], 'UNSUPPORTED')
        q = simple(extra=[dict(op='tap', objects=['x'])])
        del q['state']['objects'][0]['tapped']
        self.assertEqual(search.compute(q)['status'], 'UNRESOLVED')
        q['state']['objects'].append(q['state']['objects'][0])
        with self.assertRaises(Invalid):
            search.compute(q)

    def test_large_proof_reconstruction(self):
        zero = dict(op='constant', value=0)
        for _ in range(2):
            zero = dict(op='aggregate', reduce='sum', where=[], term=zero)
        q = simple(limit=10, surcharge=zero)
        q['state']['objects'].extend(dict(id=f'x{i}') for i in range(30))
        q['objective']['times'] = {'go': 10}
        p, = search.compute(q)['plans']
        trace = reports.detail(q, p)['trace']
        self.assertEqual(len(trace), 10)
        self.assertTrue(all('recomputed_sha256' in row['checks'] for row in trace))

    def test_exact_replay_no_claim_authority(self):
        q = fixture('cascade')
        r = reports.evaluate(q)
        p, = r['plans']
        self.assertTrue(reports.detail(q, p)['verified'])
        self.assertEqual(r, reports.replay(q, r, expected_id=r['report_id']))
        for mutate in [lambda p: p['decisions'][0]['listeners'].clear(),
                       lambda p: p['final']['generations'].update(fuel=0),
                       lambda p: p['decisions'][-1]['payment'][0].update(amount=True),
                       lambda p: p['decisions'][1].update(resolve='wrong'),
                       lambda p: p['decisions'][0].update(authority=True)]:
            forged = deepcopy(p)
            mutate(forged)
            with self.assertRaises(Invalid):
                reports.detail(q, forged)
        forged = deepcopy(r)
        forged['authority']['gameplay'] = True
        forged = contract.seal(reports.VERSION, forged, 'report_id')
        with self.assertRaises(Invalid):
            reports.replay(q, forged, expected_id=forged['report_id'])
        with self.assertRaises(Invalid):
            reports.replay(fixture('dry'), r, expected_id=r['report_id'])

    def test_counterfactuals(self):
        q, edits = fixture('dry'), fixture('edits')
        result = reports.changes(q, edits)
        self.assertEqual((result['sufficient'], result['minimum_edits']), ([[0]], 1))
        self.assertEqual(result, reports.replay(q, result, expected_id=result['report_id'], edits=edits))
        edits = [dict(subject='variables', field='X', value=0),
                 dict(subject='window', field='priority', value='NO')]
        r = reports.changes(simple(cost=['{X}']), edits)
        self.assertIsNone(r['minimum_edits'])
        self.assertEqual(r['sufficient'], [[0]])

    def test_shared_choices_are_bound_across_uses(self):
        q = case('8C0')
        q['actions'] = q['actions'][:2] + q['actions'][-1:]
        for a in q['actions'][:2]:
            a['definition']['choices'] = dict(hue=['W', 'U'])
            a['definition']['outputs'][0]['kind'] = '$hue'
        spell = next(o for o in q['state']['objects'] if o['id'] == 'pin')
        spell['mana_cost'] = ['{W/U}', '{U}']
        r = search.compute(q)
        # Per order WU, UW, UU. Two exact U demands form one requirement,
        # so UU has only one allocation of the two lots.
        self.assertEqual(len(r['plans']), 6)
        q['objective']['shared'] = [['a:hue', 'b:hue']]
        plans = search.compute(q)['plans']
        self.assertEqual(len(plans), 2)
        for p in plans:
            self.assertEqual(p['final']['shared'], {'a:hue': 'U'})
            self.assertEqual(p['decisions'][-1]['modes'], {'0': 'U'})
            self.assertTrue(search.verify(q, p)['verified'])
        spell['mana_cost'] = ['{W}', '{U}']
        self.assertEqual(search.compute(q)['status'], 'INFEASIBLE')

    def test_moved_watcher_cannot_rebind_effect(self):
        q = simple(extra=[dict(op='sacrifice', objects=['x'])])
        q.update(passes='both', listeners=[dict(id='echo', on='sacrifice', watch='x',
                 effects=[dict(op='move', object='x', to='exile', **{'from': 'graveyard'})])])
        self.assertIn('STALE_EFFECT', search.compute(q)['obstacles'])
        del q['listeners'][0]['watch']
        q['listeners'][0]['observe'] = 'after'
        p, = search.compute(q)['plans']
        self.assertEqual(p['final']['generations']['x'], 2)

    def test_budget_gaps_and_identity_repetition(self):
        q = case('8C0')
        q['actions'] = [q['actions'][-1]]
        q['pool'] = [dict(id=k, kind='G', amount=1000000 // 4, uses=[]) for k in 'abcd']
        spell = next(o for o in q['state']['objects'] if o['id'] == 'pin')
        spell['mana_cost'] = ['{X}']
        q['variables'] = dict(X=500000)
        q['objective']['budget'] = 1
        r = search.compute(q)
        self.assertEqual((r['status'], r['complete'], r['best']), ('FEASIBLE', False, []))
        self.assertTrue(search.verify(q, r['plans'][0])['verified'])
        q = simple(limit=3, pay_life=1)
        q['life'] = 9
        q['objective'].update(times=dict(go=3), life_min=6)
        r = search.compute(q)
        self.assertEqual((r['evaluated'], r['recurrences']), (3, {}))
        self.assertEqual(r['plans'][0]['final']['life'], 6)
