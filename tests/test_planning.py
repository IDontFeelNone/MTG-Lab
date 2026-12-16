"""Planning boundaries and independently specified synthetic procedure outcomes."""
import json
from pathlib import Path
import unittest

from card_rules_pilot import contract
from card_intelligence.planning import reports, search
from card_intelligence.state_mana.model import Invalid
from test_planning_reference import source, request


def fixture(name):
    return json.loads((Path(__file__).parent / 'fixtures' / 'mechanical_planning_v1'
                       / (name + '.json')).read_bytes())


def pair(tokens):
    return request(tokens, [], [source(k, k, '{T}', '$dye', 1, []) for k in 'ab'],
                   ['a', 'b'], {})


class Discovery(unittest.TestCase):
    def test_panel(self):
        panel = reports.coverage_panel()
        self.assertEqual({k: (v['status'], v['complete'], v['decisions'], v['solutions'])
                          for k, v in panel['questions'].items()},
                         dict(reverse=('FEASIBLE', True, 4, 1), transfer=('INFEASIBLE', True, 4, 0),
                              joint=('FEASIBLE', True, 216, 2), blocked=('INFEASIBLE', True, 64, 0)))
        for k in ('reverse', 'transfer'):
            case = panel['questions'][k]
            self.assertEqual(case['manual_control']['status'], case['status'])
        self.assertIsNone(panel['historical_dimensions']['global_cr_denominator'])

    def test_joint(self):
        q = fixture('joint')
        record = reports.evaluate(q)
        self.assertEqual(len(record['best']), 2)
        self.assertEqual({p['bindings']['loom']['hue'] for p in record['plans']}, {'W', 'U'})
        for p in record['plans']:
            self.assertEqual((p['order'], p['goals'], p['score'], p['targets']),
                             (['seed', 'loom'], ['send', 'finish'], [2, 3], {'send': ['beacon']}))
            self.assertEqual(p['bindings']['loom']['hue'], p['modes']['send']['0'])
            self.assertEqual(p['departed'], ['parcel'])
            self.assertEqual(p['allocation']['remaining']['kept'], 1)
            self.assertEqual(p['remaining'], 1)
            detail = reports.detail(q, p, verify=True)
            self.assertTrue(detail['payment_checked'])
            self.assertTrue(all(o['tapped'] for o in detail['state_after_assumed_steps']['objects']))
        self.assertEqual(fixture('joint'), q)
        q['objective'].update(protect=['beacon'], mandatory=['loom', 'seed'])
        self.assertEqual(search.compute(q)['status'], 'INFEASIBLE')

    def test_timing_and_departure(self):
        q = fixture('reverse')
        p, = search.compute(q)['plans']
        self.assertEqual(p['order'], ['gather', 'focus'])
        self.assertEqual(p['score'], [2, 5])
        self.assertEqual(reports.detail(q, p, verify=True)['timing']['focus']['decision'],
                         'PAYMENT_TIMING_EXCEPTION_APPLIES')
        # The target is locked before the payment tap, after the ordinary one.
        q['goals'][0]['targets'] = [dict(object='second', zone='battlefield',
                                         where=[{"field": "tapped", "is": False}])]
        self.assertEqual(search.compute(q)['status'], 'FEASIBLE')
        q['goals'][0]['targets'][0]['object'] = 'first'
        self.assertEqual(search.compute(q)['status'], 'INFEASIBLE')
        q = request([], [], [], [], {})
        q['goals'].append(dict(id='later', kind='activate', speed='priority', object='a', cost=[],
                               targets=[dict(object='spell', zone='hand', where=[])]))
        self.assertEqual(search.compute(q)['obstacles'], {'later:target_departed': 1})
        q['goals'][1].pop('targets')
        q['goals'][1]['speed'] = 'main'
        self.assertEqual(search.compute(q)['obstacles'], {'later:empty_stack': 1})

    def test_links_routes_and_locks(self):
        q = pair(['{W}', '{U}'])
        self.assertEqual(len(search.compute(q)['plans']), 4)
        obj = q['objective']
        obj['shared'] = [['a:dye', 'b:dye']]
        self.assertEqual(search.compute(q)['counts'], {'INFEASIBLE': 4})
        q['sources'][0]['bindings'] = dict(dye='W')
        q['sources'][1]['bindings'] = dict(dye='U')
        self.assertEqual(search.compute(q)['excluded_orders']['INCOMPATIBLE_SHARED_CHOICES'], 2)
        del obj['shared']
        obj['requires'] = {'b': ['a']}
        self.assertEqual([p['order'] for p in search.compute(q)['plans']], [['a', 'b']])
        obj['requires']['a'] = ['b']
        self.assertEqual(search.compute(q)['status'], 'INFEASIBLE')
        del obj['requires']
        for s in q['sources']:
            s['definition']['cost'] = '{1}, {T}'
        self.assertEqual(search.compute(q)['status'], 'INFEASIBLE')

    def test_gated_sources_and_ranking(self):
        q = pair(['{1}'])
        q['objective'].update(mandatory=[], rank=['max_remaining', 'spent', 'activations'])
        q['sources'][1]['when'] = dict(op='compare', test='ge',
            left=dict(op='objects', where=[{'field': 'id', 'is': 'a'},
                                            {'field': 'tapped', 'is': True}]),
            right=dict(op='constant', value=1))
        r = search.compute(q)
        self.assertEqual(len(r['best']), 4)
        self.assertEqual(len(r['plans']), 6)
        self.assertTrue(all(p['order'] == ['a', 'b'] and p['score'] == [-1, 1, 2]
                            for p in r['plans'] if p['id'] in r['best']))

    def test_exhaustion(self):
        q = pair(['{W}', '{U}'])
        for n, count, status in ((1, 0, 'INCOMPLETE'), (2, 1, 'FEASIBLE'), (7, 4, 'FEASIBLE')):
            q['objective']['budget'] = n
            r = search.compute(q)
            self.assertEqual((r['status'], len(r['plans']), r['best'], r['stop'], r['complete']),
                             (status, count, [], 'SEARCH_BUDGET', False))
        q['objective']['budget'] = 8
        self.assertTrue(search.compute(q)['complete'])
        q = request([], [], [source(k, k, '{T}', '$dye', 1, []) for k in 'abcd'], [], {})
        q['objective']['budget'] = 1024
        r = reports.evaluate(q)
        self.assertEqual((r['stop'], r['complete'], r['best']), ('WITNESS_STORAGE_LIMIT', False, []))
        self.assertEqual(r['counts']['FEASIBLE'], len(r['plans']) + 1)
        self.assertEqual(r['withheld'], 1)

    def test_unknown_and_negative(self):
        q = request(['{X}'], [], [], [], {})
        self.assertEqual(search.compute(q)['status'], 'UNRESOLVED')
        q['variables']['X'] = 0
        self.assertEqual(search.compute(q)['status'], 'FEASIBLE')
        q['state']['objects'][-1]['mana_cost'] = ['{S}']
        self.assertEqual(search.compute(q)['status'], 'UNSUPPORTED')
        q = request([], [], [source('one', 'a', '{1}, {T}', 'G', 1, [])], ['one'], {})
        q['sources'][0]['definition']['outputs'][0]['quantity'] = dict(op='variable', name='Y')
        self.assertEqual(search.compute(q)['status'], 'INFEASIBLE')  # no seed, even optimistically
        q['sources'][0]['definition']['cost'] = '{T}'
        q['objective']['mandatory'] = []
        r = search.compute(q)
        self.assertEqual((r['counts'], r['complete'], r['best']),
                         ({'FEASIBLE': 1, 'UNRESOLVED': 1}, False, []))
        q['state']['objects'][-1].pop('owner')
        self.assertEqual(search.compute(q)['status'], 'UNRESOLVED')
        q['state']['objects'][-1]['mana_cost'] = ['{C}']
        self.assertEqual(search.compute(q)['status'], 'INFEASIBLE')

    def test_prefix_bounds(self):
        lots = [dict(id=k, amount=1000000, kind=k, uses=[]) for k in 'GR']
        s = source('one', 'a', '{1}, {T}', 'G', 1, [])
        outputs = s['definition']['outputs']
        outputs.append(dict(outputs[0], kind='R', id='second'))
        q = request(['{X}'], lots, [s], ['one'], {})
        for charge, preserve, status in ((1, {}, 'REFUSED'), (2, {}, 'UNRESOLVED'),
                                         (2, {'G': 1000000}, 'REFUSED')):
            s['definition']['cost'] = '{%s}, {T}' % charge
            q['objective']['preserve'] = preserve
            r = search.compute(q)
            self.assertEqual(r['status'], status)
            self.assertFalse(r['complete'])
            if status == 'REFUSED':
                self.assertEqual(r['obstacles'], {'QUANTITY_LIMIT': 1})
        q['pool'] = []
        q['objective']['preserve'] = {}
        x, y = (dict(op='variable', name=v) for v in 'XY')
        outputs[0]['quantity'] = dict(op='sum', terms=[x, dict(op='sum', terms=[x, y])])
        q['variables']['X'] = 600000
        self.assertEqual(search.compute(q)['obstacles'], {'QUANTITY_LIMIT': 1})

    def test_changes(self):
        q, edits = fixture('blocked'), fixture('edits')
        r = reports.changes(q, edits)
        self.assertEqual((r['minimum_edits'], r['necessary'], r['sufficient']),
                         (2, [0, 1], [[0, 1], [0, 1, 2]]))
        self.assertEqual(len(r['scenarios']), 8)
        q = request(['{X}'], [], [], [], {})
        edit = dict(subject='variables', field='X', value=0)
        r = reports.changes(q, [edit])
        self.assertEqual((r['minimum_edits'], r['necessary'], r['sufficient']), (None, [], [[0]]))
        self.assertEqual(reports.replay(q, r, edits=[edit], expected_id=r['report_id']), r)
        for bad in ([edit, edit], [dict(subject='object:a', field='id', value='b')], edits):
            with self.assertRaises(Invalid):
                reports.changes(q, bad)

    def test_evidence(self):
        q = pair(['{W}', '{U}'])
        r = reports.evaluate(q)
        self.assertEqual(r['input_id'], contract.identity(q['version'], q, 'input_id'))
        ID = r['report_id']
        self.assertEqual(reports.replay(q, r, expected_id=ID), r)
        p = r['plans'][0]
        for change in (dict(score=[]), dict(tapped=[]), dict(modes={}), dict(legal=True),
                       dict(id='substitute'), dict(allocation=dict(p['allocation'], assignments=[]))):
            with self.assertRaises(Invalid):
                reports.detail(q, dict(p, **change), verify=True)
        for key, replacement in (('authority', {}), ('complete', False), ('examples', []),
                                 ('implementation_id', 'old'), ('best', [])):
            forged = contract.seal(reports.VERSION, dict(r, **{key: replacement}), 'report_id')
            with self.assertRaises(Invalid):
                reports.replay(q, forged, expected_id=forged['report_id'])
        q['sources'][0]['definition']['choices']['dye'].reverse()
        with self.assertRaises(Invalid):
            reports.detail(q, p, verify=True)
        with self.assertRaises(Invalid):
            reports.replay(q, r, expected_id=ID)

    def test_shape(self):
        for obj in (dict(budget=True), dict(budget=1025), dict(preserve={'missing': 1}),
                    dict(shared=[['a:dye', 'a:dye']]), dict(rank=['strategy']),
                    dict(select={'cast': {}}), dict(protect=['absent']), dict(mandatory=['a', 'a'])):
            q = pair([])
            q['objective'].update(obj)
            with self.assertRaises(Invalid):
                search.compute(q)
        q = pair([])
        for bad in (dict(q, legal=True), dict(q, sources=q['sources'] * 2),
                    dict(q, state=dict(objects=q['state']['objects'] * 2))):
            with self.assertRaises(Invalid):
                search.compute(bad)
        q['objective']['mandatory'] = []
        q['sources'][1]['when'] = dict(op='execute')
        with self.assertRaises(Invalid):
            search.compute(q)
        q['sources'][1]['when']['x'] = q
        with self.assertRaises(Invalid):
            reports.evaluate(q)
