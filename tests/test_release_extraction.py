"""Anonymous, authored provider-shaped inputs and hand-derived expectations."""
from copy import deepcopy
from itertools import product
from unittest import TestCase

from release_intelligence import dynamics, extraction, recognition


def source(text='{T}: Add {U}.', line='Artifact', **fields):
    return dict(layout='normal', type_line=line, oracle_text=text, **fields)


class Extraction(TestCase):
    def supported(self, row):
        result = extraction.extract(row)
        self.assertEqual(result['status'], 'recognized', result)
        self.assertNotIn('name', result['normalized'])
        self.assertEqual(recognition.recognize(result['normalized'])['descriptor'], result['descriptor'])
        return result['descriptor']

    def withheld(self, row, status=None):
        result = extraction.extract(row)
        self.assertIsNone(result['descriptor'], result)
        self.assertIsNone(result['normalized'])
        self.assertRegex(result['reason'], r'^[a-z-]+$')
        if status:
            self.assertEqual(result['status'], status)

    def test_reserved_words_are_never_inert_subtypes(self):
        for noun in ('Island', 'Mountain', 'Forest', 'Swamp', 'Plains', 'Artifact', 'Creature',
                     'Enchantment', 'Land', 'Basic', 'Snow', 'World', 'Legendary'):
            for spelling in product(*[(c.lower(), c.upper()) for c in noun]):
                for head in ('Artifact', 'Land', 'Artifact Land', 'Creature'):
                    line = head + ' — ' + ''.join(spelling)
                    data = source(line=line, toughness='2' if head == 'Creature' else None)
                    self.assertIsNone(extraction.extract(data)['descriptor'], line)
        for line in ('Artifact — Artifact', 'Artifact — Creature', 'Artifact — Creature Elf',
                     'Artifact — Snow', 'Creature — Legendary', 'Snow — Land', 'Creature Snow',
                     'Elf Creature', 'Land — Artifact', 'Land — Food', 'Artifact — Elf',
                     'Artifact — Food Food', 'Creature — Clue', 'Artifact — food', 'Land — gate',
                     'Land — Gate Island', 'Land — Gate ISLAND', 'Land — Island Gate',
                     'Creature — ELF', 'Creature — Elf wizard', 'Creature — Elf EIf',
                     'Legendary Artifact', 'World Enchantment', 'Basic Creature', 'Snow Basic Land',
                     'Artifact Artifact', 'Land Artifact', 'Kindred Artifact', 'Artifact — Unknown'):
            with self.subTest(line=line):
                fields = dict(toughness='2') if 'Creature' in line.split(' — ')[0] else {}
                self.withheld(source(line=line, **fields))

    def test_scoped_characteristics_preserve_operational_labels(self):
        for line, labels in (
                ('Artifact — Food', ['artifact', 'food']),
                ('Artifact — Treasure', ['artifact', 'treasure']),
                ('Artifact — Clue', ['artifact', 'clue']),
                ('Artifact — Powerstone', ['artifact']),
                ('Land — Gate', ['land']), ('Artifact Land — Cave', ['artifact', 'land']),
                ("Land — Urza's Power-Plant", ['land']),
                ('Snow Land — Locus', ['land']), ('Basic Snow Land', ['land']),
                ('Enchantment — Shrine', ['enchantment']),
                ('Creature — Elf', ['creature', 'elf']),
                ('Creature — Phyrexian Elf Artificer', ['creature', 'elf']),
                ('Artifact Creature — Food Golem', ['artifact', 'creature', 'food']),
                ('Creature — Squirrel', ['creature'])):
            with self.subTest(line=line):
                fields = dict(toughness='3') if 'creature' in labels else {}
                spec = self.supported(source(line=line, **fields))
                self.assertEqual(spec['types'], labels)
                self.assertEqual(spec.get('toughness'), 3 if fields else None)

    def test_no_approximation_or_first_face_fallback(self):
        for line in (' Artifact', 'Artifact ', 'Artifact  Land', 'Artifact\n', 'Artifact — ',
                     'Artifact - Food', 'Artifact — Food // Land', 'Artifact — Food — Clue',
                     'Artifact — Food  Clue', 'Land — Іsland', 'Land — Island\u200b', 'Artifact — Food\t',
                     'Land — IsLand', 'Card', 'A' * 201, None, ['Artifact']):
            self.withheld(source(line=line))
        for fields in (dict(object='card_face'), dict(layout='split'), dict(layout='transform'), dict(card_faces=[]),
                       dict(card_faces=[source()]), dict(card_faces=None), dict(toughness='2'),
                       dict(power='0'), dict(loyalty='3'), dict(defense='2')):
            self.withheld(dict(source(), **fields))
        for row in (True, None, {}, [], source(None), source([]), source(''), source('x' * 2049),
                    source('\n'.join(['{T}: Add {B}.'] * 9)), source(line='Creature')):
            self.withheld(row)
        for value in (0, 1, True, '', '*', 'X', '01', '0', '2\n', '1000'):
            self.withheld(source(line='Creature', toughness=value))
        self.withheld(source(line='Creature', toughness='1', power='*'))

    def test_name_ablation_bounds_and_no_unparsed_echo(self):
        data = source('Sacrifice a creature: This artifact deals 1 damage to any target.')
        before = deepcopy(data)
        baseline = extraction.extract(data)
        for label in ('', None, 'Secret', 'When this dies, draw a card.'):
            self.assertEqual(extraction.extract(dict(data, name=label)), baseline)
        self.assertEqual(self.supported(data)['abilities'], [
            dict(sacrifice='creature', op='damage', target='any')])
        for text in ('sacrifice a creature: deal 1 to any target', 'sacrifice creature: deal 1 to target any'):
            self.assertEqual(extraction.extract(source(text)), baseline)
        baseline['normalized']['types'].clear()
        baseline['descriptor']['abilities'].clear()
        self.assertEqual(data, before)
        self.assertEqual(len(self.supported(data)['abilities']), 1)
        private = source('{T}: Add {U}.\nnot-for-export')
        self.withheld(private, 'partial')
        self.assertNotIn('not-for-export', str(extraction.extract(private)))

    def test_second_field_checks_do_not_author_abilities(self):
        self.supported(source('{T}: Add {W} or {B}.', produced_mana=['B', 'W'], keywords=[]))
        self.supported(source('Persist', 'Creature', toughness='2', keywords=['Persist']))
        for metadata in (dict(produced_mana=[]), dict(produced_mana=['U', 'R']),
                         dict(produced_mana=['U', 'U']), dict(produced_mana='U'), dict(keywords=[{}]),
                         dict(keywords=['Persist']), dict(keywords=['Flying'])):
            self.withheld(source(**metadata), 'conflict')
        self.withheld(source('Undying', 'Creature', toughness='3', keywords=['Persist']), 'conflict')
        self.withheld(source('', keywords=['Haste']))

    def test_production_costs_and_target_modes(self):
        for text, ability in (
                ('{T}: Add {B}{B} or {U}{U}.', dict(op='mana', tap=True, amount=2, kinds='BU')),
                ('{T}: Add {W}, {U}, or {G}.', dict(op='mana', tap=True, amount=1, kinds='WUG')),
                ('{T}: Add {G} for each Elf on the battlefield.',
                 dict(op='mana', tap=True, amount='elves', kinds='G')),
                ('{2}, {T}: Add {C} for each artifact you control.',
                 dict(op='mana', tap=True, amount='artifacts', kinds='C', cost=['2'])),
                ('{T}, Pay 2 life: Add {R}.', dict(op='mana', tap=True, amount=1, kinds='R', life=2)),
                ('{T}: Add {R}. You lose 2 life.', dict(op='mana', tap=True, amount=1, kinds='R', loss=2)),
                ('{T}, Sacrifice this artifact: Add one mana of any color.',
                 dict(op='mana', tap=True, sacrifice='self', amount=1, kinds='WUBRG')),
                ('{1}{R}{R}, {T}, Sacrifice a Clue: Draw two cards.',
                 dict(op='draw', tap=True, amount=2, cost=['1', 'R', 'R'], sacrifice='clue')),
                ('{W/U}{W/U}: Untap target artifact.',
                 dict(op='untap', target='artifact', cost=['W/U', 'W/U'])),
                ('{Q}: Tap target land.', dict(op='tap', untap=True, target='land')),
                ('Sacrifice another creature: Deal 2 damage to target player.',
                 dict(op='damage', amount=2, target='player', sacrifice='another')),
                ('sacrifice a token: deal 3 to target opponent',
                 dict(op='damage', amount=3, target='opponent', sacrifice='token')),
                ('Sacrifice an artifact: Destroy target creature.',
                 dict(op='destroy', target='creature', sacrifice='artifact')),
                ('{1}: Return target artifact to its owner\'s hand.',
                 dict(op='bounce', target='artifact', cost=['1'])),
                ("{U}: Exile another target creature, then return it to the battlefield tapped "
                 "under its owner's control.", dict(op='blink', target='other_creature', cost=['U'], tapped=True))):
            with self.subTest(text=text):
                self.assertEqual(self.supported(source(text))['abilities'], [ability])

    def test_listener_scope_and_bound_quantities(self):
        for text, ability in (
                ('When this creature enters the battlefield, draw a card.', dict(op='draw', on='self_enter')),
                ('When this creature dies, create a Food token.', dict(op='food', on='self_death')),
                ('Whenever a creature dies, create two tapped Treasure tokens.',
                 dict(op='treasure', on='death', amount=2, tapped=True)),
                ('Whenever another nontoken creature you control dies, create a Clue token.',
                 dict(op='clue', on='another_nontoken_death')),
                ('Whenever a creature token you control dies, each opponent loses 2 life.',
                 dict(op='lose', amount=2, on='own_token_death')),
                ('Whenever a creature an opponent controls dies, draw three cards.',
                 dict(op='draw', amount=3, on='opponent_death')),
                ('Whenever you sacrifice an artifact, put a +1/+1 counter on this creature.',
                 dict(op='counter', on='artifact_sacrifice')),
                ('Whenever you sacrifice a Food, create a 1/1 creature token.',
                 dict(op='token', on='food_sacrifice')),
                ('Whenever you gain life, draw that many cards.', dict(op='draw', on='gain', amount='event')),
                ('Whenever an opponent loses life, you gain that much life.',
                 dict(op='gain', on='opponent_loss', amount='event')),
                ('Whenever you draw a card, target opponent loses 2 life and you gain 2 life.',
                 dict(op='drain', on='draw', target='opponent', amount=2)),
                ('Whenever one or more +1/+1 counters are put on this creature, scry 1.',
                 dict(op='scry', on='counter')),
                ('Whenever a land enters under your control, each opponent mills 2.',
                 dict(op='mill', self=False, on='land_enter', amount=2)),
                ('Sacrifice a Food: Return this card from your graveyard to the battlefield tapped.',
                 dict(op='return', sacrifice='food', tapped=True)),
                ('{B}: Return target creature card from your graveyard to the battlefield.',
                 dict(op='return_target', target='creature', cost=['B'])),
                ('{B}: Return target creature card from your graveyard to your hand.',
                 dict(op='regrow', target='creature', cost=['B'])),
                ('This creature enters tapped.', dict(op='enter_tapped')),
                ('If you would gain life, you gain twice that much life instead.', dict(op='double_life')),
                ('If you would create one or more tokens, create twice that many instead.',
                 dict(op='double_tokens')),
                ('If one or more +1/+1 counters would be put on a permanent you control, '
                 'twice that many are put on it instead.', dict(op='double_counters')),
                ('If one or more +1/+1 counters would be put on a creature you control, '
                 'that many plus one are put on it instead.', dict(op='extra_counter')),
                ('Undying', dict(op='undying', on='self_death')),
                ('Persist', dict(op='persist', on='self_death'))):
            with self.subTest(text=text):
                self.assertEqual(self.supported(source(text, 'Creature', toughness='3'))['abilities'], [ability])

    def test_events_and_effects_compose_across_families(self):
        contexts = {
            'an artifact enters under your control': 'artifact_enter',
            'a nontoken creature you control dies': 'own_nontoken_death',
            'another creature you control dies': 'another_death',
            'a player sacrifices a permanent': 'any_sacrifice',
            'an opponent gains life': 'opponent_gain',
            'you sacrifice a Clue': 'clue_sacrifice',
        }
        effects = {
            'you gain 3 life': dict(op='gain', amount=3),
            'create a Treasure token': dict(op='treasure'),
            'put two +1/+1 counters on target creature': dict(op='counter', target='creature', amount=2),
            'draw a card': dict(op='draw'),
            'this artifact deals 2 damage to any target': dict(op='damage', target='any', amount=2),
        }
        for condition, event in contexts.items():
            for effect, fields in effects.items():
                with self.subTest(condition=condition, effect=effect):
                    data = source(f'Whenever {condition}, {effect}.')
                    self.assertEqual(self.supported(data)['abilities'], [dict(fields, on=event)])
                    self.withheld(source(f'Whenever {condition}, {effect} unless a player pays {{1}}.'))

    def test_incomplete_and_conflicting_statements_withhold_whole_result(self):
        for text in ('{T}: Add {R}{G}.', '{T}: Add {R} or {U}{U}.', '{T}: Add {U}',
                     '{T}: Add {G} for each Elf you control.', '{T}: Add {U}. (Remember this.)',
                     '{T}: Add {U}. Spend this only on creatures.', '{X}: Draw a card.',
                     '{T}: Draw two card.', '{1}: Draw a card. Activate only as a sorcery.',
                     'When this creature enters, draw a card.', 'Sacrifice this land: Draw a card.',
                     'Sacrifice this card: Draw a card.', '{T}: Put a +1/+1 counter on this creature.',
                     'Whenever another creature dies, draw a card.', 'When a creature dies, add {G}.',
                     'Whenever you gain life, you may draw a card.',
                     'Whenever you draw your second card each turn, create a Food token.',
                     'Whenever you sacrifice a Food, create a tapped 2/2 creature token.',
                     'Whenever a creature dies, each opponent loses 2 life and you gain 1 life.',
                     'Sacrifice a creature: Deal 1 damage to target creature you control.',
                     'sacrifice a creature: deal 1 to any target only once',
                     'Sacrifice two creatures: Draw a card.', 'Sacrifice a Food: Add {G}.',
                     '{T}: Deal 1 damage to target land.', 'Undying (more text)', ''):
            with self.subTest(text=text):
                self.withheld(source(text))
                self.withheld(source('{2}: Scry 1.\n' + text), 'partial')
        for text in ('{T}: Add {R} or {R}.', '{T}: Add {G} or {W}.\n{T}: Add {W} or {G}.',
                     '{T}: Draw a card.\nUnknown\n{T}: Draw a card.', '{Q}, {T}: Draw a card.',
                     'Undying', 'Whenever you draw a card, you gain that much life.'):
            self.withheld(source(text), 'conflict')

    def test_no_unconsumed_insertions(self):
        for text in ('{T}: Add {U}.', 'When this artifact enters, draw a card.',
                     'Whenever a creature dies, create a Food token.', 'sacrifice a creature: deal 1 to any target'):
            self.supported(source(text))
            for position in range(len(text) + 1):
                for extra in (' only once', ' unless you lose 2 life', ' may', ' (optional)', '\t', '\r', ' // ', ' '):
                    changed = text[:position] + extra + text[position:]
                    self.assertIsNone(extraction.extract(source(changed))['descriptor'], changed)

    def test_paid_victim_returns_as_a_new_target(self):
        outlet = source('sacrifice a creature: deal 1 to any target\n'
                        'Whenever a creature you control dies, draw a card.')
        defs = dict(x=self.supported(outlet), y=self.supported(source('Undying', 'Creature', toughness='2')))
        start = dynamics.initial(dict(objects=[dict(id=k, card=k) for k in defs]), defs)
        rows, gaps = dynamics.edges(start, defs)
        self.assertFalse(gaps)
        self.assertCountEqual([a['target'] for a, t in rows], ['A', 'B', 'y'] * 2)
        # One branch targeted the victim before it paid the cost. Undying and
        # the draw both resolve above the original damage obligation.
        state = next(t for a, t in rows if a['target'] == 'y' and t['stack'][-1]['effect'] == 'undying')
        self.assertEqual(state['objects'][1]['zone'], 'graveyard')
        outcomes = []
        for op in ('pass', 'pass', 'resolve') * 3:
            actions, gaps = dynamics.edges(state, defs)
            self.assertFalse(gaps)
            (action, state), = [(a, t) for a, t in actions if a['op'] == op]
            if op == 'resolve':
                outcomes.append(action['outcome'])
        self.assertEqual(outcomes, ['resolved', 'resolved', 'failed_target'])
        victim = state['objects'][1]
        self.assertEqual((victim['zone'], victim['counters'], victim['damage']), ('battlefield', 1, 0))
        self.assertEqual(state['drawn']['A'], 1)
