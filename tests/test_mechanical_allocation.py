"""Independent finite allocation checks over hypothetical lots and costs."""
from collections import Counter
from copy import deepcopy
from functools import lru_cache
from itertools import product
from random import Random
import unittest

from card_intelligence.procedures.allocation import allocate
from card_intelligence.state_mana.model import Invalid
from gameplay_rules.costs import plan_mana_payment


def lot(name, kind='G', amount=1, after=-1, uses=()):
    return dict(id=name, kind=kind, amount=amount, after=after, uses=list(uses))


def demands(*costs):
    return [dict(id=str(i), cost=cost) for i, cost in enumerate(costs)]


def minimum_missing(lots, actions):
    """Try every unit's eligible lot choices (or leave the unit unfilled)."""
    units = [(i, symbol) for i, action in enumerate(actions)
             for symbol, n in action['cost'].items() for _ in range(n)]

    @lru_cache(None)
    def search(index, left):
        if index == len(units):
            return 0
        stage, symbol = units[index]
        options = [1 + search(index + 1, left)]
        for k, item in enumerate(lots):
            if left[k] == 0 or stage <= item['after']:
                continue
            if item['uses'] and actions[stage]['id'] not in item['uses']:
                continue
            if symbol != 'generic' and symbol != item['kind']:
                continue
            rest = list(left)
            rest[k] -= 1
            options.append(search(index + 1, tuple(rest)))
        return min(options)

    return search(0, tuple(item['amount'] for item in lots))


class Allocation(unittest.TestCase):
    def compare(self, lots, actions, *, check_payment=False):
        expected = minimum_missing(lots, actions)
        result = allocate(lots, actions)
        self.assertEqual(result['feasible'], expected == 0, (lots, actions))
        self.assertEqual(sum(row['missing'] for row in result['failed']), expected)
        if expected:
            self.assertEqual((result['assignments'], result['remaining']), ([], {}))
            return
        inventory = {item['id']: item for item in lots}
        left = {name: item['amount'] for name, item in inventory.items()}
        self.assertLessEqual({row['action'] for row in result['assignments']},
                             {action['id'] for action in actions})
        for stage, action in enumerate(actions):
            paid, need, pool = Counter(), Counter(action['cost']), Counter()
            for name, item in inventory.items():
                if item['after'] < stage:
                    pool[item['kind']] += left[name]
            for row in result['assignments']:
                if row['action'] != action['id']:
                    continue
                name, n = row['lot'], row['amount']
                item = inventory[name]
                self.assertLess(item['after'], stage)
                if item['uses']:
                    self.assertIn(action['id'], item['uses'])
                self.assertEqual(item['kind'], row['kind'])
                self.assertIn(row['requirement'], ('generic', item['kind']))
                self.assertGreater(n, 0)
                self.assertLessEqual(n, left[name])
                left[name] -= n
                need[row['requirement']] -= n
                paid[item['kind']] += n
            self.assertFalse(any(need.values()))
            if check_payment:
                exact = action['cost'].copy()
                cost = dict(kind='mana', generic=exact.pop('generic', 0), colored=exact,
                            known=True, unsupported=[])
                self.assertEqual(plan_mana_payment(cost, pool, tuple('WUBRGC'), paid).status, 'LEGAL')
        self.assertEqual(result['remaining'], left)

    def test_two_lot_exhaustive(self):
        # 16² availability / use / kind pairs times 5² ordered cost pairs.
        variants = list(product('GC', (-1, 0), ((), ('0',), ('1',), ('absent',))))
        costs = ({}, {'generic': 1}, {'G': 1}, {'C': 1}, {'G': 1, 'generic': 1})
        for a, b, x, y in product(variants, variants, costs, costs):
            self.compare([lot('a', a[0], 1, a[1], a[2]), lot('b', b[0], 1, b[1], b[2])],
                         demands(x, y))

    def test_capacities_differential(self):
        rng = Random(382475)
        for _ in range(500):
            lots = [lot(str(k), rng.choice('UCG'), rng.randrange(4), rng.choice((-1, -1, 0, 1)),
                        rng.choice(((), (), ('0', '2'), ('1',), ('0', '1', '2')))) for k in range(4)]
            actions = demands(*(dict(Counter(rng.choices(('U', 'C', 'G', 'generic', 'generic'),
                                                         k=rng.randrange(4)))) for _ in range(3)))
            self.compare(lots, actions, check_payment=True)

    def test_lookahead_and_ownership(self):
        lots = [lot('a', 'C'), lot('b', 'G', 2, uses=['0', '1']), lot('c', 'G', 2, uses=['0'])]
        actions = demands({'generic': 2}, {'G': 2}, {'C': 1})
        before = deepcopy((lots, actions))
        result = allocate(lots, actions)
        self.assertEqual([r['lot'] for r in result['assignments']], ['c', 'b', 'a'])
        self.assertEqual((lots, actions), before)
        self.assertEqual(result, allocate(lots[::-1], actions))
        self.compare(lots, actions, check_payment=True)

    def test_self_funding_future_and_distinct_use(self):
        cases = [([lot('a', after=0)], demands({'G': 1})),
                 ([lot('a', after=1)], demands({'generic': 1}, {})),
                 ([lot('a')], demands({'generic': 1}, {'G': 1})),
                 ([lot('a')], demands({'C': 1})),
                 ([lot('a', uses=['elsewhere'])], demands({'G': 1}))]
        for lots, actions in cases:
            result = allocate(lots, actions)
            self.assertEqual(result['failed'][0]['missing'], 1)
            self.compare(lots, actions)
        self.compare([lot('a', after=0)], demands({}, {'G': 1}), check_payment=True)

    def test_limits_apply_per_live_kind_after_costs(self):
        n = 1_000_000
        full = [lot('one', amount=n), lot('two', 'C', n)]
        actions = demands({'G': n, 'C': n}, {'G': n})
        later = lot('more', amount=n, after=0)
        result = allocate(full + [later], actions)
        self.assertEqual(result['remaining'], {'one': 0, 'two': 0, 'more': 0})
        for lots, actions in [(full + [lot('extra')], []),
                              (full + [later], demands({'G': n - 1}, {'G': n})),
                              (full + [later], demands({})),
                              ([lot('large', amount=n + 1)], []),
                              ([], demands({'generic': n + 1}))]:
            with self.assertRaisesRegex(Invalid, 'QUANTITY_LIMIT'):
                allocate(lots, actions)

    def test_overflow_refuses_without_claiming_infeasibility(self):
        # Sorted witness spends 'a'. Spending 'b' would also match and
        # leave room for 'c', so an overflow cannot prove a shortage.
        lots = [lot('a', 'U'), lot('b', amount=1_000_000), lot('c', after=0)]
        with self.assertRaisesRegex(Invalid, 'QUANTITY_LIMIT'):
            allocate(lots, demands({'generic': 1}))

    def test_full_dimensions(self):
        lots = [lot(str(i), 'WUBRGC'[i % 6], 80_000) for i in range(72)]
        actions = demands(*[dict.fromkeys((*'WUBRGC', 'generic'), 80_000) for _ in range(10)])
        result = allocate(lots, actions)
        self.assertTrue(result['feasible'])
        self.assertEqual(sum(result['remaining'].values()), 160_000)
        self.assertEqual(result, allocate(lots[::-1], actions))
        for sources, costs in [(lots + [lot('extra')], actions), (lots, actions + [dict(id='x', cost={})]),
                               ([lot('a', uses=['x'] * 11)], [])]:
            with self.assertRaisesRegex(Invalid, 'ALLOCATION_LIMIT'):
                allocate(sources, costs)

    def test_closed_shapes(self):
        a = lot('a')
        for bad in [None, dict(a, unknown=True), dict(a, id=''), dict(a, id='a' * 81),
                    dict(a, id='é'), dict(a, uses=['x', 'x']), dict(a, uses=[[]]),
                    dict(a, uses=()), dict(a, kind='generic'), dict(a, amount=False),
                    dict(a, amount=-1), dict(a, after=True), dict(a, after=0), dict(a, after=-2)]:
            with self.assertRaisesRegex(Invalid, 'INVALID_ALLOCATION'):
                allocate([bad], [])
        for lots, actions in [([a, a], []), ([], demands({}) * 2), ([a], demands({'X': 0})),
                              ([], demands({'C': False})), ([], demands({'C': 1.0})),
                              ([], demands({'C': -1})), ([], demands([])), ((), []), ([], ())]:
            with self.assertRaisesRegex(Invalid, 'INVALID_ALLOCATION'):
                allocate(lots, actions)
