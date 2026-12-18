"""Adverse continuation keys and permanent PM-278-001/002 sibling controls."""
from copy import deepcopy
from itertools import permutations, product
import unittest

from card_intelligence.families import graph
from card_intelligence.state_mana.model import Invalid
from test_planning import fixture as planning_fixture
from test_transition_isolation import question as isolated
from test_transition_order import lot, permanent, producer, question as opposing
from test_transitions import simple


def family(root, **fields):
    return dict(version='mechanical-families-v1', root=root, **fields)


def paths(result):
    return [graph.select(result, i) for i in range(result['count'])]


class FamilyInvariance(unittest.TestCase):
    def incomplete(self, result, status):
        self.assertEqual(result['status'], status)
        self.assertFalse(result['complete'])
        for field in 'count', 'best_count', 'best_score', 'depths':
            self.assertIsNone(result[field])

    def test_gap_after_converging_prefixes(self):
        # Both preparatory orders reach the same place. Whichever lot or
        # object is tried first, b works and the other choice remains open.
        for op, first, gap, optimize in product(
                ('spend', 'sacrifice', 'discard'), (True, False),
                (None, 'UNKNOWN', 'UNAVAILABLE', 'CONTRADICTORY', 'UNSUPPORTED'),
                (True, False)):
            with self.subTest(op=op, first=first, gap=gap, optimize=optimize):
                q = isolated(op, first, gap)
                q['actions'][0]['requires'] = ['left', 'right']
                q['actions'].extend(dict(kind='activate', id=k, object='x') for k in ('left', 'right'))
                q['objective'].update(depth=3, rank=['steps'])
                if not first:
                    q['state']['objects'].reverse()
                    q['actions'].reverse()
                    q['pool'].reverse()
                r = graph.compute(family(q), optimize=optimize)
                self.incomplete(r, 'FEASIBLE')
                self.assertIsNone(r['stop'])
                self.assertIn('UNSUPPORTED' if gap == 'UNSUPPORTED' else 'UNRESOLVED', r['gaps'])
                seen = []
                for i in range(2):
                    left, right, decision = graph.select(r, i)
                    seen.append((left['action'], right['action']))
                    self.assertEqual(decision['listeners'], [])
                    if op == 'spend':
                        self.assertEqual(decision['payment'][0]['lot'], 'b')
                    else:
                        self.assertEqual(decision['costs'], ['b'])
                self.assertCountEqual(seen, [('left', 'right'), ('right', 'left')])

    def test_refusal_and_global_stop(self):
        from card_intelligence.families import reports

        q = isolated()
        q.pop('listeners')
        q['pool'][1]['amount'] = 1000000
        q['actions'][0]['effects'] = [dict(op='mana', kind='U', amount=1)]
        # Only spending U first leaves room for the added U.
        request = family(q)
        r = reports.evaluate(request)
        self.incomplete(r, 'FEASIBLE')
        self.assertIn('REFUSED', r['gaps'])
        witness, = reports.page(request)['witnesses']
        self.assertEqual(witness['decisions'][0]['payment'][0]['lot'], 'b')
        self.assertTrue(reports.verify(request, witness)['verified'])
        bad = deepcopy(witness)
        bad['decisions'][0]['payment'][0]['lot'] = 'a'
        with self.assertRaises(Invalid):
            reports.verify(request, bad)
        q['actions'][0]['effects'] = []
        q['objective']['budget'] = 1
        for name in 'az':
            q['pool'][0]['id'] = name
            r = graph.compute(request)
            self.incomplete(r, 'FEASIBLE')
            self.assertEqual(r['stop'], 'SEARCH_BUDGET')

    def test_concurrent_initial_and_generated_causes(self):
        # Two independent R occurrences and one U. Exactly the two schedules
        # with U last permit a main-speed tap after the three resolutions.
        for names, swap, priority, policy, optimize in product(
                ('az', 'za'), (False, True), (False, True),
                (None, 'fixed', 'choice', 'unknown'), (False, True)):
            with self.subTest(names=names, swap=swap, priority=priority, policy=policy, optimize=optimize):
                first, last = names
                q = opposing()
                q['state']['objects'].append(permanent('source'))
                components = [(last, 'R'), (first, 'U')]
                q['pool'] = [lot(first, 'R')]
                q['actions'].append(producer(last + '_source', 'source', components[::-1] if swap else components))
                pay, finish, _ = q['actions']
                pay['cost'].append('{R}')
                finish.update(speed='main', after=list(names))
                for key, rule in zip(names, q['listeners']):
                    rule['id'] = key
                q['objective'].update(depth=6, rank=['steps', 'actions', 'spent', 'max_remaining'])
                if swap:
                    pay['cost'].reverse()
                    q['state']['objects'].reverse()
                    q['actions'].reverse()
                if priority:
                    q['listeners'].reverse()
                if policy:
                    q['order'] = policy
                r = graph.compute(family(q), optimize=optimize)
                if policy == 'unknown':
                    self.incomplete(r, 'UNRESOLVED')
                    continue
                n = 2 if policy == 'choice' else int(not priority)
                self.assertTrue(r['complete'])
                self.assertEqual((r['count'], r['best_count']), (n, n))
                if n:
                    self.assertEqual(r['best_score'], [6, 3, 3, 0])
                orders = []
                for path in paths(r):
                    causes = tuple(row['resolve'] for row in path[2:5])
                    self.assertEqual(len(set(causes)), 3)
                    self.assertEqual([s.split(':')[-1] for s in causes], [first, first, last])
                    orders.append(causes)
                self.assertEqual(len(set(orders)), n)

    def test_same_zone_and_generation_different_link(self):
        # Two round trips leave identical boards and generations. Only when
        # the linking trip was last can its origin still be used.
        for linked, plain in permutations('az'):
            q = simple()
            q['state']['objects'].append(permanent('traveller'))
            q['actions'][0].update(object='traveller', link='door', requires=[linked, plain])
            for key in linked, plain:
                back = dict(op='move', object='traveller', to='battlefield',
                            controller='A', tapped=False, **{'from': 'exile'})
                if key == linked:
                    back['link'] = 'door'
                q['actions'].append(dict(id=key, kind='activate', object='x', effects=[
                    dict(op='move', object='traveller', to='exile', **{'from': 'battlefield'}), back]))
            for optimize in True, False:
                r = graph.compute(family(q), optimize=optimize)
                self.assertTrue(r['complete'])
                route, = paths(r)
                self.assertEqual([d['action'] for d in route], [plain, linked, 'go'])

    def test_zero_output_still_binds_choice(self):
        # The first producer adds no lot at either color. Its binding
        # determines whether the second producer can later supply U.
        for colors, shared in product(('WU', 'UW'), (False, True)):
            q = simple(cost=['{U}'], requires=['second'])
            for key, n in [('first', 0), ('second', 1)]:
                q['state']['objects'].append(permanent(key))
                a = producer(key, key, [('unit', '$dye')])
                a['definition']['choices'] = dict(dye=list(colors))
                a['definition']['outputs'][0]['quantity']['value'] = n
                if n:
                    a['requires'] = ['first']
                q['actions'].append(a)
            if shared:
                q['objective']['shared'] = [['first:dye', 'second:dye']]
            for optimize in True, False:
                r = graph.compute(family(q), optimize=optimize)
                self.assertTrue(r['complete'])
                self.assertCountEqual([p[0]['bindings']['dye'] for p in paths(r)],
                                      ['U'] if shared else ['U', 'W'])

    def test_identical_action_set_different_progress(self):
        q = simple()
        q['actions'] = [dict(kind='activate', id=k, object='x') for k in 'abc']
        q['objective'].update(required=['c'], depth=3)
        # Once a and b have both fired, the recorded objects, actions, pool
        # and occurrences are identical. The second checkpoint may be absent.
        for order in ('abc', 'bac'):
            request = family(q, stages=[dict(fresh_action=k) for k in order])
            for optimize in True, False:
                r = graph.compute(request, optimize=optimize)
                self.assertTrue(r['complete'])
                path, = paths(r)
                self.assertEqual([row['action'] for row in path], list(order))

    def test_responding_to_selected_incarnation(self):
        # The only difference on the two pending branches is the chosen
        # target. Blinking x leaves the visible board unchanged but revokes
        # the old x target. Only a selection of y can reach the finish.
        q = simple(requires=['blink'], after=['mark'])
        q['objective'].update(depth=4)
        q['passes'] = 'both'
        q['state']['objects'].append(permanent('y'))
        pick = dict(candidates=['x', 'y'], zone='battlefield', where=[])
        q['actions'].extend([
            dict(kind='activate', id='mark', object='y', stack=True, select=pick),
            dict(kind='activate', id='blink', object='y', respond_to='mark', effects=[
                {'op': 'move', 'object': 'x', 'from': 'battlefield', 'to': 'exile'},
                {'op': 'move', 'object': 'x', 'from': 'exile', 'to': 'battlefield',
                 'controller': 'A', 'tapped': False}])])
        q['actions'][0]['object'] = 'y'
        for _ in range(2):
            for optimize in True, False:
                r = graph.compute(family(q), optimize=optimize)
                self.assertTrue(r['complete'])
                route, = paths(r)
                self.assertEqual(route[0]['selected'], 'y')
                self.assertEqual(route[1]['action'], 'blink')
                self.assertEqual(route[2]['resolve'], 'a1:mark')
                self.assertEqual(route[3]['action'], 'go')
            pick['candidates'].reverse()

    def test_inserted_action_is_not_an_extra_edge(self):
        q = planning_fixture('reverse')
        focus, gather = [dict(row, kind='produce') for row in q.pop('sources')]
        focus['during'] = 'cast'
        q.update(version='mechanical-transitions-v1', actions=[focus, gather, *q.pop('goals')],
                 objective=dict(required=['focus', 'cast', 'gather'], depth=2,
                                budget=32, settled=False, rank=['actions', 'steps']))
        for optimize in True, False:
            r = graph.compute(family(q), optimize=optimize)
            self.assertTrue(r['complete'])
            route, = paths(r)
            self.assertEqual([d['action'] for d in route], ['gather', 'cast'])
            self.assertEqual(route[1]['during']['action'], 'focus')
            self.assertEqual(r['best_score'], [3, 2])
