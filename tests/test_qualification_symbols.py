"""Independent token, occurrence and contribution checks on synthetic costs."""
from copy import deepcopy
from itertools import combinations
import unittest

from card_intelligence.mana_qualification import symbols as s
from card_intelligence.state_mana import model as m


def policy(**changes):
    return dict(dict(version='contribution-v1', families=[], colors=[], match='any',
                     exclude=[], measure='once'), **changes)


class Symbols(unittest.TestCase):
    def test_inventory(self):
        state = dict(objects=[
            dict(id='a', mana_cost=['{W/U}', '{7}', '{W/U}']),
            dict(id='b', mana_cost=['{W/U}']), dict(id='empty', mana_cost=[]),
            dict(id='missing'), dict(id='gap', mana_cost=dict(status='UNKNOWN'))])
        m.normalize_state(state)
        before = deepcopy(state)
        indexed = s.inventory(state)
        self.assertEqual(state, before)
        self.assertEqual(set(indexed), {'a', 'b', 'empty'})
        self.assertEqual(indexed['empty'], [])
        self.assertEqual([(row['object_id'], row['position'], row['token'])
                          for row in indexed['a']],
                         [('a', 0, '{W/U}'), ('a', 1, '{7}'), ('a', 2, '{W/U}')])
        self.assertEqual(len({row['occurrence_id'] for rows in indexed.values() for row in rows}), 4)
        state['objects'].reverse()
        self.assertEqual(s.inventory(state), indexed)
        a = next(obj for obj in state['objects'] if obj['id'] == 'a')
        a['mana_cost'][0] = '{G}'
        self.assertNotEqual(s.inventory(state)['a'][0]['occurrence_id'], indexed['a'][0]['occurrence_id'])
        self.assertEqual(indexed['a'][0]['token'], '{W/U}')

    def test_descriptors(self):
        for n in range(100):
            token = '{%d}' % n
            row = s.parse(token)
            self.assertEqual((row['number'], row['family'], row['colors']), (n, 'generic', []))
            self.assertEqual(row['payment_alternatives'], [dict(kind='generic', quantity=n)])
            self.assertEqual(s.project(row, policy(), {}, {})['value'], 1)
            self.assertEqual(s.project(row, policy(measure='number'), {}, {})['value'], n)
        for body, family, colors, alternatives in [
                ('W', 'colored', 'W', ['colored']),
                ('C', 'colorless', '', ['colorless']),
                ('G/W', 'hybrid', 'GW', ['colored', 'colored']),
                ('2/U', 'numeric_hybrid', 'U', ['generic', 'colored']),
                ('B/P', 'phyrexian', 'B', ['colored', 'life']),
                ('R/W/P', 'hybrid_phyrexian', 'RW', ['colored', 'colored', 'life']),
                ('X', 'variable', '', ['variable']),
                ('S', 'snow', '', ['snow_qualified'])]:
            with self.subTest(body=body):
                row = s.parse('{'+body+'}')
                self.assertEqual((row['family'], row['colors']), (family, list(colors)))
                self.assertEqual(row['components'], body.split('/'))
                self.assertEqual([p['kind'] for p in row['payment_alternatives']], alternatives)
                self.assertEqual(row['number'], 2 if body == '2/U' else None)
                self.assertEqual(row['variable'], 'X' if body == 'X' else None)
        self.assertEqual(s.parse('{S}')['special'], 'snow_qualification')
        self.assertEqual(s.parse('{G/P}')['special'], 'life_alternative')

    def test_projections(self):
        # Generate each unordered pair once by stepping forward around a pentagon.
        # Derive the expected intersection sizes from sets before tokenization.
        wheel = 'WUBRG'
        for i, first in enumerate(wheel):
            for step in (1, 2):
                second = wheel[(i+step) % 5]
                pair = {first, second}
                for family, suffix in [('hybrid', ''), ('hybrid_phyrexian', '/P')]:
                    token = '{'+first+'/'+second+suffix+'}'
                    symbol = s.parse(token)
                    self.assertEqual(symbol['family'], family)
                    for size in range(1, 6):
                        for requested in combinations(wheel, size):
                            overlap = len(pair.intersection(requested))
                            for mode, eligible in [('any', overlap > 0), ('all', overlap == size),
                                                   ('none', overlap == 0)]:
                                with self.subTest(token=token, requested=requested, mode=mode):
                                    p = policy(colors=list(requested), match=mode)
                                    s.normalize_policy(p, {})
                                    result = s.project(symbol, p, {}, {})
                                    self.assertEqual(result['qualifies'], eligible)
                                    self.assertEqual(result['value'], int(eligible))
                                    p['measure'] = 'matching_colors'
                                    self.assertEqual(s.project(symbol, p, {}, {})['value'],
                                                     overlap if eligible else 0)
                    with self.assertRaises(m.Invalid):
                        s.parse('{'+second+'/'+first+suffix+'}')

    def test_shared(self):
        rows = s.inventory({'objects':[dict(id='o', mana_cost=[
            '{W/U}', '{W}', '{U/P}', '{W/U/P}', '{2/W}', '{10}', '{C}', '{S}', '{G}'])]})
        original = deepcopy(rows)
        for question, expected in [
                (policy(), 9), (policy(colors=['W']), 4), (policy(colors=['U']), 3),
                (policy(colors=['W', 'U']), 5),
                (policy(colors=['W', 'U'], measure='matching_colors'), 7),
                (policy(colors=['W', 'U'], exclude=['phyrexian', 'hybrid_phyrexian']), 3),
                (policy(families=['generic', 'colorless']), 2),
                (policy(families=['generic'], exclude=['generic']), 0),
                (policy(measure='number'), 12),
                (policy(measure='matching_colors'), 8)]:
            with self.subTest(question=question):
                s.normalize_policy(question, {})
                result = [s.project(row, question, {}, {}) for row in rows['o']]
                self.assertEqual(sum(x['value'] for x in result), expected)
        self.assertEqual(rows, original)
        q = policy(colors=['W', '$second', '$first'], measure='matching_colors')
        self.assertEqual(s.normalize_policy(q, {'first':['W'], 'second':['U','W']}), {'first','second'})
        self.assertEqual(q['colors'], ['$first', '$second', 'W'])
        for choice, expected in [('U', 2), ('W', 1)]:
            result = s.project(rows['o'][0], q, dict(first='W', second=choice), {})
            self.assertEqual(result['value'], expected)
        with self.assertRaises(m.Invalid):
            s.project(rows['o'][0], q, dict(second='W'), {})

    def test_context(self):
        for name in 'XYZ':
            variable = s.parse('{'+name+'}')
            p = policy(measure='variable')
            self.assertEqual(s.project(variable, policy(), {}, {})['value'], 1)
            gap = s.project(variable, p, {}, {})
            self.assertEqual((gap['value'], gap['reason']), (None, 'MISSING_VARIABLE'))
            for n in (0, 4, 1_000_000):
                self.assertEqual(s.project(variable, p, {}, {name:n})['value'], n)
            for bad in (True, -1, 1_000_001, 4.5, None):
                with self.assertRaises(m.Invalid):
                    s.project(variable, p, {}, {name:bad})
            p['exclude'] = ['variable']
            self.assertEqual(s.project(variable, p, {}, {})['value'], 0)
        unknown = s.parse('{Q}')
        self.assertEqual(unknown['family'], 'unsupported')
        self.assertEqual(unknown['payment_alternatives'], [])
        unresolved = s.project(unknown, policy(colors=['G']), {}, {})
        self.assertIsNone(unresolved['value'])
        self.assertIsNone(unresolved['qualifies'])
        self.assertEqual(unresolved['reason'], 'UNSUPPORTED_SYMBOL')

    def test_refusal(self):
        for token in ('', '{}', '{W', 'G}', '[R]', ' {G}', '{G}\n', '{U}{G}', '{0/W}',
                      '{G/G}', '{G//U}', '{C/W}', '{10/R}', '{R/2}', '{U/P/W}', '{P/B}',
                      '{G/P/P}', '{2/W/P}', '{02}', '{100}', '{XYZ}', '{X/P}', '{W/U//}',
                      '{S/W}', '{u}', '{７}', '{'+'1'*2000+'}', None, {}, 1):
            with self.subTest(token=token), self.assertRaises(m.Invalid):
                s.parse(token)
        for mutation in (dict(version='future'), dict(families=['unsupported']), dict(match='either'),
                         dict(colors=['C']), dict(colors=['$unknown']), dict(colors=['G','G']),
                         dict(colors=[{}]), dict(colors=['R']*17), dict(families='hybrid'),
                         dict(exclude=['generic','generic']), dict(measure='devotion'),
                         dict(approved=True), dict(exclude=[None])):
            with self.subTest(mutation=mutation), self.assertRaises(m.Invalid):
                s.normalize_policy(policy(**mutation), {})
        with self.assertRaises(m.Invalid):
            m.normalize_state({'objects':[dict(id='a', mana_cost=['{W}']*33)]})
