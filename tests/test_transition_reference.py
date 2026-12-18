"""Exhaust prescribed schedules and unit assignments, independently of transition search."""
from collections import Counter
from copy import deepcopy
from itertools import combinations, permutations, product
import unittest


def request(kind, price, green, reserve, route, depth=5, passes='both'):
    objects = [dict(id=k, controller='A', zone='battlefield', tapped=False)
               for k in ('tile', 'relay', 'dial')]
    finish = ['{C}', '{G}'] if green else ['{C}']
    pool = [dict(id='ruby', amount=2, kind='R', uses=[]),
            dict(id='spare', amount=1, kind=kind, uses=route)]
    actions = [
        dict(id='charge', object='dial', kind='activate', cost=['{%d}' % price],
             extra=[dict(op='tap', objects=['tile', 'relay'])]),
        dict(id='pump', object='relay', kind='activate',
             extra=[dict(op='tap', objects=['relay'])],
             effects=[dict(op='mana', kind='G', amount=1)]),
        dict(id='finish', object='dial', kind='activate', cost=finish),
    ]
    listeners = [dict(id='award', on='spend', action='charge', kind='R',
                      effects=[dict(op='mana', kind='C', amount=1), dict(op='life', delta=1)])]
    objective = dict(required=['charge', 'finish'], settled=True, depth=depth, budget=1024,
                     rank=['actions', 'spent', 'max_remaining'],
                     reserve={'ruby': 1} if reserve else {})
    return dict(version='mechanical-transitions-v1', actor='A', state=dict(objects=objects),
                window=dict(priority='YES', main='YES', active='YES', empty_stack='YES'),
                actions=actions, listeners=listeners, pool=pool, passes=passes, life=10,
                objective=objective)


def schedules(q):
    # Every legal schedule has exactly two required actions, at most one pump,
    # and zero to two award resolutions. No optional extension after settlement.
    for pump, awards in product((False, True), range(3)):
        if awards and q['passes'] != 'both':
            continue
        entries = ['charge', 'finish'] + ['pump'] * pump + ['award'] * awards
        if len(entries) > q['objective']['depth']:
            continue
        for order in sorted(set(permutations(entries))):
            if order[-1] == 'pump' or (awards and order.index('award') < order.index('charge')):
                continue
            for tap in ('tile',) if pump else ('tile', 'relay'):
                yield order, tap


def assignments(q, order):
    # Place each individual mana unit in a fixed availability interval.
    # A valid whole assignment uses disjoint indices, each strictly after release.
    actions = {a['id']: a for a in q['actions']}
    price = {'{1}': 1, '{2}': 2}[actions['charge']['cost'][0]]
    need = sorted(token[1] for token in actions['finish']['cost'])
    units = []
    for lot in q['pool']:
        held = q['objective']['reserve'].get(lot['id'], 0)
        for index in range(lot['amount']):
            units.append((lot['id'], lot['kind'], 0, lot['uses'], index < held))
    for step, name in enumerate(order, 1):
        if name in ('pump', 'award'):
            units.append((f'{name}:{step}:0', 'G' if name == 'pump' else 'C', step, [], False))

    def available(action):
        step = order.index(action) + 1
        return [i for i, (_, _, release, uses, held) in enumerate(units)
                if release < step and not held and (not uses or action in uses)]

    for generic in combinations(available('charge'), price):
        # A two-unit spend from one red lot causes just one award.
        events = {units[i][0] for i in generic if units[i][1] == 'R'}
        if len(events) != order.count('award'):
            continue
        for exact in combinations(available('finish'), len(need)):
            if set(generic).isdisjoint(exact) and sorted(units[i][1] for i in exact) == need:
                yield units, dict(charge=generic, finish=exact)


def witness(q, order, tap, units, paid):
    consumed = {i: order.index(name) + 1 for name, indices in paid.items() for i in indices}
    steps, states = [], []
    for t, name in enumerate(order, 1):
        payment = tuple(sorted((units[i][0], units[i][1],
                                'generic' if name == 'charge' else units[i][1])
                               for i in paid.get(name, ())))
        choice = {'charge': (tap,), 'pump': ('relay',)}.get(name, ())
        deliveries = order.count('award') if name == 'charge' else 0
        steps.append((name, choice, payment, deliveries))
        prefix = order[:t]
        tapped = tuple(sorted(obj for _, choices, _, _ in steps for obj in choices))
        remaining = tuple(sorted((lot, color, tuple(uses))
                                 for i, (lot, color, release, uses, _) in enumerate(units)
                                 if release <= t < consumed.get(i, len(order) + 1)))
        pending = order[t:].count('award') if 'charge' in prefix else 0
        states.append((tapped, remaining, 10 + prefix.count('award'), pending))
    metrics = dict(actions=len(order) - order.count('award'), spent=len(consumed),
                   max_remaining=-len(states[-1][1]))
    score = tuple(metrics[field] for field in q['objective']['rank'])
    return tuple(steps), (tuple(states), score)


def enumerate_plans(q):
    # Collapse exchanges of identical units inside a lot, never across lots.
    return dict(witness(q, order, tap, units, paid)
                for order, tap in schedules(q)
                for units, paid in assignments(q, order))


def cases():
    for params in product('RGC', (1, 2), (False, True), (False, True),
                          ([], ['finish'])):
        yield request(*params)
    for depth, passes in product((2, 3, 4), ('none', 'both')):
        yield request('R', 2, True, False, [], depth, passes)
    yield request('C', 1, False, True, [], 3, 'none')


def state_key(state):
    taps = tuple(sorted(obj['id'] for obj in state['objects'] if obj['tapped']))
    remaining = tuple(sorted((lot['id'], lot['kind'], tuple(lot['uses']))
                             for lot in state['pool'] for _ in range(lot['amount'])))
    return taps, remaining, state['life'], len(state['stack'])


class TransitionReference(unittest.TestCase):
    def plan_key(self, plan):
        steps, queue, resolved = [], [], []
        for decision in plan['decisions']:
            if 'resolve' in decision:
                resolved.append(decision['resolve'])
                steps.append(('award', (), (), 0))
                continue
            name = decision['action']
            payment = []
            for row in decision['payment']:
                self.assertEqual(name, row['action'])
                self.assertGreater(row['amount'], 0)
                payment.extend([(row['lot'], row['kind'], row['requirement'])] * row['amount'])
            queue.extend(decision['listeners'])
            steps.append((name, tuple(decision['costs']), tuple(sorted(payment)),
                          len(decision['listeners'])))
        self.assertEqual(len(queue), len(set(queue)))
        self.assertEqual(resolved, queue)
        self.assertEqual(plan['order'], [s[0] for s in steps if s[0] != 'award'])
        return tuple(steps)

    def compare(self, report, expected):
        self.assertIs(report['complete'], True)
        self.assertEqual(report['status'], 'FEASIBLE' if expected else 'INFEASIBLE')
        self.assertEqual(len(report['plans']), len(expected))
        best = min((score for _, score in expected.values()), default=None)
        actual, winners = {}, []
        for plan in report['plans']:
            key = self.plan_key(plan)
            self.assertIn(key, expected)
            self.assertNotIn(key, actual)
            actual[key] = plan['id']
            states, score = expected[key]
            self.assertEqual(state_key(plan['final']), states[-1])
            self.assertEqual(tuple(plan['score']), score)
            if score == best:
                winners.append(plan['id'])
        self.assertEqual(len(set(actual.values())), len(expected))
        self.assertCountEqual(report['best'], winners)

    def test_exhaustive_schedules(self):
        from card_intelligence.transitions.search import compute

        counts = Counter()
        for i, q in enumerate(cases()):
            expected = enumerate_plans(q)
            counts[len(expected)] += 1
            before = deepcopy(q)
            for prune in (False, True):
                with self.subTest(case=i, prune=prune):
                    self.compare(compute(q, prune=prune), expected)
                    self.assertEqual(before, q)
        self.assertEqual((sum(counts.values()), counts[0], sum(counts.elements())), (55, 7, 458))

    def test_all_ties_and_changed_priorities(self):
        from card_intelligence.transitions import reports

        q = request('R', 2, False, False, [])
        for rank, ties in (([], 25), (['max_remaining', 'actions'], 12), (['actions'], 8)):
            q['objective']['rank'] = rank
            expected = enumerate_plans(q)
            reordered = deepcopy(q)
            reordered['pool'].reverse()
            reordered['actions'].reverse()
            reordered['state']['objects'].reverse()
            for candidate, prune in ((q, False), (q, True), (reordered, True)):
                with self.subTest(rank=rank, prune=prune, reordered=candidate is reordered):
                    report = reports.evaluate(candidate, prune=prune)
                    self.compare(report, expected)
                    self.assertEqual(len(report['best']), ties)

    def test_prefixes_and_event_counts(self):
        from card_intelligence.transitions import reports

        q = request('R', 2, True, False, [])
        expected = enumerate_plans(q)
        report = reports.evaluate(q)
        self.compare(report, expected)
        for plan in report['plans']:
            key = self.plan_key(plan)
            trace = reports.detail(q, plan)['trace']
            states, _ = expected[key]
            self.assertEqual(tuple(state_key(row['after']) for row in trace), states)
            event_ids = [e['id'] for row in trace for e in row['events']]
            self.assertEqual(len(event_ids), len(set(event_ids)))
            for t, (row, (name, taps, payment, _)) in enumerate(zip(trace, key), 1):
                events = row['events']
                self.assertCountEqual([e['object'] for e in events if e['type'] == 'tap'], taps)
                spend = Counter((lot, color) for lot, color, _ in payment)
                expected_spend = [(lot, color, n) for (lot, color), n in spend.items()]
                self.assertCountEqual([(e['lot'], e['kind'], e['amount']) for e in events
                                       if e['type'] == 'spend'], expected_spend)
                if name == 'charge':
                    causes = [e['id'] for e in events if e['type'] == 'spend' and e['kind'] == 'R']
                    stack = row['after']['stack']
                    self.assertCountEqual([entry['cause'] for entry in stack], causes)
                gains = [(e['player'], e['delta']) for e in events if e['type'] == 'life']
                self.assertEqual(gains, [('actor', 1)] if name == 'award' else [])
                color = {'award': 'C', 'pump': 'G'}.get(name)
                expected_mana = [(f'{name}:{t}:0', color, 1)] if color else []
                self.assertEqual([(e['lot'], e['kind'], e['amount']) for e in events
                                  if e['type'] == 'mana'], expected_mana)
