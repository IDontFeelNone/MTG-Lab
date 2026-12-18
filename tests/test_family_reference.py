"""Independent permutation and whole-payment oracles for continuation families."""
from collections import Counter
from itertools import combinations, permutations, product
from math import comb, factorial
import unittest

from card_rules_pilot.contract import canonical
from test_transitions import case


def request(root):
    return dict(version='mechanical-families-v1', root=root)


def pin(n, rank=()):
    root = case('8C1')
    root['actions'] = root['actions'][:n] + root['actions'][-1:]
    if rank:
        root['objective']['rank'] = list(rank)
    return request(root)


def spend(action, lot, kind, symbol, n=1):
    return dict(action=action, lot=lot, amount=n, kind=kind, requirement=symbol)


def pin_orders(n):
    # Insert the award resolution anywhere strictly after a. All other
    # producers are optional. Pin requires the one C and an empty stack.
    for k in range(1, n + 1):
        for others in permutations('bcdef'[:n - 1], k - 1):
            for a, resolution in combinations(range(1, k + 2), 2):
                cause = f'e{a}:0:award'
                steps = [dict(action=x, payment=[], costs=[x], listeners=[], bindings={})
                         for x in others]
                steps.insert(a - 1, dict(action='a', payment=[], costs=['a'],
                                         listeners=[cause], bindings={}))
                steps.insert(resolution - 1, dict(resolve=cause, listeners=[]))
                payment = spend('pin', f'award:{resolution}:0', 'C', 'C')
                steps.append(dict(action='pin', costs=[], modes={}, listeners=[], payment=[payment]))
                yield steps


def hourglass(price, reserve, policy, rank, unrestricted='hour'):
    # Two red lots, one restricted to the gate. Each lot spent on the gate
    # emits one tick. The exit needs one tick's C and one other unit.
    gate = dict(id='gate', kind='activate', object='dial', cost=['{%d}' % price])
    spark = dict(id='spark', kind='activate', object='dial',
                 effects=[dict(op='mana', kind='G', amount=1, uses=['exit'])])
    leave = dict(id='exit', kind='activate', object='dial', speed='main',
                 requires=['gate'], cost=['{C}', '{1}'])
    tick = dict(id='tick', on='spend', action='gate',
                effects=[dict(op='mana', kind='C', amount=1)])
    obj = dict(id='dial', controller='A', zone='battlefield', tapped=False)
    pool = [dict(id=unrestricted, amount=2, kind='R', uses=[]),
            dict(id='glass', amount=2, kind='R', uses=['gate'])]
    return request(dict(version='mechanical-transitions-v1', actor='A', passes='both',
                        state=dict(objects=[obj]), pool=pool, order=policy,
                        actions=[gate, spark, leave], listeners=[tick],
                        objective=dict(required=['exit'], budget=1024, depth=5, rank=rank,
                                       reserve={unrestricted: 1} if reserve else {})))


def routes(q):
    """Enumerate integer deductions and event placements, without a state search."""
    root = q['root']
    free, = [lot['id'] for lot in root['pool'] if not lot['uses']]
    reserve = root['objective']['reserve'].get(free, 0)
    gate = next(a for a in root['actions'] if a['id'] == 'gate')
    price = int(gate['cost'][0][1:-1])
    for fixed in range(3):
        unbound = price - fixed
        if not 0 <= unbound <= 2 - reserve:
            continue
        deductions = {'glass': fixed, free: unbound}
        payment = [spend('gate', k, 'R', 'generic', n)
                   for k, n in sorted(deductions.items()) if n]
        ticks = len(payment)
        for spark_at in range(ticks + 3):  # 0 omits spark, otherwise one-based
            causes = [f'e{1 + (spark_at == 1)}:{i}:tick' for i in range(ticks)]
            variants = permutations(causes) if root['order'] == 'choice' else (causes,)
            for order in variants:
                steps = [dict(action='gate', payment=payment, listeners=list(order),
                              costs=[], modes={})]
                steps.extend(dict(resolve=c, listeners=[]) for c in order)
                if spark_at:
                    steps.insert(spark_at - 1, dict(action='spark', payment=[], listeners=[],
                                                    costs=[], modes={}))
                colors = [f'tick:{i}:0' for i, row in enumerate(steps, 1) if 'resolve' in row]
                for exact in colors:
                    generic = [(k, 'C') for k in colors if k != exact]
                    if unbound + reserve < 2:
                        generic.append((free, 'R'))
                    if spark_at:
                        generic.append((f'spark:{spark_at}:0', 'G'))
                    for lot, kind in generic:
                        paid = [spend('exit', exact, 'C', 'C'),
                                spend('exit', lot, kind, 'generic')]
                        end = dict(action='exit', costs=[], modes={}, payment=paid, listeners=[])
                        left = 4 - price + ticks + bool(spark_at) - 2
                        scores = dict(steps=len(steps) + 1, max_remaining=-left,
                                      actions=2 + bool(spark_at), spent=price + 2)
                        yield steps + [end], tuple(scores[k] for k in root['objective']['rank'])


class FamilyReference(unittest.TestCase):
    def compare(self, result, expected):
        """Read every arc; no use of the solver's counts to recover the paths."""
        from card_intelligence.families import graph

        self.assertTrue(result['complete'])
        self.assertEqual(result['status'], 'FEASIBLE' if expected else 'INFEASIBLE')
        self.assertEqual(result['count'], len(expected))
        optimum = min(expected.values(), default=None)
        ties = [key for key in expected if expected[key] == optimum]
        self.assertEqual(result['best_count'], len(ties))
        if expected:
            self.assertEqual(result['best_score'], list(optimum))

        nodes = result['nodes']
        found, depths, winners = set(), Counter(), []

        def expand(index, path):
            self.assertLessEqual(len(path), 8)
            row = nodes[index]
            if row['hit']:
                self.assertFalse(row['edges'])
                self.assertEqual(row['count'], 1)
                key = canonical(path)
                self.assertFalse(key in found, path)
                self.assertTrue(key in expected, path)
                self.assertEqual(row['best_score'], list(expected[key]))
                self.assertEqual(graph.select(result, len(found)), path)
                found.add(key)
                depths[str(len(path))] += 1
                if expected[key] == optimum:
                    winners.append(key)
                return
            seen = len(found)
            for choice, child in row['edges']:
                expand(child, path + [choice])
            self.assertEqual(len(found) - seen, row['count'])

        expand(0, [])
        self.assertEqual(len(found), len(expected))
        self.assertEqual(result['depths'], dict(depths))
        self.assertEqual(len(winners), len(ties))
        for index, key in enumerate(winners):
            self.assertEqual(canonical(graph.select(result, index, best=True)), key)

    def test_all_delayed_orders(self):
        from card_intelligence.families import graph

        for n, expected_total in enumerate([1, 4, 19, 106, 685, 5056], 1):
            with self.subTest(producers=n):
                expected = {canonical(path): () for path in pin_orders(n)}
                self.assertEqual(len(expected), expected_total)
                r = graph.compute(pin(n))
                self.compare(r, expected)
                by_depth = {str(k + 2): comb(n - 1, k - 1) * factorial(k + 1) // 2
                            for k in range(1, n + 1)}
                self.assertEqual(r['depths'], by_depth)
                self.assertEqual(set(r['mandatory']), {'a', 'pin'})
                if n >= 5:
                    # Even ignoring rejected edges, flat enumeration needs at
                    # least one distinct final transition for each success.
                    self.assertLess(r['evaluated'], expected_total)
                else:
                    flat = graph.compute(pin(n), optimize=False)
                    self.compare(flat, expected)
                    if n >= 3:
                        self.assertLess(r['evaluated'], flat['evaluated'])
                        self.assertLess(r['work'], flat['work'])

    def test_bounded_and_static_controls(self):
        from card_intelligence.families import graph
        from card_intelligence.transitions import search, state

        root = case('8C0')
        static, = search.compute(root)['cuts']
        self.assertTrue(search.verify_cut(root, static))
        r = graph.compute(request(root))
        self.assertEqual((r['complete'], r['status'], r['count'], r['mandatory']),
                         (True, 'INFEASIBLE', 0, None))
        self.assertEqual(r['evaluated'], 0)
        self.assertEqual(r['cuts'], [dict(static, node=0)])
        # A replacement checkpoint no longer needs C, so applying the
        # original request's proof to it would discard a valid history.
        staged = dict(request(root), stages=[dict(fresh_action='a')], horizon=1)
        replacement = graph.compute(staged)
        self.assertEqual((replacement['count'], replacement['mandatory']), (1, ['a']))
        # The delayed listener invalidates the deficit proof. Without
        # sharing, known positives survive but exact claims must disappear.
        q = pin(5, ['steps'])
        d = search.domain(q['root'])
        self.assertIsNone(search.exclusion(d, state.initial(d)))
        flat = graph.compute(q, optimize=False)
        self.assertFalse(flat['complete'])
        self.assertEqual(flat['status'], 'FEASIBLE')
        self.assertLess(flat['found'], 685)
        self.assertTrue(flat['stop'])
        for key in ('count', 'depths', 'mandatory', 'best_count', 'best_score'):
            self.assertIsNone(flat[key])

    def test_ranked_delayed_indices(self):
        from card_intelligence.families import graph, reports

        q = pin(6, ['steps'])
        result = reports.evaluate(q)
        self.assertLessEqual(len(canonical(result)), 512 * 1024)
        self.assertEqual((result['best_score'], result['best_count']), ([3], 1))
        self.compare(result, {canonical(path): (len(path),) for path in pin_orders(6)})
        for index in (0, 2491, 5055):
            with self.subTest(index=index):
                item, = reports.page(q, start=index, limit=1)['witnesses']
                self.assertEqual(graph.select(result, index), item['decisions'])
                self.assertEqual(item['score'], [len(item['decisions'])])
                self.assertTrue(reports.verify(q, item)['verified'])
                balances = {r['id']: r['amount'] for r in item['final']['pool']}
                award = next(i for i, d in enumerate(item['decisions'], 1) if 'resolve' in d)
                self.assertEqual(balances, {f'award:{award}:0': 0} |
                                 {f'{k}:1:batch': 1 for k in item['order'] if k != 'pin'})

    def test_route_and_obligation_oracle(self):
        from card_intelligence.families import graph

        totals = Counter()
        for price, reserve, policy in product(range(1, 5), (False, True), ('fixed', 'choice')):
            q = hourglass(price, reserve, policy, ['steps', 'max_remaining', 'spent'])
            expected = {canonical(path): score for path, score in routes(q)}
            totals[len(expected)] += 1
            for optimize in (False, True):
                with self.subTest(price=price, reserve=reserve, policy=policy, optimize=optimize):
                    self.compare(graph.compute(q, optimize=optimize), expected)
        self.assertEqual((sum(totals.values()), totals[0], sum(totals.elements())), (16, 2, 466))

    def test_permuted_routes(self):
        from card_intelligence.families import graph

        previous = None
        for name in ('hour', 'early'):
            q = hourglass(2, False, 'choice', ['max_remaining', 'steps'], name)
            if previous:
                for key in ('pool', 'actions'):
                    q['root'][key].reverse()
            r = graph.compute(q)
            self.compare(r, {canonical(path): score for path, score in routes(q)})
            answer = r['depths'], r['best_score'], r['best_count']
            if previous:
                self.assertEqual(previous, answer)
            previous = answer

    def test_intermediate_payments(self):
        from card_intelligence.families import reports
        from card_intelligence.transitions import search

        q = hourglass(2, False, 'choice', ['steps'])
        expected = {canonical(path): score for path, score in routes(q)}
        page = reports.page(q, start=1, limit=3)
        self.assertEqual(len(page['witnesses']), 3)
        d = search.domain(q['root'])
        for p in page['witnesses']:
            path = p['decisions']
            self.assertTrue(reports.verify(q, p)['verified'])
            self.assertEqual(tuple(p['score']), expected[canonical(path)])
            # The historical path checker consumes decisions directly, with
            # no knowledge of the graph or its memoization.
            old = search.winner(d, path, p['final'])
            trace = search.verify(q['root'], old)['trace']
            balances = {'hour': 2, 'glass': 2}
            pending = []
            for i, (step, row) in enumerate(zip(path, trace), 1):
                if 'resolve' in step:
                    self.assertEqual(pending.pop(), step['resolve'])
                    balances[f'tick:{i}:0'] = 1
                elif step['action'] == 'spark':
                    balances[f'spark:{i}:0'] = 1
                else:
                    for spend_row in step['payment']:
                        balances[spend_row['lot']] -= spend_row['amount']
                    pending.extend(reversed(step['listeners']))
                state = row['after']
                self.assertEqual(balances, {r['id']: r['amount'] for r in state['pool']})
                self.assertEqual(pending, [x['id'] for x in state['stack']])
