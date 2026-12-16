"""Fixed-order funding, minimum balances and independent witness checks."""
from copy import deepcopy
from random import Random
import unittest
from unittest.mock import patch

from card_intelligence.planning import funding
from card_intelligence.procedures import allocation, costs
from card_intelligence.state_mana import model as m
from test_mechanical_allocation import demands, lot, minimum_missing


class Funding(unittest.TestCase):
    def test_small_differential(self):
        # Enumerate individual units independently of the capacitated matcher.
        rng = Random(277)
        for _ in range(350):
            sources = rng.randrange(3)
            actions = demands(*(dict(generic=rng.randrange(2)) for _ in range(sources)),
                              *({rng.choice(('generic', 'C', 'G')): rng.randrange(3)}
                                for _ in range(rng.randint(1, 3))))
            lots = [lot('a', 'G', 2), lot('b', 'C', 2)]
            for label in ('c', 'd'):
                lots.append(lot(label, rng.choice('CG'), rng.randrange(3), rng.randrange(-1, sources),
                                rng.choice(((), ('0',), ('1', 'unused'), ('unused',)))))
            reserve = {'a': rng.randint(1, 2)}
            if rng.randrange(2):
                reserve['b'] = 1
            expected = minimum_missing([dict(item, amount=item['amount'] - reserve.get(item['id'], 0))
                                        for item in lots], actions)
            before = deepcopy((lots, actions, reserve))
            self.assertEqual(funding.solve(lots, actions, {}), allocation.allocate(lots, actions))
            plan = funding.solve(lots, actions, reserve)
            self.assertEqual(plan, funding.solve(lots[::-1], actions, reserve))
            self.assertEqual(plan['feasible'], expected == 0)
            self.assertEqual(sum(row['missing'] for row in plan['failed']), expected)
            if expected:
                self.assertEqual((plan['remaining'], plan['assignments']), ({}, []))
            else:
                steps = funding.check(lots, actions, reserve, plan)
                self.assertEqual(steps, costs.witness(lots, actions, plan))
                for key, minimum in reserve.items():
                    self.assertGreaterEqual(plan['remaining'][key], minimum)
            self.assertEqual((lots, actions, reserve), before)

    def test_competition_and_unselected_routes(self):
        lots = [lot('a', 'C', 2), lot('b', 'G', uses=['0', 'unused']),
                lot('c', 'G', after=0, uses=['2']), lot('d', 'C', 7, uses=['unused'])]
        actions = demands({'generic': 1}, {'C': 1}, {'G': 1}, {})
        plan = funding.solve(lots, actions, {'a': 1})
        self.assertEqual([r['lot'] for r in plan['assignments']], ['b', 'a', 'c'])
        self.assertEqual(plan['remaining'], dict(a=1, b=0, c=0, d=7))
        steps = funding.check(lots, actions, {'a': 1}, plan)
        self.assertEqual([s['paid'] for s in steps], [{'G': 1}, {'C': 1}, {'G': 1}, {}])
        self.assertFalse(funding.solve(lots, actions, {'a': 2})['feasible'])
        # Own output is unavailable even when its use list is universal.
        self.assertFalse(funding.solve([lot('a'), lot('b', after=0)], demands({'generic': 1}, {}),
                                       {'a': 1})['feasible'])

    def test_reserve_counts_at_each_prefix(self):
        n = m.MAX_QUANTITY
        actions = demands({'generic': 1}, {'G': 1})
        lots = [lot('a', 'U'), lot('b', 'G', n), lot('c', 'G', after=0, uses=['unused'])]
        # The first payment uses U. The final payment hides an intermediate G overflow.
        for preserve in ({}, {'b': 1}):
            with self.assertRaisesRegex(m.Invalid, 'QUANTITY_LIMIT'):
                funding.solve(lots, actions, preserve)
        reduced = [lots[0], dict(lots[1], amount=n - 1), lots[2]]
        plan = allocation.allocate(reduced, actions)
        plan['remaining']['b'] += 1
        with self.assertRaisesRegex(m.Invalid, 'QUANTITY_LIMIT'):
            funding.check(lots, actions, {'b': 1}, plan)
        # Spending G at the first action makes room for the new G.
        safe = funding.solve(lots, actions, {'a': 1, 'b': n - 2})
        self.assertEqual(safe['remaining'], dict(a=1, b=n - 2, c=1))
        funding.check(lots, actions, {'a': 1, 'b': n - 2}, safe)
        with self.assertRaisesRegex(m.Invalid, 'QUANTITY_LIMIT'):
            funding.solve([lot('a'), lot('b', amount=n)], demands({}), {'b': n})

    def test_six_sources_and_three_terminal_costs(self):
        n = m.MAX_QUANTITY
        actions = demands(*([dict(generic=n)] * 6), {'W': n}, {'C': n}, {'G': n - 1})
        lots = [lot('seed', 'W', n), lot('saved', 'G', n, uses=['8']),
                lot('colorless', 'C', n, uses=['7'])]
        lots.extend(lot(str(i), 'W', n, after=i) for i in range(6))
        plan = funding.solve(lots, actions, {'saved': 1})
        self.assertTrue(plan['feasible'])
        self.assertEqual(len(funding.check(lots, actions, {'saved': 1}, plan)), 9)
        self.assertEqual(sum(plan['remaining'].values()), 1)

    def test_reserve_must_belong_to_initial_lot(self):
        lots = [lot('a'), lot('b', after=0)]
        actions = demands({}, {})
        plan = funding.solve(lots, actions, {})
        for reserve in (None, [], {'a': 0}, {'a': 2}, {'a': True}, {'a': 1.0},
                        {'a': -1}, {'b': 1}, {'absent': 1}):
            with self.assertRaises(m.Invalid):
                funding.solve(lots, actions, reserve)
            with self.assertRaises(m.Invalid):
                funding.check(lots, actions, reserve, plan)

    def test_independent_replay(self):
        lots = [lot('a'), lot('b')]
        actions = demands({'G': 1})
        plan = funding.solve(lots, actions, {'a': 1})
        with patch.object(allocation, 'allocate', side_effect=AssertionError):
            # A different valid witness than the unreserved solver would choose.
            funding.check(lots, actions, {}, plan)
            for changed, reserve in ((lots, {'b': 1}),
                                     ([lots[0], dict(lots[1], after=0)], {}),
                                     ([lots[0], dict(lots[1], uses=['unused'])], {}),
                                     ([lots[0], dict(lots[1], kind='C')], {})):
                with self.assertRaises(m.Invalid):
                    funding.check(changed, actions, reserve, plan)

    def test_incompatible_edges_with_exact_totals(self):
        lots = [lot('a', 'G'), lot('b', 'C')]
        actions = demands({'G': 1, 'generic': 1})
        plan = funding.solve(lots, actions, {})
        first, second = plan['assignments']
        first['requirement'], second['requirement'] = second['requirement'], first['requirement']
        # Aggregate payment still passes the existing payment checker.
        costs.witness(lots, actions, plan)
        with self.assertRaises(m.Invalid):
            funding.check(lots, actions, {}, plan)

    def test_tampered_claims(self):
        lots = [lot('a', 'G', 3), lot('b', 'C')]
        actions = demands({'G': 2, 'generic': 1})
        plan = funding.solve(lots, actions, {'a': 1})
        first, second = plan['assignments']
        bad = [None, {}, dict(plan, feasible=1), dict(plan, failed=[{}]), dict(plan, remaining={}),
               dict(plan, remaining=dict(a=True, b=0)), dict(plan, remaining=dict(a=1, b=1)),
               dict(plan, assignments=[first]), dict(plan, assignments=[first, first, second])]
        for change in (dict(action='other'), dict(lot='other'), dict(kind='R'), dict(amount=True),
                       dict(amount=0), dict(amount=-1), dict(amount=2.0), dict(amount=3),
                       dict(requirement='generic'), dict(requirement=[]), dict(extra=1)):
            bad.append(dict(plan, assignments=[dict(first, **change), second]))
        for claim in bad:
            with self.assertRaises(m.Invalid):
                funding.check(lots, actions, {'a': 1}, claim)
        # Even exact requirements with a matching negative balance cannot overspend.
        short = [dict(lots[0], amount=1), lots[1]]
        with self.assertRaises(m.Invalid):
            funding.check(short, actions, {}, dict(plan, remaining=dict(a=-1, b=0)))
