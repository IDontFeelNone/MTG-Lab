"""PM-278-001. Uncertainty belongs to the affected history, even if visited first."""
from copy import deepcopy
from itertools import product
import unittest

from card_intelligence.state_mana.model import Invalid
from card_intelligence.transitions import engine, reports, search, state
from test_planning import fixture as prior
from test_transitions import simple, mana, case


def question(op='spend', first=True, gap=None):
    q = simple(cost=['{1}'])
    q['objective']['depth'] = 1
    mystery = dict(id='mystery')
    if gap:
        mystery['zone'] = dict(status=gap)
    q['state']['objects'].append(mystery)
    rule = dict(id='observe', on=op, watch='mystery', effects=[mana()])
    q['listeners'] = [rule]
    if op == 'spend':
        rule.update(kind='R')
        q['pool'] = [dict(id='a' if first else 'z', kind='R', amount=1, uses=[]),
                     dict(id='b', kind='U', amount=1, uses=[])]
    else:
        rule.update(object='a')
        action, = q['actions']
        del action['cost']
        action['extra'] = [dict(op=op, objects=list('ab' if first else 'ba'))]
        for key in 'ab':
            q['state']['objects'].append(
                dict(id=key, zone='hand', owner='A') if op == 'discard' else
                dict(id=key, zone='battlefield', controller='A', tapped=False))
    return q


class AlternativeIsolation(unittest.TestCase):
    def partial(self, q, reason, category='UNRESOLVED', prune=True):
        original = deepcopy(q)
        r = search.compute(q, prune=prune)
        self.assertEqual(q, original)
        self.assertEqual((r['status'], r['complete'], r['best'], r['stop']),
                         ('FEASIBLE', False, [], None))
        self.assertGreater(r['gaps'][category], 0)
        self.assertGreater(r['obstacles'][reason], 0)
        p, = r['plans']
        self.assertTrue(search.verify(q, p)['verified'])
        return p

    def test_payment_and_object_permutations(self):
        for op, first, gap, prune, reverse in product(
                ('spend', 'sacrifice', 'discard', 'tap'), (True, False),
                (None, 'UNKNOWN', 'UNAVAILABLE', 'CONTRADICTORY', 'UNSUPPORTED'),
                (True, False), (True, False)):
            with self.subTest(op=op, first=first, gap=gap, prune=prune, reverse=reverse):
                q = question(op, first, gap)
                if reverse:
                    q['pool'].reverse()
                    q['state']['objects'].reverse()
                p = self.partial(q, 'WATCH_ZONE_' + (gap or 'MISSING'),
                                 'UNSUPPORTED' if gap == 'UNSUPPORTED' else 'UNRESOLVED', prune)
                d, = p['decisions']
                self.assertFalse(d['listeners'] or p['final']['stack'])
                if op == 'spend':
                    self.assertEqual(d['payment'], [dict(lot='b', kind='U', action='go',
                                                         requirement='generic', amount=1)])
                    self.assertEqual(state.balances(p['final'])['R'], 1)
                else:
                    self.assertEqual(d['costs'], ['b'])
                    self.assertEqual(p['final']['generations']['a'], 0)
                    self.assertEqual(p['final']['generations']['b'], int(op != 'tap'))

    def test_original_witness_and_evidence_binding(self):
        # Independent pre-correction witnesses from the original requests.
        for op, witness in [('spend', 'sha256:84ef86de5bc2b09f213a91500d158d465a2b4631fe5f4d1da2763f71e373bd4d'), ('sacrifice', 'sha256:2a86dc41815761fe09fa873e3bc3d86c2182721bd332c1cb69d60a79fb406a04')]:
            q = question(op)
            r = reports.evaluate(q)
            plan, = r['plans']
            self.assertEqual(plan['id'], witness)
            detail = reports.detail(q, plan)
            self.assertTrue(detail['verified'])
            self.assertFalse(detail['trace'][0]['detected'])
            self.assertEqual(reports.replay(q, r, expected_id=r['report_id']), r)
            with self.assertRaises(Invalid):
                reports.detail(question(op, False), plan)
            corrupt = deepcopy(plan)
            corrupt['decisions'][0]['listeners'].append('observe')
            with self.assertRaises(Invalid):
                reports.detail(q, corrupt)

    def test_only_blocked_and_only_known(self):
        for gap in (None, 'UNKNOWN', 'UNSUPPORTED'):
            q = question(gap=gap)
            q['pool'].pop()
            r = search.compute(q)
            self.assertEqual(r['status'], 'UNSUPPORTED' if gap == 'UNSUPPORTED' else 'UNRESOLVED')
            self.assertFalse(r['plans'] or r['complete'])
        q = question()
        q['state']['objects'][1]['zone'] = 'exile'
        r = search.compute(q)
        self.assertTrue(r['complete'])
        self.assertEqual(len(r['plans']), 2)
        self.assertEqual(len(r['best']), 2)
        q['state']['objects'][1]['zone'] = 'battlefield'
        r = search.compute(q)
        self.assertTrue(r['complete'])
        self.assertEqual(len(r['plans']), 1)
        self.assertFalse(r['gaps'])

    def test_listener_evidence_survives_reordering(self):
        q = question()
        q['state']['objects'].append(dict(id='opaque', zone=dict(status='UNSUPPORTED')))
        q['listeners'].append(dict(q['listeners'][0], id='other', watch='opaque'))
        for _ in range(2):
            r = search.compute(q)
            self.assertEqual(r['gaps'], {'UNSUPPORTED': 1, 'UNRESOLVED': 1})
            self.assertEqual(r['obstacles'], {'WATCH_ZONE_MISSING': 1, 'WATCH_ZONE_UNSUPPORTED': 1})
            self.assertEqual(len(r['plans']), 1)
            q['listeners'].reverse()

    def test_condition_and_refused_payment(self):
        q = question()
        rule, = q['listeners']
        del rule['watch']
        rule['condition'] = dict(op='compare', test='ge',
                                 left=dict(op='variable', name='X'), right=dict(op='constant', value=1))
        self.partial(q, 'CONDITION_FACTS')
        del q['listeners']
        q['pool'][1]['amount'] = 1000000
        q['actions'][0]['effects'] = [mana('U')]
        p = self.partial(q, 'QUANTITY_LIMIT', 'REFUSED')
        self.assertEqual(p['decisions'][0]['payment'][0]['lot'], 'b')
        self.assertEqual(state.balances(p['final'])['U'], 1000000)

    def test_hybrid_pricing_isolates_overflow(self):
        q = question()
        q['listeners'] = []
        q['pool'][0]['amount'] = 1000000
        a = q['actions'][0]
        for field in ('variable', 'surcharge'):
            a['cost'] = ['{2/U}']
            if field == 'variable':
                q['variables'] = dict(X=1000000)
                a['cost'].append('{X}')
            else:
                a['surcharge'] = dict(op='constant', value=1000000)
            p = self.partial(q, 'QUANTITY_LIMIT', 'REFUSED')
            self.assertEqual(p['decisions'][0]['modes'], {'0': 'U'})
            a['modes'] = {'0': 'generic'}
            self.assertEqual(search.compute(q)['status'], 'REFUSED')
            a.pop('modes')
        q = question()
        q['actions'][0]['cost'] = ['{R/W}']
        q['pool'][1]['kind'] = 'W'
        self.assertEqual(self.partial(q, 'WATCH_ZONE_MISSING')['decisions'][0]['modes'], {'0': 'W'})

    def test_only_required_target_facts(self):
        q = question()
        q['listeners'] = []
        candidate = q['state']['objects'][1]
        candidate.update(zone={'status': 'UNSUPPORTED'}, tapped={'status': 'UNSUPPORTED'})
        pick = dict(candidates=['mystery'], zone='battlefield', where=[])
        q['actions'][0].update(cost=[], select=pick)
        self.assertEqual(search.compute(q)['status'], 'UNSUPPORTED')
        candidate['zone'] = 'battlefield'
        self.assertEqual(search.compute(q)['status'], 'FEASIBLE')
        pick['where'] = [{'field': 'tapped', 'is': True}]
        for status in ('UNSUPPORTED', 'UNKNOWN', 'UNAVAILABLE', 'CONTRADICTORY'):
            candidate['tapped'] = {'status': status}
            self.assertEqual(search.compute(q)['status'],
                             'UNSUPPORTED' if status == 'UNSUPPORTED' else 'UNRESOLVED')
        candidate['tapped'] = {'status': 'UNSUPPORTED'}
        candidate['zone'] = 'graveyard'
        self.assertEqual(search.compute(q)['status'], 'INFEASIBLE')

    def test_targets_and_producer_bindings(self):
        q = question()
        q['listeners'] = []
        q['actions'][0].update(cost=[], select=dict(candidates=['mystery', 'x'],
                                                    zone='battlefield', where=[]))
        for _ in range(2):
            p = self.partial(q, 'TARGET_FACTS')
            self.assertEqual(p['decisions'][0]['selected'], 'x')
            q['actions'][0]['select']['candidates'].reverse()
        q = question()
        q['actions'] = [dict(kind='produce', object='x', id='go', definition=dict(
            version='mechanical-output-v1', choices=dict(hue=['W', 'U']), policies={}, cost='{T}',
            outputs=[dict(id='lot', kind='$hue', quantity=dict(op='constant', value=1))]))]
        for color, expected in [('W', 'U'), ('U', 'W')]:
            q['listeners'][0].update(on='mana', kind=color)
            plan = self.partial(q, 'WATCH_ZONE_MISSING')
            self.assertEqual(plan['decisions'][0]['bindings'], dict(hue=expected))

    def test_window_sources_and_payment_taps(self):
        q = prior('reverse')
        focus, gather = [dict(row, kind='produce') for row in q.pop('sources')]
        focus['during'] = 'cast'
        q.update(version='mechanical-transitions-v1',
                 actions=[focus, dict(focus, id='twin'), gather, *q.pop('goals')],
                 objective=dict(required=['cast'], depth=2, budget=32, settled=False))
        q['state']['objects'].append(dict(id='mystery', types=[]))
        for label, other in [('focus', 'twin'), ('twin', 'focus')]:
            q['listeners'] = [dict(id='observe', on='tap', action=label, watch='mystery', effects=[])]
            p = self.partial(q, 'WATCH_ZONE_MISSING')
            self.assertEqual(p['order'], ['gather', other, 'cast'])

    def test_ordered_resolutions_and_optional_subsets(self):
        q = simple()
        q.update(order='choice', passes='both', listeners=[
            dict(id='award', on='activate', effects=[mana()]),
            dict(id='remove', on='activate', effects=[dict(
                op='move', object='x', to='exile', **{'from': 'battlefield'})]),
            dict(id='watch', on='mana', watch='x', effects=[])])
        q['listeners'][2].update(condition=dict(op='compare', test='ge',
              left=dict(op='variable', name='Y'), right=dict(op='constant', value=1)))
        for _ in range(2):
            p = self.partial(q, 'CONDITION_FACTS')
            self.assertEqual([d['resolve'].split(':')[-1] for d in p['decisions'][1:]],
                             ['remove', 'award'])
            q['listeners'].reverse()
        q['order'] = 'fixed'
        q['listeners'][0]['optional'] = True
        p = self.partial(q, 'CONDITION_FACTS')
        self.assertEqual(len(p['decisions'][0]['listeners']), 1)

    def test_global_stops_are_not_branch_failures(self):
        q = question()
        d = search.domain(q)
        run = search.Run()
        run.work = search.MAX_WORK - 1
        with self.assertRaisesRegex(search.Stop, 'WORK_LIMIT'):
            list(engine.edges(d, state.initial(d), 1, run))
        q['pool'].append(dict(id='c', amount=1, kind='U', uses=[]))
        q['objective']['budget'] = 1
        r = search.compute(q)
        self.assertEqual((r['stop'], r['complete'], len(r['plans'])), ('SEARCH_BUDGET', False, 1))
        self.assertIn('WATCH_ZONE_MISSING', r['obstacles'])
        self.assertEqual(search.compute(case('8C1'))['stop'], 'WITNESS_STORAGE_LIMIT')
