"""Independent controls for observation compilation and the conditional roster."""
from collections import Counter
from copy import deepcopy
from unittest import TestCase

from research_knowledge import cards
from release_intelligence import dynamics, recognition, roster


def premise(*lines, types='artifact', **metadata):
    return dict(types=types.split(), abilities=list(lines), **metadata)


class Recognition(TestCase):
    def test_cost_event_and_target_controls(self):
        # New, anonymous combinations with hand-derived answers.
        examples = [
            ('pay 1 life, tap: produce 2 of R/U', dict(op='mana', life=1, tap=True, amount=2, kinds='RU')),
            ('tap: produce 2 of R/U and lose 1 life', dict(op='mana', tap=True, amount=2, kinds='RU', loss=1)),
            ('pay W/U W/U, sacrifice self: draw 2', dict(op='draw', cost=['W/U', 'W/U'], sacrifice='self', amount=2)),
            ('pay 3, tap: produce elves of any color', dict(op='mana', tap=True, cost=['3'], kinds='WUBRG', amount='elves')),
            ('tap: produce 1 of palette', dict(op='mana', tap=True, kinds='palette', amount=1)),
            ('untap: tap target land', dict(op='tap', untap=True, target='land')),
            ('tap: deal 1 to target opponent', dict(op='damage', tap=True, target='opponent')),
            ('tap: deal 1 to target player', dict(op='damage', tap=True, target='player')),
            ('tap: deal 1 to target creature', dict(op='damage', tap=True, target='creature')),
            ('pay 2 C: blink target other creature tapped',
             dict(op='blink', cost=['2', 'C'], target='other_creature', tapped=True)),
            ('sacrifice another creature: gain sacrificed toughness life',
             dict(op='gain', amount='toughness', sacrifice='another')),
            ('when this taps: lose 1 life', dict(op='lose', on='tap', self=True)),
            ('when a creature dies: drain 1 from target player', dict(op='drain', on='death', target='player')),
            ('when your creature dies: drain 1 from opponent', dict(op='drain', on='own_death')),
            ('when another creature you control dies: drain 1 from target opponent',
             dict(op='drain', on='another_death', target='opponent')),
            ('when you sacrifice a clue: draw 1', dict(op='draw', on='clue_sacrifice')),
            ('sacrifice food: return self from your graveyard', dict(op='return', sacrifice='food')),
            ('enters tapped', dict(op='enter_tapped')),
            ('when this dies: create 2 clue tapped', dict(op='clue', on='self_death', amount=2, tapped=True)),
            ('when you lose life: draw that many', dict(op='draw', on='loss', amount='event')),
            ('when an opponent loses life: gain that much life', dict(op='gain', on='opponent_loss', amount='event')),
            ('when this enters: lose 2 life then draw 3', dict(op='draw', on='self_enter', loss=2, amount=3)),
        ]
        for phrase, expected in examples:
            with self.subTest(phrase=phrase):
                result = recognition.recognize(premise(phrase, types='creature', toughness=3))
                self.assertEqual(result['descriptor'], dict(types=['creature'], toughness=3, abilities=[expected]))
                self.assertEqual(result['gaps'], [])

    def test_name_and_metadata_supply_no_behavior(self):
        anonymous = premise('when you gain life: create 2 treasure')
        expected = recognition.recognize(anonymous)
        for name in (None, '', 'Unknown', 'Uktabi Orangutan', 'tap: draw 4'):
            self.assertEqual(recognition.recognize(dict(anonymous, name=name)), expected)
        other = recognition.recognize(premise('tap: gain 2 life', name='Uktabi Orangutan'))
        self.assertNotEqual(other['descriptor'], expected['descriptor'])
        self.assertIsNone(recognition.recognize(premise(name='Uktabi Orangutan'))['descriptor'])

    def test_any_unparsed_clause_withholds_the_descriptor(self):
        for text in (
                'tap: draw 1 only once', 'tap: draw 1 if ahead', 'tap: draw 1\n',
                'tap: draw 1\nthen shuffle', 'tap: draw 1 or draw 2', 'tap: may draw 1',
                'tap: draw 1 and lose 1 life', 'sorcery, tap: draw 1', 'when your second creature dies: draw 1',
                'when a creature dies: produce 1 of G', 'tap: deal 2 to target creature you control',
                'tap: deal 2 to target land', 'tap: destroy target player', 'pay X: gain 1 life',
                'tap: produce 2 of any combination', 'tap: produce 1 of W/0', 'tap: produce 0 of C',
                'sacrifice two creatures: draw 1', 'tap: gain sacrificed toughness life',
                'tap: return self from your graveyard', 'draw 1', 'tap: draw 01'):
            with self.subTest(text=text):
                failed = recognition.recognize(premise(text))
                self.assertEqual(failed['status'], 'unsupported')
                self.assertIsNone(failed['descriptor'])
                partial = recognition.recognize(premise('tap: scry 1', text))
                self.assertEqual(partial['status'], 'partial')
                self.assertIsNone(partial['descriptor'])
                self.assertEqual(partial['observations'][0]['ability']['op'], 'scry')
                self.assertTrue(partial['gaps'][0].startswith('1/'))

    def test_conflicts_outrank_partial_recognition(self):
        for row in (premise('tap: draw 1', 'tap, untap: draw 2'),
                    premise('tap: produce 1 of W/U', 'tap: produce 1 of U/W'),
                    premise('tap: draw 1', 'unknown', 'tap: draw 1'),
                    premise('when this dies: persist'), premise('tap: draw that many'),
                    premise('when this enters: undying', types='creature'),
                    premise('tap: produce 1 of W/W'), premise('tap: draw 1', types='artifact artifact'),
                    premise('tap: draw 1', types='land elf'), premise('tap: draw 1', toughness=3)):
            with self.subTest(row=row):
                result = recognition.recognize(row)
                self.assertEqual(result['status'], 'conflict')
                self.assertIsNone(result['descriptor'])

    def test_structure_bounds_and_mutation_isolation(self):
        cycle = []
        cycle.append(cycle)
        for row in (None, cycle, 'ability', {}, premise('tap: draw 1', source=True), premise({'op': 'draw'}),
                    premise('tap: draw 1', types='sorcery'), premise('x' * 201), premise(*['tap: draw 1'] * 9),
                    premise('tap: draw 1', types='creature', toughness=True), premise('tap: draw 1', exclusions=[1])):
            self.assertIsNone(recognition.recognize(row)['descriptor'])
        row = premise('pay 1, tap: draw 1', exclusions=['entry-condition'])
        before = deepcopy(row)
        result = recognition.recognize(row)
        result['exclusions'].clear()
        result['descriptor']['types'].clear()
        result['observations'][0]['ability']['cost'].clear()
        self.assertEqual(row, before)
        self.assertEqual(result['descriptor']['abilities'][0]['cost'], ['1'])

    def test_compilation_changes_successors_and_life_payment_legality(self):
        def activate(text):
            spec = recognition.recognize(premise(text))['descriptor']
            defs = dict(anonymous=spec)
            start = dynamics.initial(dict(objects=[dict(id='x', card='anonymous')], life=dict(A=1)), defs)
            edges, gaps = dynamics.edges(start, defs)
            self.assertFalse(gaps)
            return [a['kind'] for a, s in edges if a['op'] == 'activate']

        self.assertCountEqual(activate('tap: produce 1 of R/U'), ['R', 'U'])
        self.assertEqual(activate('pay 2 life, tap: produce 1 of R/U'), [])
        self.assertEqual(activate('tap: produce 1 of G and lose 2 life'), ['G'])

    def test_roster_compiles_without_lookup_or_name_overlap(self):
        rows = roster.rows()
        keys = {r['name'].casefold() for r in rows}
        self.assertEqual(len(keys), len(rows))
        self.assertTrue(keys.isdisjoint(n.casefold() for n in cards.descriptors()))
        self.assertGreaterEqual(len(keys), 390)
        families = Counter()
        nonland = 0
        for row in rows:
            result = recognition.recognize(row)
            self.assertEqual(result['status'], 'recognized', row['name'])
            self.assertEqual(len(result['descriptor']['abilities']), len(row['abilities']))
            self.assertEqual(recognition.recognize(dict(row, name='anonymous')), result)
            families.update({cards._family(a) for a in result['descriptor']['abilities']})
            nonland += 'land' not in row['types']
        self.assertGreater(nonland, 150)
        self.assertGreater(sum(n > 1 for n in families.values()), 25)
        rows[0]['abilities'].clear()
        self.assertTrue(roster.rows()[0]['abilities'])
