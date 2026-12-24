"""Hand-derived conditional behavior panels, independent of descriptor generation.

The named subjects are the input inventory. Assertions below concern functional
consequences on hypothetical states, not independent source transcription.
"""
from collections import Counter
import unittest

from research_knowledge import cards, engine


# An individual entry specifies the complete output alternatives of one mode.
# A second mode receives its own case in this panel or a different panel.
PRODUCERS = {
    ('W', 1): ('Ancient Den', 'Gold Myr', 'Mox Pearl', 'Plains', 'Snow-Covered Plains'),
    ('U', 1): ('Seat of the Synod', 'Silver Myr', 'Mox Sapphire', 'Island', 'Snow-Covered Island'),
    ('B', 1): ('Vault of Whispers', 'Leaden Myr', 'Mox Jet', 'Swamp', 'Snow-Covered Swamp'),
    ('R', 1): ('Great Furnace', 'Iron Myr', 'Mox Ruby', 'Mountain', 'Snow-Covered Mountain'),
    ('G', 1): ('Tree of Tales', 'Copper Myr', 'Mox Emerald', 'Forest', 'Snow-Covered Forest',
               'Llanowar Elves', 'Fyndhorn Elves', 'Elvish Mystic'),
    ('C', 1): ('Wastes', 'Snow-Covered Wastes', 'Darksteel Citadel', 'Reliquary Tower',
               'Miren, the Moaning Well', 'High Market', 'Rishadan Port', 'Phyrexian Tower',
               'Shimmering Grotto', 'Unknown Shores', 'Tarnished Citadel', 'Mind Stone'),
    ('C', 2): ('Ancient Tomb', 'Sol Ring', 'Palladium Myr', 'Hedron Archive', 'Worn Powerstone'),
    ('C', 3): ('Basalt Monolith', 'Dreamstone Hedron', 'Thran Dynamo'),
    ('BUGRW', 1): ('Birds of Paradise', 'Paradise Druid', 'Sylvan Caryatid',
                   'Ornithopter of Paradise', 'Scuttlemutt', 'Manalith', 'Darksteel Ingot',
                   'Lotus Petal', 'Tarnished Citadel', 'Mana Confluence', 'City of Brass'),
    ('BUGRW', 3): ('Black Lotus',),
    ('GWU', 1): ('Noble Hierarch',),
    ('BGR', 1): ('Ignoble Hierarch',),
}
FILTERS = ('Shimmering Grotto', 'Unknown Shores')
CONTEXT = ('Arcane Signet', 'Command Tower')
VARIABLE = {"Gaea's Cradle": ('G', 2), 'Tolarian Academy': ('U', 3),
            'Circle of Dreams Druid': ('G', 3), 'Priest of Titania': ('G', 4),
            'Wirewood Channeler': ('BUGRW', 4), 'Cabal Coffers': ('B', 3)}
CONVERT = {"Ashnod's Altar": ('C', 2), 'Phyrexian Altar': ('BUGRW', 1),
           'Phyrexian Tower': ('B', 2), 'Krark-Clan Ironworks': ('C', 2)}
DRAW = {'Jayemdae Tome': (4, 1), 'Mind Stone': (1, 1), 'Hedron Archive': (2, 2),
        'Dreamstone Hedron': (3, 3)}
OUTLETS = ('High Market', 'Miren, the Moaning Well', 'Carrion Feeder',
           'Bloodflow Connoisseur', 'Viscera Seer', 'Yawgmoth, Thran Physician')
DRAIN = ('Blood Artist', 'Falkenrath Noble', 'Zulaport Cutthroat', 'Vindictive Vampire',
         'Cruel Celebrant', 'Bastion of Remembrance')
OBSERVERS = ('Pitiless Plunderer', 'Midnight Reaper')
RETURNS = ('Young Wolf', 'Strangleroot Geist', 'Butcher Ghoul', 'Kitchen Finks', 'Safehold Elite')
BODIES = ('Doomed Traveler', 'Hunted Witness')
ENTRY = ('Wall of Omens', 'Elvish Visionary', 'Baleful Strix')
WARDENS = ('Soul Warden', 'Essence Warden')
REPLACE = ('Parallel Lives', 'Anointed Procession')
HASTE = ('Fervor', 'Fires of Yavimaya')
PING = ('Prodigal Sorcerer', 'Prodigal Pyromancer', 'Cunning Sparkmage', 'Staff of Nin')
SPECIAL = ('Basalt Monolith', 'Aphetto Alchemist', 'Icy Manipulator', 'Rishadan Port',
           'Reassembling Skeleton', 'Doomed Necromancer', 'Eldrazi Displacer',
           'Kitchen Finks', 'City of Brass')


def body(key, name, **facts):
    return dict(id=key, card=name, **facts)


def read(s, key='x'):
    return next(o for o in s['objects'] if o['id'] == key)


class Roster(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roster = cards.descriptors()

    def position(self, name, *others, stock=0, currency='C', facts=None, **state):
        pool = [dict(id='p', amount=stock, kind=currency)] if stock else []
        return engine.initial(dict(objects=[body('x', name, **(facts or {})), *others],
                                   pool=pool, **state), self.roster)

    def rows(self, s, **predicate):
        rows, gaps = engine.edges(s, self.roster)
        self.assertEqual(gaps, [])
        return [(a, c) for a, c in rows if all(a.get(k) == v for k, v in predicate.items())]

    def choose(self, s, **predicate):
        rows = self.rows(s, **predicate)
        self.assertEqual(len(rows), 1, predicate)
        return rows[0][1]

    def resolve(self, s, **predicate):
        first = self.choose(s, op='pass')
        second = self.choose(first, op='pass')
        return self.choose(second, op='resolve', outcome='resolved', **predicate)

    def test_inventory_and_evidence_limits(self):
        # No new binding or sibling silently enters the measured population.
        expected = Counter()
        for group in (*PRODUCERS.values(), FILTERS, CONTEXT, VARIABLE, CONVERT, DRAW, OUTLETS,
                      DRAIN, OBSERVERS, RETURNS, BODIES, ENTRY, WARDENS, REPLACE, HASTE, PING, SPECIAL):
            expected.update(list(group))
        self.assertEqual((len(expected), sum(expected.values())), (110, 123))
        self.assertEqual(expected, {n: len(c['abilities']) for n, c in self.roster.items()})
        records = cards.inventory()
        self.assertEqual(set(records), set(expected))
        historical = {'Command Tower', 'Rishadan Port', 'Snow-Covered Wastes', 'Tarnished Citadel',
                      'City of Brass', 'Cabal Coffers'}
        self.assertEqual(len({x['binding'] for x in records.values()}), len(expected))
        for name, record in records.items():
            self.assertFalse(any(record[k] for k in ('current_source', 'complete_card', 'execution')))
            if name in historical:
                self.assertEqual(record['historical']['release'], 'scryfall-mb2-30754638264-1')
                self.assertEqual(len(record['historical']['subjects']), expected[name])
            else:
                self.assertIsNone(record['historical'])
                self.assertEqual(record['provenance'], 'authored-hypothesis')
        with self.assertRaises(ValueError):
            self.position('Unlisted sibling')

    def test_fixed_and_choice_lots(self):
        for (colors, amount), names in PRODUCERS.items():
            for name in names:
                with self.subTest(name=name, kinds=colors):
                    s = self.position(name)
                    rows = [(a, c) for a, c in self.rows(s, effect='mana') if a['kind'] in colors]
                    self.assertCountEqual([a['kind'] for a, _ in rows], list(colors))
                    for a, c in rows:
                        unit, = c['pool']
                        self.assertEqual((unit['kind'], unit['amount'], unit['source']),
                                         (a['kind'], amount, 'x'))
                        if name in ('Black Lotus', 'Lotus Petal'):
                            self.assertEqual(read(c)['zone'], 'graveyard')
                        else:
                            self.assertTrue(read(c)['tapped'])
                        if name == 'City of Brass':
                            self.assertEqual(c['life']['A'], 20)
                            self.assertEqual(self.resolve(c, effect='lose')['life']['A'], 19)
                        else:
                            cost = {'Ancient Tomb': 2, 'Mana Confluence': 1,
                                    'Tarnished Citadel': 0 if colors == 'C' else 3}.get(name, 0)
                            self.assertEqual((c['life']['A'], c['stack']), (20 - cost, []))

    def test_paid_and_context(self):
        for name in FILTERS:
            with self.subTest(name=name):
                self.assertEqual(self.choose(self.position(name))['pool'][0]['kind'], 'C')
                outcomes = [(a['kind'], a.get('payment')) for a, _ in self.rows(self.position(name, stock=1))]
                self.assertCountEqual(outcomes, [('C', None)] + [(k, {'p': 1}) for k in 'WUBRG'])
        for name in CONTEXT:
            with self.subTest(name=name):
                self.assertEqual(engine.edges(self.position(name), self.roster), ([], ['NEED_PALETTE']))
                active = self.position(name, palette={'A': ['W', 'R']})
                self.assertCountEqual([s['pool'][0]['kind'] for _, s in self.rows(active)], ['R', 'W'])
                self.assertEqual(self.rows(self.position(name, palette={'A': []})), [])

    def test_population(self):
        field = [body('one', 'Llanowar Elves'), body('two', 'Elvish Mystic'),
                 body('three', 'Fyndhorn Elves', controller='B'),
                 body('four', 'Mox Jet'), body('five', 'Vault of Whispers'),
                 body('six', 'Darksteel Citadel'), body('seven', 'Swamp', tapped=True),
                 body('eight', 'Swamp'), body('nine', 'Snow-Covered Swamp')]
        for name, (colors, amount) in VARIABLE.items():
            with self.subTest(name=name):
                cost = 2 if name == 'Cabal Coffers' else 0
                if cost:
                    self.assertFalse(self.rows(self.position(name, *field, stock=1), object='x'))
                rows = self.rows(self.position(name, *field, stock=cost), object='x')
                self.assertCountEqual([a['kind'] for a, _ in rows], list(colors))
                for a, c in rows:
                    unit, = c['pool']
                    self.assertEqual((unit['kind'], unit['amount']), (a['kind'], amount))

    def test_conversion_and_activated_draw(self):
        for name, (colors, amount) in CONVERT.items():
            with self.subTest(name=name):
                s = self.position(name, body('meal', 'Ornithopter of Paradise'))
                choices = self.rows(s, object='x', sacrifice='meal')
                self.assertCountEqual([a['kind'] for a, _ in choices], list(colors))
                for _, c in choices:
                    self.assertEqual(c['pool'][0]['amount'], amount)
                    self.assertEqual(read(c, 'meal')['zone'], 'graveyard')
                    self.assertIs(read(c)['tapped'], name == 'Phyrexian Tower')
        for name, (price, drawn) in DRAW.items():
            with self.subTest(name=name):
                self.assertFalse(self.rows(self.position(name, stock=price - 1), effect='draw'))
                c = self.choose(self.position(name, stock=price), effect='draw')
                self.assertEqual((c['pool'], c['drawn']['A']), ([], 0))
                self.assertEqual(read(c)['zone'], 'battlefield' if price == 4 else 'graveyard')
                self.assertEqual(self.resolve(c)['drawn']['A'], drawn)

    def test_outlets(self):
        for name in OUTLETS:
            with self.subTest(name=name):
                price = 3 if name == 'Miren, the Moaning Well' else 0
                s = self.position(name, body('meal', 'Wall of Omens'), stock=price)
                c = self.choose(s, object='x', sacrifice='meal', target=None)
                self.assertEqual(read(c, 'meal')['zone'], 'graveyard')
                end = self.resolve(c)
                if name == 'Viscera Seer':
                    self.assertEqual(end['scry']['A'], 1)
                elif name == 'Yawgmoth, Thran Physician':
                    self.assertEqual((end['drawn']['A'], end['life']['A']), (1, 19))
                elif name in ('High Market', 'Miren, the Moaning Well'):
                    self.assertEqual(end['life']['A'], 21 if name == 'High Market' else 24)
                else:
                    self.assertEqual(read(end)['counters'], 1)

    def death(self, name, *survivors):
        s = self.position(name, body('pit', "Ashnod's Altar"), *survivors)
        return self.choose(s, object='pit', sacrifice='x')

    def test_death_and_recurrence(self):
        for name in (*DRAIN, *OBSERVERS):
            with self.subTest(name=name):
                s = self.position(name, body('pit', "Ashnod's Altar"), body('meal', 'Elvish Mystic'))
                choices = self.rows(s, object='pit', sacrifice='meal')
                self.assertEqual(len(choices), 2 if name in ('Blood Artist', 'Falkenrath Noble') else 1)
                c, = [r for _, r in choices if r['stack'][-1].get('target', 'B') == 'B']
                r = self.resolve(c)
                if name == 'Pitiless Plunderer':
                    self.assertEqual([o['card'] for o in r['objects'] if o['token']], ['#treasure'])
                elif name == 'Midnight Reaper':
                    self.assertEqual((r['drawn']['A'], r['life']['A']), (1, 19))
                else:
                    self.assertEqual(r['life'], {'A': 21, 'B': 19})
        for name in RETURNS:
            with self.subTest(name=name):
                returned = self.resolve(self.death(name))
                o = read(returned)
                sign = -1 if name in ('Kitchen Finks', 'Safehold Elite') else 1
                self.assertEqual((o['zone'], o['generation'], o['counters']), ('battlefield', 2, sign))
                if name == 'Kitchen Finks':
                    self.assertEqual(self.resolve(returned)['life']['A'], 22)
        s = self.position('Reassembling Skeleton', stock=2, currency='B', facts={'zone': 'graveyard'})
        r = self.resolve(self.choose(s, object='x'))
        self.assertEqual((read(r)['zone'], read(r)['tapped'], r['pool']), ('battlefield', True, []))

    def test_entry_and_static_effects(self):
        for name in BODIES:
            with self.subTest(name=name):
                for multiplier in (None, *REPLACE):
                    support = [body('d', multiplier)] if multiplier else []
                    end = self.resolve(self.death(name, *support))
                    self.assertEqual(sum(o['token'] for o in end['objects']), 2 if multiplier else 1)
        for name in WARDENS:
            with self.subTest(name=name):
                s = self.death('Hunted Witness', body('w', name))
                self.assertEqual(self.resolve(self.resolve(s))['life']['A'], 21)
        for name in HASTE:
            with self.subTest(name=name):
                s = self.position(name, body('elf', 'Elvish Mystic', ready=False))
                self.assertEqual(self.choose(s, object='elf')['pool'][0]['kind'], 'G')
        for name in ENTRY:
            with self.subTest(name=name):
                s = self.position(name, body('d', 'Doomed Necromancer'), stock=1, currency='B',
                                  facts={'zone': 'graveyard'})
                c = self.resolve(self.choose(s, object='d', target='x'))
                self.assertEqual((read(c)['zone'], read(c, 'd')['zone']), ('battlefield', 'graveyard'))
                self.assertEqual(self.resolve(c)['drawn']['A'], 1)

    def test_timing_and_targeted_abilities(self):
        for name in PING:
            with self.subTest(name=name):
                s = self.position(name, facts={'ready': False})
                self.assertEqual(bool(self.rows(s, target='B')), name in ('Cunning Sparkmage', 'Staff of Nin'))
                c = self.choose(self.position(name), target='B')
                self.assertEqual(self.resolve(c)['life']['B'], 19)
        for name in ('Icy Manipulator', 'Rishadan Port'):
            c = self.choose(self.position(name, body('t', 'Forest'), stock=1), object='x', target='t')
            self.assertFalse(read(c, 't')['tapped'])
            self.assertEqual((read(self.resolve(c), 't')['tapped'], c['pool']), (True, []))
        tapped = self.choose(self.position('Basalt Monolith'), effect='mana')
        s = self.resolve(self.choose(tapped, effect='untap'))
        self.assertEqual((read(s)['tapped'], s['pool']), (False, []))
        c = self.position('Aphetto Alchemist', body('tap', 'Sol Ring', tapped=True))
        self.assertFalse(read(self.resolve(self.choose(c, target='tap')), 'tap')['tapped'])
        d = self.position('Eldrazi Displacer', body('t', 'Young Wolf'), stock=3)
        t = read(self.resolve(self.choose(d, object='x', target='t')), 't')
        self.assertEqual((t['zone'], t['generation'], t['tapped']), ('battlefield', 2, True))
