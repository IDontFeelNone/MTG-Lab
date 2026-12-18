"""Individual-unit reference and adversarial replay for single-action payments."""

from collections import Counter, defaultdict
from copy import deepcopy
from itertools import product
import unittest

from card_intelligence.state_mana import model as m
from card_intelligence.transitions import payment


def lot(name, kind='W', amount=1, uses=()):
    return dict(id=name, kind=kind, amount=amount, uses=list(uses))


def plans(lots, cost, reserve=None):
    return list(payment.options(lots, 'pay', cost, reserve or {}, lambda: None))


def reference(lots, reserve):
    """Assign every physical unit to idle, exact or generic, then group by cost."""
    units = [lot for lot in lots for _ in range(lot['amount'])]
    expected = defaultdict(set)
    for choices in product(('idle', 'exact', 'generic'), repeat=len(units)):
        left = {lot['id']: 0 for lot in lots}
        amounts, edges = Counter(), Counter()
        for item, choice in zip(units, choices):
            label = item['id']
            if choice == 'idle':
                left[label] += 1
            elif item['uses'] and 'pay' not in item['uses']:
                break
            else:
                symbol = item['kind'] if choice == 'exact' else choice
                amounts[symbol] += 1
                edges[label, symbol] += 1
        else:
            if all(left[label] >= n for label, n in reserve.items()):
                key = tuple(amounts[s] for s in ('C', 'W', 'generic'))
                expected[key].add((tuple(sorted(edges.items())), tuple(sorted(left.items()))))
    return expected


class TransitionPayment(unittest.TestCase):
    def test_exhaustive_two_lots(self):
        variants = [(kind, n, route, keep) for kind, n, route in
                    product('CW', (1, 2), ((), ('pay',), ('other',))) for keep in range(n + 1)]
        for a, b in product(variants, repeat=2):
            lots = [lot('a', *a[:3]), lot('b', *b[:3])]
            reserve = {label: n for label, n in [('a', a[3]), ('b', b[3])] if n}
            expected = reference(lots, reserve)
            for key in product(range(2), range(2), range(3)):
                cost = dict(zip(('C', 'W', 'generic'), key))
                observed = plans(lots, cost, reserve)
                actual = {(tuple(sorted(((r['lot'], r['requirement']), r['amount'])
                                        for r in p['assignments'])),
                           tuple(sorted(p['remaining'].items()))) for p in observed}
                self.assertEqual(len(observed), len(actual))
                self.assertEqual(actual, expected[key], (lots, cost, reserve))

    def test_distinct_edges_and_canonical_replay(self):
        lots, cost = [lot('a'), lot('b')], {'W': 1, 'generic': 1}
        first, second = plans(lots, cost)
        self.assertEqual(first['remaining'], second['remaining'])
        self.assertEqual([first, second], plans(lots[::-1], dict(generic=1, W=1)))
        self.assertEqual([p['assignments'][0]['lot'] for p in (first, second)], ['a', 'b'])
        for plan in (first, second):
            steps = payment.audit(lots, 'pay', cost, {}, plan)
            self.assertEqual(steps[0]['paid'], {'W': 2})
            self.assertEqual(payment.rebuild(lots, 'pay', cost, {}, plan['assignments']),
                             (plan, steps))
            with self.assertRaisesRegex(m.Invalid, 'INCONSISTENT_WITNESS'):
                payment.rebuild(lots, 'pay', cost, {}, plan['assignments'][::-1])

    def test_route_changes_next_payment(self):
        lots = [lot('a', 'C'), lot('b', 'C', uses=['pay']), lot('c', 'W', uses=['later'])]
        options = plans(lots, {'generic': 1})
        outcomes = []
        for plan in options:
            after = [dict(x, amount=plan['remaining'][x['id']]) for x in lots]
            outcomes.append(list(payment.options(after, 'later', dict(C=1), {}, lambda: None)))
        self.assertEqual([len(rows) for rows in outcomes], [0, 1])
        self.assertEqual(outcomes[1][0]['remaining'], dict(a=0, b=0, c=1))

    def test_owned_results_and_interrupted_large_branch(self):
        n = m.MAX_QUANTITY
        lots, cost, keep = [lot('a', 'W', n), lot('b', 'C', n)], dict(W=1, generic=n-1), {'b': 1}
        original = deepcopy((lots, cost, keep))
        work = 0

        def tick():
            nonlocal work
            work += 1
            if work > 6:
                raise m.Invalid('WORK_LIMIT')

        stream = payment.options(lots, 'pay', cost, keep, tick)
        first = next(stream)
        self.assertEqual(first['remaining'], dict(a=0, b=n))
        first['remaining'].clear()
        first['assignments'][0].clear()
        second = next(stream)
        self.assertEqual(second['remaining'], dict(a=1, b=n-1))
        payment.audit(lots, 'pay', cost, keep, second)
        with self.assertRaisesRegex(m.Invalid, 'WORK_LIMIT'):
            next(stream)
        self.assertEqual((lots, cost, keep), original)

    def test_limits_and_empty_cost(self):
        n = m.MAX_QUANTITY
        self.assertEqual(plans([], {}), [dict(feasible=True, failed=[], remaining={}, assignments=[])])
        lots = [lot(str(i), amount=n // 40) for i in range(40)]
        one, = plans(lots, dict(generic=n))
        self.assertEqual(len(one['assignments']), 40)
        payment.audit(lots, 'pay', dict(generic=n), {}, one)
        with self.assertRaisesRegex(m.Invalid, 'ALLOCATION_LIMIT'):
            plans(lots + [lot('more', amount=0)], {})
        with self.assertRaisesRegex(m.Invalid, 'QUANTITY_LIMIT'):
            plans([lot('a', amount=n), lot('b', uses=['later'])], {'W': 1}, {'a': n - 1})
        with self.assertRaisesRegex(m.Invalid, 'QUANTITY_LIMIT'):
            plans([], {'generic': n + 1})
        with self.assertRaises(m.Invalid):
            plans([dict(lot('self'), after=0)], dict(W=1))

    def test_untrusted_reconstruction(self):
        lots = [lot('a', amount=3), lot('b', uses=['later']), lot('c', 'C')]
        cost, keep = dict(W=2), {'a': 1}
        plan, = plans(lots, cost, keep)
        row, = plan['assignments']
        unit = dict(row, amount=1)
        for rows in (None, {}, [], [[]], [{}], [dict(row, lot=[])], [unit, unit],
                     [unit, dict(unit, lot='b')], [unit, dict(unit, lot='c', kind='C')],
                     [dict(row, amount=True)], [dict(row, amount=3)], [dict(row, lot='future')],
                     [dict(row, action='other')], [dict(row, requirement='generic')]):
            with self.assertRaises(m.Invalid):
                payment.rebuild(lots, 'pay', cost, keep, rows)
        with self.assertRaises(m.Invalid):
            payment.rebuild(lots, 'pay', cost, {'a': 2}, [row])
        plan['remaining']['b'] = 0
        with self.assertRaises(m.Invalid):
            payment.audit(lots, 'pay', cost, keep, plan)
