"""Cross-domain fixtures with hand-derived outcomes, including binding attacks."""
import copy
import json
from pathlib import Path
import unittest

from card_rules_pilot import contract
from card_intelligence.procedures import coverage, reports, sequence
from card_intelligence.state_mana.model import Invalid

FIXTURES = Path(__file__).parent / 'fixtures'
PANEL = FIXTURES / 'mechanical_procedures_v1'


def load(name='gather'):
    return json.loads((PANEL / (name + '.json')).read_bytes())


def fixed(n):
    return dict(op='constant', value=n)


def base(*tokens):
    q = load()
    q['sources'] = []
    q['state']['objects'][-1]['mana_cost'] = list(tokens)
    return q


def lot(name, kind, amount, *uses):
    return dict(id=name, kind=kind, amount=amount, uses=list(uses))


def producer(q, name, obj, cost, **amounts):
    definition = dict(version='mechanical-output-v1', cost=cost, choices={}, policies={},
                      outputs=[dict(kind=k, quantity=fixed(v) if type(v) is int else v,
                                    id='component' + k) for k, v in amounts.items()])
    q['sources'].append(dict(id=name, object=obj, timing=None, uses=[], bindings={},
                             definition=definition))
    return definition


def solve(q):
    return sequence.compute(copy.deepcopy(q))


class Procedures(unittest.TestCase):
    def test_control_changes_both_projections_and_feasibility(self):
        for key, c, w, status in [('gather', 3, 2, 'FEASIBLE'), ('transfer', 2, 0, 'INFEASIBLE')]:
            with self.subTest(key=key):
                q = load(key)
                report = reports.evaluate(q)
                self.assertEqual(report['status'], status)
                first, second = report['sources']
                self.assertEqual(first['production']['alternatives'][0]['totals'], {'C': c})
                self.assertEqual(second['production']['alternatives'][0]['totals'], {'W': w})
                self.assertEqual(second['timing']['decision'], 'PAYMENT_TIMING_EXCEPTION_APPLIES')
                plan, = report['alternatives']
                if w:
                    self.assertEqual([s['paid'] for s in plan['steps']],
                                     [{}, {'C': 1}, {'C': 2, 'W': 2}])
                    self.assertEqual(plan['conditional_consequence']['tapped'], ['first', 'second'])
                    self.assertTrue(plan['steps'][1]['static_check'])
                else:
                    self.assertIsNone(plan['conditional_consequence'])
                    self.assertEqual(sum(a['missing'] for a in plan['allocation']['failed']), 3)

    def test_gross_predecessor_bridge(self):
        before = json.loads((FIXTURES / 'mana_qualification_v1/example.json').read_bytes())
        q = base('{W}', '{1}')
        q.update(actor='you', variables=before['variables'], state=before['state'])
        a, b, c = q['state']['objects']
        a.update(tapped=False)
        c.update(owner='you', mana_cost=['{W}', '{1}'])
        q['proposal']['object'] = 'c'
        q['sources'] = [dict(id='press', object='a', timing=None, uses=[], bindings={},
                             definition=dict(before['definition'], version='mechanical-output-v1'))]
        for initial, status in [(1, 'INFEASIBLE'), (2, 'FEASIBLE')]:
            q['pool'] = [lot('seed', 'C', initial)]
            r = solve(q)
            self.assertEqual(r['status'], status)
            gross = r['sources'][0]['production']['alternatives'][0]
            self.assertEqual(gross['totals'], dict(C=10, W=5, U=4))
            if initial == 2:
                self.assertEqual(sum(r['alternatives'][0]['allocation']['remaining'].values()), 17)

    def test_order_and_competition(self):
        q = base('{C}', '{U}')
        producer(q, 'press', 'first', '{1}, {T}', U=1)
        producer(q, 'other', 'second', '{T}', C=2)
        self.assertEqual(solve(q)['status'], 'INFEASIBLE')
        q['sources'].reverse()
        self.assertEqual(solve(q)['status'], 'FEASIBLE')
        q['sources'][0]['uses'] = ['cast']
        self.assertEqual(solve(q)['status'], 'INFEASIBLE')
        q['pool'] = [lot('red', 'R', 1, 'press')]
        self.assertEqual(solve(q)['status'], 'FEASIBLE')
        q['sources'][1]['object'] = 'second'
        self.assertEqual(solve(q)['status'], 'INFEASIBLE')
        q['sources'][1]['uses'] = ['other']
        with self.assertRaisesRegex(Invalid, 'INVALID_SPENDING_ROUTE'):
            solve(q)

    def test_timing_and_requirements_fixed_before_payment(self):
        q = load()
        p = q['proposal']
        where = [{'field': 'id', 'is': 'second'}, {'field': 'tapped', 'is': False}]
        p.update(targets=[dict(object='second', zone='battlefield', where=where)],
                 surcharge=dict(op='objects', where=where))
        self.assertEqual(solve(q)['terms']['surcharge']['value'], 1)
        q['pool'] = [lot('extra', 'R', 1)]
        self.assertEqual(solve(q)['status'], 'FEASIBLE')
        route = q['sources'][1]['timing']['state']
        route.update(same_ability_unresolved='YES')
        self.assertEqual(solve(q)['status'], 'INFEASIBLE')
        route.update(same_ability_unresolved='UNKNOWN')
        self.assertEqual(solve(q)['status'], 'UNRESOLVED')
        route.update(mana_payment_request='ABILITY_ACTIVATION_MANA_PAYMENT')
        with self.assertRaisesRegex(Invalid, 'PAYMENT_CONTEXT_MISMATCH'):
            solve(q)
        route.update(mana_payment_request='SPELL_CASTING_MANA_PAYMENT')
        q['sources'].reverse()
        with self.assertRaisesRegex(Invalid, 'PROCEDURE_ORDER'):
            solve(q)

    def test_activation_targets_and_tap_changes(self):
        q = base()
        q['proposal'].update(kind='activate', object='second', cost=['{R}'],
                             targets=[dict(object='north', zone='battlefield', where=[])])
        producer(q, 'start', 'first', '{T}', R=1)
        q['proposal']['condition'] = dict(op='exists', where=[{'field': 'id', 'is': 'first'}],
                                          having={'field': 'tapped', 'is': True})
        self.assertEqual(solve(q)['status'], 'FEASIBLE')
        q['state']['objects'][0]['zone'] = 'exile'
        self.assertEqual(solve(q)['status'], 'INFEASIBLE')
        q['proposal']['targets'][0]['object'] = 'renamed'
        with self.assertRaisesRegex(Invalid, 'INVALID_TARGET_REFERENCE'):
            solve(q)
        q['proposal']['targets'] = []
        q['proposal']['object'] = 'first'
        self.assertEqual(solve(q)['status'], 'INFEASIBLE')

    def test_hybrid_and_choice_product(self):
        q = base('{W/U}', '{2/W}')
        d = producer(q, 'paint', 'first', '{T}', W=2)
        d['choices'] = {'dye': ['U', 'W']}
        d['outputs'][0]['kind'] = '$dye'
        r = solve(q)
        self.assertEqual(r['status'], 'CHOICE_REQUIRED')
        feasible = [(row['bindings'], row['modes']) for row in r['alternatives']
                    if row['status'] == 'FEASIBLE']
        self.assertEqual(len(r['alternatives']), 8)
        self.assertEqual(feasible, [({'paint': {'dye': 'W'}}, {'0': 'W', '1': 'W'})])
        q['sources'][0]['bindings'] = {'dye': 'U'}
        q['proposal']['modes'] = {'0': 'U', '1': 'generic'}
        self.assertEqual(solve(q)['status'], 'INFEASIBLE')
        q['pool'] = [lot('any', 'C', 1)]
        self.assertEqual(solve(q)['status'], 'FEASIBLE')
        q['proposal']['modes']['1'] = 'U'
        with self.assertRaisesRegex(Invalid, 'INVALID_MODES'):
            solve(q)

    def test_fact_boundaries(self):
        for value in ('UNKNOWN', 'CONTRADICTORY', 'UNAVAILABLE', 'UNSUPPORTED'):
            q = base()
            q['state']['objects'][-1]['owner'] = dict(status=value)
            self.assertEqual(solve(q)['status'], 'UNRESOLVED')
            q['window']['priority'] = 'NO'
            self.assertEqual(solve(q)['status'], 'INFEASIBLE')
        q = base()
        self.assertEqual(solve(q)['status'], 'FEASIBLE')
        del q['state']['objects'][-1]['mana_cost']
        self.assertEqual(solve(q)['status'], 'UNRESOLVED')
        for token in ('{S}', '{G/P}', '{W/U/P}', '{Q}'):
            self.assertEqual(solve(base(token))['status'], 'UNSUPPORTED')

    def test_guaranteed_overflow_despite_other_unknowns(self):
        q = base()
        q['pool'] = [lot('green', 'G', 1000000, 'cast'), lot('red', 'R', 1, 'press')]
        producer(q, 'press', 'first', '{1}, {T}', G=1, U=dict(op='variable', name='X'))
        with self.assertRaisesRegex(Invalid, 'QUANTITY_LIMIT'):
            solve(q)
        q['pool'][0]['uses'] = []
        self.assertEqual(solve(q)['status'], 'UNRESOLVED')
        q['sources'][0]['timing'] = load()['sources'][1]['timing']
        q['sources'][0]['timing']['state']['current_mana_output'] = 'ZERO'
        with self.assertRaisesRegex(Invalid, 'OUTPUT_DECLARATION_MISMATCH'):
            solve(q)
        q = base('{X}', '{Y}')
        q['variables'] = {'X': 600000}
        q['proposal']['surcharge'] = dict(op='sum', terms=[
            dict(op='variable', name='Y'), dict(op='variable', name='X')])
        with self.assertRaisesRegex(Invalid, 'QUANTITY_LIMIT'):
            solve(q)
        q['variables']['X'] = 500000
        self.assertEqual(solve(q)['status'], 'UNRESOLVED')

    def test_generated_ordered_funding(self):
        # A single generic tap source releasing C cannot pay its own cost.
        for w in range(3):
            for c in range(3):
                for need in range(1, 4):
                    for released in range(4):
                        for initial_only in (True, False):
                            q = base('{W}', '{C}', '{1}')
                            q['pool'] = [lot('w', 'W', w), lot('c', 'C', c, *(['cast'] if initial_only else []))]
                            producer(q, 'tap', 'first', '{%s}, {T}' % need, C=released)
                            ok = any(w - paid >= 1 and (not initial_only or paid == need)
                                     and c >= need - paid and c - (need - paid) + released >= 1
                                     and c + w - need + released >= 3 for paid in range(need + 1))
                            self.assertEqual(solve(q)['status'], 'FEASIBLE' if ok else 'INFEASIBLE',
                                             (w, c, need, released, initial_only))

    def test_malformed_and_over_budget(self):
        for change in (dict(version='execute'), dict(legal=True), dict(pool=[lot('a', 'R', 1)] * 2),
                       dict(actor=''), dict(window={'priority': True}), dict(state=dict(objects=[])),
                       dict(sources=load()['sources'] * 4), dict(variables={'X': False})):
            with self.assertRaises(Invalid):
                solve(dict(base(), **change))
        with self.assertRaisesRegex(Invalid, 'ALTERNATIVE_LIMIT'):
            solve(base(*(['{W/U}'] * 5)))
        q = base()
        q['proposal']['surcharge'] = q
        with self.assertRaises(Invalid):
            reports.evaluate(q)

    def test_fresh_replay(self):
        q = base('{U}')
        producer(q, 'stage', 'first', '{T}', U=1)
        saved = copy.deepcopy(q)
        r = reports.evaluate(q)
        self.assertEqual(q, saved)
        self.assertEqual(reports.replay(q, r, expected_id=r['report_id']), r)
        for field, bad in [('authority', {'gameplay': True}), ('implementation_id', r['predecessor_id']),
                           ('status', 'INFEASIBLE'), ('alternatives', []), ('dependencies', {})]:
            mutated = contract.seal(reports.VERSION, dict(r, **{field: bad}), 'report_id')
            with self.assertRaises(ValueError):
                reports.replay(q, mutated, expected_id=mutated['report_id'])
        q['state']['objects'][-1]['mana_cost'] = ['{C}']
        with self.assertRaisesRegex(Invalid, 'STALE_REPORT'):
            reports.replay(q, r, expected_id=r['report_id'])

    def test_coverage_delta(self):
        r = coverage.comparison()
        self.assertIsNone(r['baseline']['global_cr_denominator'])
        rows = r['computational_panel']
        self.assertEqual(len(rows), 9)
        self.assertEqual(sum(len(v.get('original_expectations', [])) for v in rows.values()), 33)
        self.assertEqual({k: v['quantities'] for k, v in rows.items() if 'quantities' in v},
                         dict(union={'C': 3}, median={'C': 5}, positional={'U': 21}, peer_group={'C': 1}))
