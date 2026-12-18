"""Independent controls for checkpoint identity, evidence and future comparisons."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from card_rules_pilot import contract
from card_intelligence.families import graph, reports
from card_intelligence.state_mana.model import Invalid
from card_intelligence.transitions import search
from test_family_interactions import request, kiln
from test_transitions import simple

FIXTURES = Path(__file__).parent / 'fixtures/mechanical_families_v1'


def demo(name):
    return json.loads((FIXTURES / (name + '.json')).read_bytes())


class Opportunities(unittest.TestCase):
    def test_same_quantity_opposite_futures(self):
        q = demo('gate')
        r = reports.compare(q, ['sail', 'sink'], 3)
        self.assertTrue(r['complete'])
        self.assertEqual(r['prefix_count'], 2)
        self.assertFalse(r['all_separately'])
        self.assertFalse(r['jointly'])
        self.assertEqual(len(r['differences']), 1)
        for row in r['prefixes']:
            paid = row['path'][0]['payment'][0]['lot']
            yes, no = ('sail', 'sink') if paid == 'south' else ('sink', 'sail')
            self.assertEqual(row['possible'], [yes])
            self.assertEqual(row['lost_at'], {no: 1})
            self.assertEqual(row['separate'][yes]['count'], 1)
            self.assertEqual(row['separate'][no]['count'], 0)
            self.assertEqual(row['joint']['status'], 'INFEASIBLE')
            self.assertEqual(row['separate'][yes]['suffix'][0]['action'], yes)
        self.assertEqual(reports.replay(q, r, expected_id=r['report_id']), r)
        for lot in q['root']['pool']:
            lot['uses'] = []
        r = reports.compare(q, ['sail', 'sink'], 3)
        self.assertTrue(r['all_separately'])
        self.assertFalse(r['jointly'])
        self.assertEqual(r['differences'], [])
        q['root']['pool'][0]['amount'] = 2
        r = reports.compare(q, ['sail', 'sink'], 3)
        self.assertTrue(r['jointly'])
        self.assertTrue(all(x['joint']['count'] >= 2 for x in r['prefixes']))

    def test_shortest_opening_loses_the_longer_route(self):
        q = demo('gate')
        q['root']['pool'][1]['uses'] = ['sink']
        q['root']['actions'].append(dict(id='bank', kind='activate', object='gate',
                                          effects=[dict(op='mana', kind='R', amount=1, uses=['open'])]))
        q['horizon'] = 2
        q['root']['objective']['rank'] = ['steps']
        r = reports.compare(q, ['sail', 'sink'], 4)
        self.assertTrue(r['jointly'])
        short, = [row for row in r['prefixes'] if row['score'] == [1]]
        self.assertEqual(short['lost_at'], {'sail': 1})
        longer, = [row for row in r['prefixes'] if row['joint']['status'] == 'FEASIBLE']
        self.assertEqual(longer['score'], [2])
        self.assertEqual(longer['joint']['mandatory'], ['bank', 'open', 'sail', 'sink'])
        other, = [row for row in r['prefixes'] if row['score'] == [2] and row != longer]
        self.assertEqual(other['lost_at'], {'sail': 2})

    def test_panel_truncation_withholds_negatives(self):
        q = demo('gate')
        q['root']['pool'] = [dict(id='r'+str(i), kind='R', amount=1, uses=[]) for i in range(9)]
        r = reports.compare(q, ['sail', 'sink'], 3)
        self.assertTrue(r['truncated'])
        self.assertFalse(r['complete'])
        self.assertIsNone(r['jointly'])
        self.assertIsNone(r['all_separately'])
        for row in r['prefixes']:
            self.assertNotIn('lost_at', row)
        for options in (['sail'] * 2, ['sail', 'ghost'], [], [False, 'sink']):
            with self.assertRaises(Invalid):
                reports.compare(q, options, 3)

    def test_new_uses_and_pending_goals(self):
        q = request(simple(limit=2), 1)
        q['root']['actions'].append(dict(id='also', kind='activate', object='x', stack=True))
        r = reports.compare(q, ['go', 'also'], 3)
        p, = r['prefixes']
        self.assertEqual(p['possible'], ['go'])
        self.assertEqual(p['separate']['go']['suffix'][0]['action'], 'go')
        self.assertFalse(r['jointly'])
        self.assertTrue(reports.compare(q, ['go', 'also'], 3, settled=False)['jointly'])


class Audit(unittest.TestCase):
    def test_sealed_replay_and_coherent_tampering(self):
        q = demo('gate')
        report = reports.evaluate(q)
        page = reports.page(q, limit=2)
        trace = reports.verify(q, page['witnesses'][0])
        for r in report, page, trace:
            self.assertEqual(reports.replay(q, r, expected_id=r['report_id']), r)
            with self.assertRaises(Invalid):
                reports.replay(q, r, expected_id='stale')
        for mutate in (lambda r: r['nodes'][0]['edges'].pop(),
                       lambda r: r['nodes'][0]['edges'][0].__setitem__(1, 0),
                       lambda r: r['nodes'][0].update(count=4),
                       lambda r: r['authority'].update(legal_cast=True),
                       lambda r: r.update(implementation_id='invented'),
                       lambda r: r.update(complete=1),
                       lambda r: r.update(best_count=1)):
            bad = deepcopy(report)
            mutate(bad)
            forged = contract.seal(bad['version'], bad, 'report_id')
            with self.assertRaises(Invalid):
                reports.replay(q, forged, expected_id=forged['report_id'])
        bad = deepcopy(report)
        bad['nodes'][0]['edges'][0][1] = 0
        with self.assertRaises(Invalid):
            graph.select(bad, 0)
        for i in (-1, 2, True):
            with self.assertRaises(Invalid):
                reports.page(q, i)
        with self.assertRaises(Invalid):
            reports.page(q, limit=9)

    def test_reconstruct_frozen_long_prefix_and_reject_laundering(self):
        q = demo('kiln')
        w, = reports.page(q)['witnesses']
        self.assertEqual(w['order'][-2:], ['nexus', 'sail'])
        later = dict(q, prefix=dict(plan=w, through=11, source=dict(horizon=13),
                                    expected_id=w['id']),
                     stages=[dict(fresh_resolution='nexus'), dict(fresh_action='sail')])
        resumed, = reports.page(later)['witnesses']
        self.assertEqual(resumed['decisions'], w['decisions'])
        self.assertEqual(resumed['reached'], [12, 13])
        self.assertTrue(reports.verify(later, resumed)['verified'])
        for mutate in (lambda p: p.update(through=14), lambda p: p.update(expected_id='new'),
                       lambda p: p['plan']['decisions'].pop(),
                       lambda p: p['plan']['final']['links'].clear(),
                       lambda p: p['source'].update(horizon=14),
                       lambda p: p['source'].update(prefix={})):
            bad = deepcopy(later)
            mutate(bad['prefix'])
            with self.assertRaises(Invalid):
                reports.evaluate(bad)

    def test_pending_provenance_and_control(self):
        q = demo('pending')
        w, = reports.page(q)['witnesses']
        self.assertEqual(w['reached'], [5, 13])
        for mutate in (lambda p: p.update(through=False), lambda p: p.update(through=0),
                       lambda p: p['plan']['final']['stack'].clear(),
                       lambda p: p['plan']['decisions'][0]['payment'][0].update(amount=True)):
            bad = deepcopy(q)
            mutate(bad['prefix'])
            with self.assertRaises(Invalid):
                reports.evaluate(bad)
        bad = deepcopy(q)
        bad['root']['pool'][0]['amount'] += 1
        with self.assertRaises(Invalid):
            reports.evaluate(bad)
        base = simple(effects=[dict(op='control', object='x', controller='other')], limit=2)
        p, = search.compute(base)['plans']
        after = request(base, 2, stages=[dict(fresh_action='go')],
                        prefix=dict(plan=p, expected_id=p['id'], through=1))
        result = reports.evaluate(after)
        self.assertEqual(result['status'], 'INFEASIBLE')
        self.assertIn('ORIGIN_CONTROLLER', result['obstacles'])

    def test_missing_goal_is_a_gap_even_on_stale_audit(self):
        q = request(simple(), 1)
        w, = reports.page(q)['witnesses']
        q['root']['objective']['life_min'] = 1
        self.assertEqual(reports.evaluate(q)['status'], 'UNRESOLVED')
        with self.assertRaises(Invalid):
            reports.verify(q, w)

    def test_bounds_and_independent_prefix_cuts(self):
        q = request(simple(), 2, stages=[dict(fresh_action='go'), dict(fresh_action='exit')])
        q['root']['actions'] += [dict(id=k, object='x', kind='activate')
                                 for k in ('exit', 'decoy')]
        yes, flat = (graph.compute(q, flag) for flag in (True, False))
        self.assertEqual((yes['count'], flat['count']), (1, 1))
        self.assertLess(yes['evaluated'], flat['evaluated'])
        self.assertEqual(len(yes['cuts']), 2)
        for c in yes['cuts']:
            n = yes['nodes'][c['node']]
            self.assertEqual((n['stage'], n['depth']), (0, 1))
            self.assertEqual((c['minimum'], c['remaining']), (2, 1))
        for change in (dict(horizon=17), dict(horizon=True), dict(stages=[{}]),
                       dict(stages=[dict(fresh_action='go')]*9),
                       dict(stages=[dict(fresh_event='teleport')]),
                       dict(stages=[dict(fresh_resolution='exit', protect=['missing'])]),
                       dict(legal=True)):
            with self.assertRaises(Invalid):
                reports.evaluate(dict(q, **change))

    def test_bottlenecks_and_incomplete_results(self):
        q = request(kiln(), 13)
        good = reports.evaluate(q)
        self.assertEqual(good['minimum_spent'], dict(north=1, south=1, fuel=3))
        self.assertEqual(good['mandatory'], ['forge', 'nexus', 'open', 'sail'])
        q['root']['objective']['budget'] = 1
        r = reports.evaluate(q)
        self.assertEqual((r['status'], r['stop']), ('INCOMPLETE', 'SEARCH_BUDGET'))
        for name in ('count', 'mandatory', 'minimum_spent', 'depths', 'best_score', 'best_count'):
            self.assertIsNone(r[name])

    def test_storage_cut_keeps_real_witnesses(self):
        root = simple(cost=['{6}'])
        root['pool'] = [dict(id='lot'+str(i), amount=1, uses=[], kind='U') for i in range(12)]
        root['objective'].update(depth=1, budget=1024)
        q = request(root, 1)
        r = reports.evaluate(q)
        self.assertEqual((r['status'], r['stop']), ('FEASIBLE', 'GRAPH_STORAGE_LIMIT'))
        self.assertTrue(0 < r['found'] < 924)
        self.assertIsNone(r['count'])
        self.assertIsNone(r['mandatory'])
        with self.assertRaises(Invalid):
            graph.select(r, 0, best=True)
        w, = reports.page(q, r['found'] - 1)['witnesses']
        self.assertTrue(reports.verify(q, w)['verified'])

    def test_coverage_and_same_pending_different_horizon(self):
        panel = reports.coverage_panel()
        self.assertIsNone(panel['global_cr_denominator'])
        self.assertEqual([panel[k] for k in ('new_execution_profiles', 'new_semantic_admissions',
                                             'new_rule_representations', 'new_source_units')], [0]*4)
        self.assertEqual({k: x['count'] for k, x in panel['computational_questions'].items()},
                         dict(gate=2, delayed=5056, pending=1, kiln=1, coil=35, pendulum=15))
        q = demo('pendulum')
        rows = reports.page(q, limit=8)['witnesses']
        plan = max(rows, key=lambda x: len(x['decisions']))
        proof = reports.verify(q, plan)
        self.assertFalse(proof['infinite_claim'])
        repeat = next(x for x in proof['repetitions'] if x['same_boundary'])
        self.assertLess(repeat['earlier'], repeat['now'])
        self.assertEqual(repeat['remaining'], 16 - repeat['now'])
