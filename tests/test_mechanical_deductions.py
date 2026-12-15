"""Independent integer payment schedules and partial procedure checks."""
import unittest
from test_mechanical_procedure import base, lot, producer, solve, fixed
from collections import Counter
from itertools import combinations_with_replacement, product
from random import Random

from card_intelligence.procedures.allocation import _check_subtotals
from card_intelligence.state_mana.model import Invalid

LIMIT = 1_000_000


def oracle(lots, demands, final_only=False):
    """Enumerate the actual balance vectors, retaining every legal choice."""
    states = {tuple(lot['amount'] for lot in lots)}
    for i, demand in enumerate(demands):
        available = [k for k, lot in enumerate(lots)
                     if lot['after'] < i and (not lot['uses'] or demand['id'] in lot['uses'])]
        following = set()
        # No assumptions about missing production. A known deduction may be
        # smaller than the cost, even zero, but only one lot can use each slot.
        for n in range(demand['cost']['generic'] + 1):
            for chosen in combinations_with_replacement(available, n):
                for state in states:
                    balance = list(state)
                    for k in chosen:
                        balance[k] -= 1
                    if min(balance, default=0) < 0:
                        continue
                    if not final_only or i == len(demands) - 1:
                        totals = Counter()
                        for left, lot in zip(balance, lots):
                            if lot['after'] <= i:
                                totals[lot['kind']] += left
                        if any(total > LIMIT for total in totals.values()):
                            continue
                    following.add(tuple(balance))
        states = following
    return bool(states)


def prefix(lots, demands, end):
    return [lot for lot in lots if lot['after'] < end], demands[:end]


def actual(lots, demands, incremental):
    try:
        if incremental:
            for end in range(1, len(demands) + 1):
                _check_subtotals(*prefix(lots, demands, end))
        else:
            _check_subtotals(lots, demands)
    except Invalid as exc:
        if exc.code != 'QUANTITY_LIMIT':
            raise
        return False
    return True


def case(costs, rows):
    return ([dict(id=f'lot{n}', kind=kind, amount=amount, after=after, uses=list(uses))
             for n, (kind, amount, after, uses) in enumerate(rows)],
            [dict(id=name, cost=dict(generic=cost)) for name, cost in zip('ABCDEF', costs)])


def controls():
    w, u = ('W', LIMIT, -1, ''), ('U', LIMIT, -1, 'A')
    first, second = ('W', 1, 0, ''), ('U', 1, 1, '')
    conflict = case((1, 1), [w, u, first, second])
    # A alone can spend W. Ignoring the first cap allows U at A and W at B.
    assert all(oracle(*prefix(*conflict, end), final_only=True) for end in (1, 2))
    yield 'conflicting prefixes', False, conflict
    yield 'U allowed at B', True, case((1, 1), [w, ('U', LIMIT, -1, 'B'), first, second])
    yield 'two slots at A', True, case((2, 0), [w, u, first, second])
    yield 'shared slot', False, case((1,), [w, u, first, ('U', 1, 0, '')])
    yield 'unfilled cost allowed', True, case((2,), [('W', 1, -1, ''), ('W', LIMIT, 0, '')])
    yield 'late release', False, case((1, 0), [('W', LIMIT, 0, ''), ('W', 1, 1, '')])
    yield 'spend after release', True, case((0, 1), [('W', LIMIT, 0, ''), ('W', 1, 1, '')])
    split = [('W', LIMIT - 1, -1, 'P'), ('W', 1, -1, ''), ('W', 2, 1, '')]
    yield 'one eligible unit twice', False, case((1, 1), split)
    yield 'late repair', False, case((0, 1), [w, first])
    yield 'reserve restricted U', True, case((1, 1), [w, u, ('W', 1, 1, ''), second])


def exhaustive():
    # P denotes the later proposal, outside the generic source costs.
    for routes in product(('', 'A', 'B', 'P'), repeat=2):
        for room in product((0, 1), repeat=2):
            initial = [(k, LIMIT - gap, -1, use) for k, gap, use in zip('WU', room, routes)]
            for outputs in product(('', 'W', 'U', 'WU'), repeat=2):
                rows = initial + [(k, 1, i, '') for i, kinds in enumerate(outputs) for k in kinds]
                for costs in product(range(3), repeat=2):
                    yield case(costs, rows)


def generated():
    rng = Random(276)
    for _ in range(750):
        labels = 'ABCD'[:rng.choice((3, 4))]
        kinds = rng.sample('WUBRGC', 3)
        def routes(start):
            return ''.join(action for action in labels[start:] + 'P' if rng.randrange(2))
        rows = []
        for k in kinds:
            small = rng.randint(1, 2)
            rows.extend([(k, LIMIT - rng.randrange(3) - small, -1, routes(0)),
                         (k, small, -1, routes(0))])
        for i in range(len(labels)):
            use = routes(i + 1)
            rows.extend((k, rng.randint(1, 2), i, use) for k in rng.sample(kinds, rng.randrange(3)))
        yield case([rng.randrange(3) for _ in labels], rows)


class JointDeductions(unittest.TestCase):
    def verify(self, args, expected=None):
        allowed = oracle(*args)
        if expected is not None:
            self.assertEqual(allowed, expected, args)
        for incremental in (False, True):
            self.assertEqual(actual(*args, incremental), allowed, (args, incremental))

    def test_restricted_histories(self):
        for name, expected, args in controls():
            with self.subTest(name=name):
                self.verify(args, expected)

    def test_two_stage_enumeration(self):
        for args in exhaustive():
            self.verify(args)

    def test_longer_histories(self):
        for args in generated():
            self.verify(args)

    def test_lot_contention_and_reassignment(self):
        # The early W unit covers A or B. Another W is only usable at C.
        # Spending two W at A and B would leave C for U, but reuse one lot.
        rows = [('W', LIMIT - 2, -1, 'P'), ('W', 1, -1, 'AB'),
                ('W', 1, -1, 'C'), ('U', LIMIT, -1, ''),
                ('W', 2, 2, ''), ('U', 1, 2, '')]
        self.verify(case((1, 1, 1), rows), True)
        rows[3] = ('U', LIMIT, -1, 'C')
        self.verify(case((1, 1, 1), rows), False)

    def test_shared_final_deadline(self):
        # Spending 30 W and 30 U per step exhausts every eligible lot.
        rows = [('W', 60, -1, 'DE'), ('W', 90, -1, 'ABC'),
                ('U', 60, -1, 'BD'), ('U', 90, -1, 'ACE')]
        for kind in 'WU':
            rows.extend([(kind, LIMIT - 150, -1, 'P'), (kind, 150, 4, '')])
        self.assertTrue(actual(*case([60] * 5, rows), True))
        self.assertFalse(actual(*case([60] * 4 + [59], rows), True))

    def test_partial_differential(self):
        for g, r, cost, a, b in product((LIMIT - 1, LIMIT), (LIMIT - 1, LIMIT),
                                         range(1, 4), range(4), range(4)):
            possible = any(g + a - i <= LIMIT and r + b - (cost - i) <= LIMIT
                           for i in range(cost + 1))
            for partial in ('spell', 'production'):
                with self.subTest(g=g, r=r, cost=cost, a=a, b=b, missing=partial):
                    q = base('{X}')
                    q['pool'] = [lot('green', 'G', g), lot('red', 'R', r)]
                    outputs = dict(G=a, R=b)
                    if partial == 'production':
                        q['variables'] = {'X': 0}
                        outputs['U'] = dict(op='variable', name='Y')
                    producer(q, 'tap', 'first', '{%d}, {T}' % cost, **outputs)
                    if possible:
                        row, = solve(q)['alternatives']
                        self.assertEqual(row['status'], 'UNRESOLVED')
                        self.assertIsNone(row['allocation'])
                        self.assertIsNone(row['conditional_consequence'])
                    else:
                        with self.assertRaisesRegex(Invalid, '^QUANTITY_LIMIT$'):
                            solve(q)

    def test_competing_prefixes(self):
        q = base('{X}')
        q['pool'] = [lot('white', 'W', LIMIT), lot('blue', 'U', LIMIT, 'one')]
        producer(q, 'one', 'first', '{1}, {T}', W=1)
        producer(q, 'two', 'second', '{1}, {T}', U=1)
        with self.assertRaisesRegex(Invalid, '^QUANTITY_LIMIT$'):
            solve(q)
        q['pool'][1]['uses'] = ['two']
        self.assertEqual(solve(q)['status'], 'UNRESOLVED')
        q['variables'] = {'X': 0}
        self.assertEqual(solve(q)['status'], 'FEASIBLE')

    def test_alternatives_and_lower_bounds(self):
        q = base('{X}')
        q['pool'] = [lot('white', 'W', LIMIT), lot('blue', 'U', LIMIT)]
        d = producer(q, 'one', 'first', '{1}, {T}', W=1)
        d['choices'] = {'shade': ['U', 'W']}
        d['outputs'][0]['kind'] = '$shade'
        rows = solve(q)['alternatives']
        self.assertEqual([r['status'] for r in rows], ['UNRESOLVED'] * 2)
        q['sources'][0]['bindings'] = {'shade': 'W'}
        d['outputs'].append(dict(id='more', kind='U', quantity=dict(
            op='sum', terms=[fixed(1), dict(op='variable', name='Y')])))
        with self.assertRaisesRegex(Invalid, '^QUANTITY_LIMIT$'):
            solve(q)
        d['outputs'][1]['quantity']['terms'][0] = fixed(0)
        self.assertEqual(solve(q)['status'], 'UNRESOLVED')
