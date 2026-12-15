"""Independent finite oracles for synthetic state and gross-output arithmetic."""
from copy import deepcopy
from itertools import product
from random import Random
import unittest

from card_intelligence.state_mana.evaluation import compute


def definition(quantity, output='G', cost='{T}'):
    return dict(version='state-mana-v1', cost=cost, output=output, quantity=quantity,
                choices=list('WUBRG') if output == 'chosen' else [])


CONTROLLED = [{'field': 'zone', 'is': 'battlefield'}, {'field': 'controller', 'is': 'you'}]


class StateProperties(unittest.TestCase):
    def units(self, mechanic, objects, choice=None):
        result = compute(mechanic, {'objects': objects}, choice)
        self.assertEqual(result['status'], 'EVALUATED')
        alternative, = result['alternatives']
        self.assertEqual(alternative['output'], choice or mechanic['output'])
        self.assertIs(type(alternative['quantity']), int)
        return alternative['quantity']

    def test_filter_intersections(self):
        # Each of the 32 cells is represented exactly once. Build the expected
        # population from the generating bits, without evaluating a predicate tree.
        cells = list(product((False, True), repeat=5))
        rows = [dict(id=f'item-{i}', zone='battlefield' if here else 'exile',
                     owner='you' if owned else 'other', controller='you' if controlled else 'other',
                     types=['Artifact', 'Creature'] if creature else ['Artifact'], tapped=tapped)
                for i, (here, owned, controlled, creature, tapped) in enumerate(cells)]
        mechanic = definition(dict(op='objects', where=CONTROLLED + [
            {'field': 'owner', 'not': 'you'}, {'field': 'types', 'is': 'Artifact'},
            {'field': 'types', 'is': 'Creature'}, {'field': 'tapped', 'is': False}]))
        qualifying = cells.index((True, False, True, True, False))
        for length in range(len(rows) + 1):
            with self.subTest(length=length):
                self.assertEqual(self.units(mechanic, rows[:length]), int(length > qualifying))
        self.assertEqual(self.units(mechanic, list(reversed(rows))), 1)
        for row in rows:
            row['types'].reverse()
        self.assertEqual(self.units(mechanic, rows), 1)

    def test_symbol_histograms(self):
        for seed in (0, 11, 29):
            rng = Random(seed)
            expected = dict.fromkeys('WUBRGC', 0)
            rows = []
            for i in range(16):
                # Each multiplicity is known before encoding the cost tokens.
                repetitions = {k: rng.randrange(4) for k in expected}
                tokens = ['{12}'] + ['{' + k + '}' for k, n in repetitions.items() for _ in range(n)]
                rng.shuffle(tokens)
                if i % 2:
                    for k, n in repetitions.items():
                        expected[k] += n
                rows.append(dict(id=f'obj-{i}', controller='you' if i % 2 else 'other',
                                 zone='battlefield', mana_cost=tokens))
            selection = definition(dict(op='symbols', symbol='chosen', where=CONTROLLED), 'chosen')
            result = compute(selection, {'objects': rows})
            self.assertEqual(result['status'], 'CHOICE_REQUIRED')
            self.assertCountEqual([(a['choice'], a['output'], a['quantity'])
                                   for a in result['alternatives']],
                                  [(k, k, expected[k]) for k in 'WUBRG'])
            for color in 'WUBRG':
                with self.subTest(seed=seed, color=color):
                    self.assertEqual(self.units(selection, rows, color), expected[color])
            colorless = definition(dict(op='symbols', symbol='C', where=CONTROLLED), 'C')
            self.assertEqual(self.units(colorless, rows), expected['C'])

    def test_gross_quantity_polynomial(self):
        count = dict(op='objects', where=CONTROLLED)
        scaled = dict(op='product', terms=[dict(op='constant', value=3), count])
        expression = dict(op='sum', terms=[scaled, dict(op='constant', value=2)])
        for n in (0, 1, 2, 7, 23):
            rows = [dict(id=f'x-{i}', zone='battlefield', controller='you') for i in range(n)]
            for cost in ('{T}', '{2}, {T}', '{99}, {T}'):
                with self.subTest(n=n, cost=cost):
                    self.assertEqual(self.units(definition(expression, cost=cost), rows), 3*n + 2)

    def test_state_deltas_and_replay(self):
        mechanic = definition(dict(op='objects', where=CONTROLLED + [
            {'field': 'subtypes', 'is': 'Swamp'}]), 'B', '{2}, {T}')
        original = dict(id='x', owner='other', controller='you', zone='battlefield',
                        types=['Land'], subtypes=['Swamp'])
        state = {'objects': [original]}
        initial = deepcopy((mechanic, state))
        first = compute(mechanic, state)
        snapshot = deepcopy(first)
        self.assertEqual(self.units(mechanic, []), 0)
        self.assertEqual(self.units(mechanic, [original, dict(original, id='y')]), 2)
        self.assertEqual(self.units(mechanic, [original, dict(id='z', zone='hand')]), 1)
        for change, expected in (({'owner': 'you'}, 1), ({'controller': 'other'}, 0),
                                 ({'zone': 'graveyard'}, 0), ({'subtypes': ['Island']}, 0)):
            with self.subTest(change=change):
                self.assertEqual(self.units(mechanic, [dict(original, **change)]), expected)
        self.assertEqual((mechanic, state), initial)
        self.assertEqual(first, snapshot)
        self.assertEqual(compute(mechanic, state), snapshot)

    def test_missing_and_empty_cost(self):
        mechanic = definition(dict(op='symbols', symbol='U', where=CONTROLLED), 'U')
        row = dict(id='a', controller='you', zone='battlefield', mana_value=2,
                   colors=['U'], color_identity=['U'])
        for excluded in (dict(row, zone='hand'), dict(row, controller='other')):
            self.assertEqual(self.units(mechanic, [excluded]), 0)
        for tokens, expected in (([], 0), (['{2}'], 0), (['{U}', '{C}'], 1), (['{U}', '{U}'], 2)):
            self.assertEqual(self.units(mechanic, [dict(row, mana_cost=tokens)]), expected)
        for rows in ([row], [dict(row, id='b', mana_cost=['{U}']), row]):
            result = compute(mechanic, {'objects': rows})
            self.assertEqual(result['status'], 'UNRESOLVED')
            self.assertIsNone(result['alternatives'][0]['quantity'])

    def test_identity_collisions(self):
        mechanic = definition(dict(op='objects', where=CONTROLLED))
        one = dict(id='piece', controller='you', zone='battlefield')
        for duplicate in (one, deepcopy(one), dict(one, controller='other'), dict(one, zone='exile')):
            for rows in ([one, duplicate], [duplicate, one]):
                with self.assertRaises(ValueError):
                    compute(mechanic, {'objects': rows})
