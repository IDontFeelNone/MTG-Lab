"""Exhaust tiny, fully known plans by spending one mana unit at a time."""
from copy import deepcopy
from itertools import permutations, product
import unittest

from card_intelligence.planning.search import compute


def source(name, obj, cost, kind, amount, uses):
    output = dict(id='batch', kind=kind, quantity=dict(op='constant', value=amount))
    definition = dict(version='mechanical-output-v1', cost=cost, outputs=[output],
                      choices={'dye': ['U', 'W']} if kind == '$dye' else {}, policies={})
    return dict(id=name, object=obj, definition=definition, timing=None,
                bindings={}, uses=list(uses))


def request(tokens, pool, sources, mandatory, preserve):
    objects = [dict(id=k, controller='A', zone='battlefield', tapped=False) for k in 'abcd']
    objects.append(dict(id='spell', owner='A', zone='hand', mana_cost=tokens))
    return dict(version='mechanical-planning-v1', actor='A', state=dict(objects=objects),
                variables={}, window=dict(priority='YES', main='YES', active='YES', empty_stack='YES'),
                pool=pool, sources=sources,
                goals=[dict(id='cast', kind='cast', object='spell', speed='main')],
                objective=dict(mandatory=mandatory, preserve=preserve,
                               budget=256, rank=['activations', 'spent']))


def cases():
    # Restrict outputs to an optional consumer, the cast, or each other.
    routes = [((), (), ()), (('mix',), ('cast',), ('cast',)),
              (('cast',), ('charge',), ('mix',)), (('mix',), ('charge',), ('cast',))]
    for (charge, mix, seed), cost, mandatory, reserve, tokens in product(
            routes, ('{T}', '{1}, {T}'), ([], ['mix'], ['mix', 'charge']), (0, 1),
            (['{C}', '{W/U}'], ['{2/W}'], ['{1}', '{W}'])):
        sources = [source('mix', 'b', '{1}, {T}', '$dye', 2, mix),
                   source('charge', 'a', cost, 'C', 1, charge)]
        pool = [dict(id='seed', kind='W', amount=1, uses=list(seed)),
                dict(id='other', kind='C', amount=1, uses=['charge', 'cast'])]
        yield request(tokens, pool, sources, mandatory, {'seed': 1} if reserve else {})


def joint_cases():
    # Identically colored lots are distinguishable. Only one must retain a unit.
    for location, tapped, binding, mode in product('abcd', (False, True), ({}, {'dye': 'U'}),
                                                   ({}, {'0': 'generic'})):
        pool = [dict(id='held', kind='U', amount=2, uses=[]),
                dict(id='loose', kind='U', amount=1, uses=['finish', 'mix'])]
        sources = [source('mix', 'b', '{1}, {T}', '$dye', 2, []),
                   source('charge', 'a', '{T}', 'C', 1, ['mix', 'paint']),
                   source('paint', location, '{2}, {T}', '$dye', 2, ['cast', 'finish'])]
        q = request(['{2/W}'], pool, sources, [], {'held': 1})
        q['state']['objects'][0]['tapped'] = tapped
        q['sources'][0]['bindings'] = binding
        q['goals'][0]['modes'] = mode
        q['goals'].append(dict(id='finish', kind='activate', object='c',
                               speed='priority', cost=['{W/U}', '{1}']))
        yield q


def payments(action, units, inventory, spent):
    """Branch for each physically available lot, including all generic splits."""
    if not units:
        yield inventory, spent
        return
    need = units[0]
    for name, (kind, amount, uses) in inventory.items():
        if amount and need in (kind, 'generic') and (not uses or action in uses):
            left = inventory.copy()
            left[name] = kind, amount - 1, uses
            unit = (action, name, kind, need)
            yield from payments(action, units[1:], left, spent + (unit,))


def options(action, objects):
    # Explicit finite cost table for these cases only.
    if 'definition' in action:
        d = action['definition']
        n = {'{T}': 0, '{1}, {T}': 1, '{2}, {T}': 2}[d['cost']]
        for choice in d['choices'].get('dye', [None]):
            if not action['bindings'] or action['bindings']['dye'] == choice:
                yield {'dye': choice} if choice else {}, ('generic',) * n
        return
    costs = {'{C}': [('C',)], '{W}': [('W',)], '{1}': [('generic',)],
             '{W/U}': [('W',), ('U',)], '{2/W}': [('W',), ('generic', 'generic')]}
    tokens = action.get('cost', objects[action['object']].get('mana_cost'))
    for parts in product(*(costs[t] for t in tokens)):
        modes = {str(i): part[0] for i, part in enumerate(parts) if '/' in tokens[i]}
        if action.get('modes', {}).items() <= modes.items():
            yield modes, sum(parts, ())


def skeleton(order, bindings, modes):
    def freeze(d):
        return tuple(sorted((k, tuple(sorted(v.items()))) for k, v in d.items()))
    return tuple(order), freeze(bindings), freeze(modes)


def enumerate_plans(q):
    objects = {obj['id']: obj for obj in q['state']['objects']}
    initial = {lot['id']: (lot['kind'], lot['amount'], lot['uses']) for lot in q['pool']}
    preserve = q['objective']['preserve']
    expected = {}

    def walk(actions, inventory, spent, bindings, modes):
        if not actions:
            remaining = {k: v[1] for k, v in inventory.items()}
            if all(remaining[k] >= n for k, n in preserve.items()):
                key = skeleton(order, bindings, modes)
                witness = tuple(sorted(spent)), tuple(sorted(remaining.items()))
                expected.setdefault(key, set()).add(witness)
            return
        action = actions[0]
        name = action['id']
        for selection, units in options(action, objects):
            for left, paid in payments(name, units, inventory, spent):
                if 'definition' in action:
                    output, = action['definition']['outputs']
                    kind = selection.get('dye', output['kind'])
                    # The output exists only after this source's entire cost was paid.
                    after = left.copy()
                    after[name + ':batch'] = kind, output['quantity']['value'], action['uses']
                    walk(actions[1:], after, paid, {**bindings, name: selection}, modes)
                else:
                    walk(actions[1:], left, paid, bindings, {**modes, name: selection})

    for size in range(len(q['sources']) + 1):
        for selected in permutations(q['sources'], size):
            order = tuple(s['id'] for s in selected)
            if not set(q['objective']['mandatory']).issubset(order):
                continue
            actions = list(selected) + q['goals']
            taps = [a['object'] for a in actions if a.get('kind') != 'cast']
            if len(taps) == len(set(taps)) and not any(objects[t]['tapped'] for t in taps):
                walk(actions, initial, (), {}, {})
    return expected


class PlanningReference(unittest.TestCase):
    def compare(self, q):
        expected = enumerate_plans(q)
        result = compute(deepcopy(q))
        self.assertIs(result['complete'], True)
        self.assertEqual(result['status'], 'FEASIBLE' if expected else 'INFEASIBLE')
        scores = {}
        for plan in result['plans']:
            key = skeleton(plan['order'], plan['bindings'], plan['modes'])
            self.assertIn(key, expected)
            witnesses = expected.pop(key)  # exactly one representative per skeleton
            score = [len(key[0]), len(next(iter(witnesses))[0])]
            self.assertEqual(plan['score'], score)
            self.assertNotIn(plan['id'], scores)
            scores[plan['id']] = score
            allocation = plan['allocation']
            self.assertIs(allocation['feasible'], True)
            self.assertEqual(allocation['failed'], [])
            units = []
            for row in allocation['assignments']:
                self.assertIs(type(row['amount']), int)
                self.assertTrue(0 < row['amount'] <= score[1])
                unit = row['action'], row['lot'], row['kind'], row['requirement']
                units.extend([unit] * row['amount'])
            remaining = allocation['remaining']
            self.assertTrue(all(type(n) is int for n in remaining.values()))
            self.assertIn((tuple(sorted(units)), tuple(sorted(remaining.items()))), witnesses)
        self.assertFalse(expected, list(expected))
        optimum = min(scores.values(), default=None)
        self.assertCountEqual(result['best'], [k for k, score in scores.items() if score == optimum])

    def test_two_sources(self):
        for i, q in enumerate(cases()):
            with self.subTest(case=i):
                self.compare(q)

    def test_joint_funding_and_taps(self):
        for i, q in enumerate(joint_cases()):
            with self.subTest(case=i):
                self.compare(q)
