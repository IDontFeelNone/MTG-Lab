"""Regrouping nonnegative contributions preserves the known subtotal."""
from itertools import product
import unittest

from card_intelligence.mana_qualification import evaluation, model, symbols
from card_intelligence.state_mana.model import Invalid


LIMIT = 1_000_000
VALUES = (0, 1, LIMIT - 1, LIMIT, None)


def term(value):
    if value is None:
        return dict(op='variable', name='Z')
    return dict(op='constant', value=value)


def add(*terms):
    return dict(op='sum', terms=list(terms))


class SubtotalProperties(unittest.TestCase):
    def check_total(self, values, quantities, *, objects=None, policies=None, variables=None):
        outputs = [dict(id=f'unit{i}', kind='G', quantity=q) for i, q in enumerate(quantities)]
        definition = dict(version='mana-qualification-v1', cost='{T}', choices={},
                          policies=policies or {}, outputs=outputs)
        state = dict(objects=objects or [])
        variables = variables or {}
        model.context(state, {}, variables)
        inventory = symbols.inventory(state)
        model.normalize(definition, {})

        known = sum(value for value in values if value is not None)
        if known > LIMIT:
            with self.assertRaises(Invalid) as caught:
                evaluation.compute(definition, state, inventory, {}, variables)
            self.assertEqual(caught.exception.code, 'QUANTITY_LIMIT')
            return

        result = evaluation.compute(definition, state, inventory, {}, variables)
        self.assertEqual(result['status'], 'UNRESOLVED' if None in values else 'EVALUATED')
        alternative, = result['alternatives']
        self.assertEqual(alternative['totals'], {'G': None if None in values else known})

    def test_association_and_same_kind_components(self):
        for values in product(VALUES, repeat=3):
            a, b, c = map(term, values)
            groups = dict(flat=[add(a, b, c)], left=[add(add(a, b), c)],
                          right=[add(a, add(b, c))], separate=[a, b, c],
                          first_pair=[add(a, b), c], last_pair=[a, add(b, c)])
            for shape, quantities in groups.items():
                with self.subTest(values=values, shape=shape):
                    self.check_total(values, quantities)

    def test_redistribute_occurrences_across_qualified_objects(self):
        policy = dict(version='contribution-v1', families=['variable'], colors=[],
                      match='any', exclude=[], measure='variable')
        quantity = dict(op='symbols', where=[{'field': 'controller', 'is': 'p'}], policy='cost')
        tokens = ['{X}', '{Y}', '{X}', '{Z}']
        for x, y, z in product(VALUES, repeat=3):
            variables = {k: v for k, v in zip('XYZ', (x, y, z)) if v is not None}
            for split in range(len(tokens) + 1):
                objects = [dict(id='a', controller='p', mana_cost=tokens[:split]),
                           dict(id='b', controller='p', mana_cost=tokens[split:])]
                with self.subTest(x=x, y=y, z=z, split=split):
                    self.check_total((x, y, x, z), [quantity], objects=objects,
                                     policies={'cost': policy}, variables=variables)
