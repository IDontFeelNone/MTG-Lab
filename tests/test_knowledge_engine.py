"""Independent small-domain oracles for the conditional mechanical slice.

Projections are hypotheses. These tests derive procedural expectations and
do not establish the origin or correctness of any actual Card description.
"""
from copy import deepcopy
from itertools import permutations, product
import unittest

from research_knowledge import cards, engine, state


def obj(key, name, **kwargs):
    return dict(id=key, card=name, **kwargs)


def lot(key='seed', kind='C', n=1, **kw):
    return dict(id=key, kind=kind, amount=n, **kw)


def projection(*abilities, creature=False):
    return dict(types=['creature'] if creature else ['artifact'], abilities=list(abilities), toughness=2)


class Mechanics(unittest.TestCase):
    def setUp(self):
        self.cards = cards.descriptors()

    def start(self, *items, **kw):
        return engine.initial(dict(objects=list(items), **kw), self.cards)

    def rows(self, source, **kw):
        rows, gaps = engine.edges(source, self.cards)
        self.assertEqual(gaps, [])
        return [(a, s) for a, s in rows if all(a.get(k) == v for k, v in kw.items())]

    def one(self, source, **kw):
        r = self.rows(source, **kw)
        self.assertEqual(len(r), 1)
        return r[0][1]

    def settle(self, source, **kw):
        s = self.one(self.one(source, op='pass'), op='pass')
        self.assertEqual(s['priority'], 'resolution')
        return self.one(s, op='resolve', **kw)

    def test_control_duration_matrix(self):
        # Independent truth table. Cost polarity, control history and haste.
        for tap_cost, ready, creature, intrinsic, aura, tapped in product([False, True], repeat=6):
            with self.subTest(flags=(tap_cost, ready, creature, intrinsic, aura, tapped)):
                cost = {'tap': True} if tap_cost else {'untap': True}
                self.cards['Unit'] = dict(projection(dict(op='mana', kinds='W', **cost),
                                                     creature=creature), haste=intrinsic)
                items = [obj('x', 'Unit', ready=ready, tapped=tapped)]
                if aura:
                    items.append(obj('grant', 'Fervor'))
                s = self.start(*items)
                expected = (tapped != tap_cost) and (not creature or ready or intrinsic or aura)
                r = self.rows(s)
                self.assertEqual(len(r), int(expected))
                if expected:
                    self.assertEqual(state.get(r[0][1], 'x')['tapped'], tap_cost)
        s = self.start(obj('x', 'Llanowar Elves', ready=False), obj('g', 'Fervor', controller='B'))
        self.assertEqual(self.rows(s), [])
        s = self.start(obj('x', 'Llanowar Elves', owner='B'), obj('y', 'Sol Ring', controller='B'))
        self.assertEqual([a['object'] for a, _ in self.rows(s)], ['x'])

    def test_independent_payment_matrix(self):
        # Fill two different, unit-capacity slots from distinct eligible sources.
        # Includes a colored vs generic branch and a true colorless requirement.
        count = 0
        for price, need in [(['1', 'C'], ('C',)), (['U/R', '1'], ('U', 'R'))]:
            self.cards['Unit'] = projection(dict(op='draw', tap=True, cost=price))
            for kinds in product('CUR', repeat=3):
                for masks in product([False, True], repeat=3):
                    pool = [lot(str(i), k, uses=[] if masks[i] else ['spend'])
                            for i, k in enumerate(kinds)]
                    expected = {(str(i), str(j)) for i, j in permutations(range(3), 2)
                                if masks[i] and masks[j] and kinds[i] in need}
                    for rows in (pool, pool[::-1]):
                        got = self.rows(self.start(obj('x', 'Unit'), pool=rows))
                        self.assertEqual(len(got), len(expected))
                        actual = set()
                        for a, child in got:
                            exact, generic = a['assignments']
                            actual.add((exact['lot'], generic['lot']))
                            self.assertEqual({x['id'] for x in child['pool']},
                                             {'0', '1', '2'} - set(a['payment']))
                        self.assertEqual(actual, expected)
                    count += 1
        self.assertEqual(count, 432)
        q = self.start(obj('x', 'Unit'), pool=[lot('u', 'U', 2)])
        a, child = self.rows(q)[0]
        self.assertEqual((a['payment'], child['pool']), ({'u': 2}, []))
        self.assertEqual(self.rows(self.start(obj('x', 'Unit'), pool=[lot('u', 'U')])), [])

    def test_provenance_and_paid_production(self):
        s = self.start(obj('mill', 'Cabal Coffers'), obj('bog', 'Swamp', tapped=True),
                       obj('bog2', 'Swamp', controller='B'), obj('gone', 'Swamp', zone='graveyard'))
        self.assertFalse(self.rows(s, object='mill'))
        s = self.start(obj('mill', 'Cabal Coffers'), obj('bog', 'Swamp'),
                       obj('bog2', 'Swamp', controller='B'), obj('gone', 'Swamp', zone='graveyard'),
                       pool=[lot('p', 'U', 2)], sink=1)
        c = self.one(s, object='mill')
        self.assertEqual(c['stack'], [])
        self.assertEqual(c['priority'], 'A')
        self.assertEqual(len(c['pool']), 1)
        unit, = c['pool']
        self.assertEqual((unit['kind'], unit['amount'], unit['source']), ('B', 1, 'mill'))
        d = self.one(c, op='spend')
        self.assertFalse(d['pool'])
        self.assertEqual(len(self.rows(d, object='mill')), 0)
        self.cards['Restricted'] = projection(dict(op='mana', kinds='B', uses=['draw']))
        r = self.one(self.start(obj('x', 'Restricted'), sink=1))
        self.assertFalse(self.rows(r, op='spend'))

    def test_palette_known_relevant_and_unreachable(self):
        x = obj('x', 'Command Tower')
        s = self.start(x, obj('y', 'Swamp'))
        rows, gaps = engine.edges(s, self.cards)
        self.assertEqual(gaps, ['NEED_PALETTE'])
        self.assertEqual([a['kind'] for a, _ in rows], ['B'])
        self.assertFalse(self.rows(self.start(x, palette={'A': []})))
        self.assertEqual({a['kind'] for a, _ in self.rows(self.start(x, palette={'A': ['U', 'R']}))},
                         {'U', 'R'})
        self.assertFalse(self.rows(self.start(dict(x, tapped=True))))
        self.cards['Locked'] = projection(dict(op='mana', kinds='palette', cost=['C']))
        self.assertFalse(self.rows(self.start(obj('x', 'Locked'))))

    def test_payment_denial_is_atomic(self):
        self.cards['Unit'] = projection(dict(op='draw', sacrifice='another', tap=True,
                                             life=2, cost=['1', 'B']), creature=True)
        items = [obj('a', 'Unit'), obj('v', 'Doomed Traveler')]
        for life, money, ctrl in product([1, 3], [1, 2], ['A', 'B']):
            s = self.start(items[0], dict(items[1], controller=ctrl), life={'A': life},
                           pool=[lot('b', 'B', money)])
            original = deepcopy(s)
            rows = self.rows(s)
            self.assertEqual(s, original)
            self.assertEqual(len(rows), int(life == 3 and money == 2 and ctrl == 'A'))
            if rows:
                a, c = rows[0]
                self.assertEqual(a['sacrifice'], 'v')
                self.assertEqual((c['life']['A'], c['pool'], c['drawn']['A']), (1, [], 0))
                self.assertTrue(state.get(c, 'a')['tapped'])
                self.assertEqual([x['effect'] for x in c['stack']], ['draw', 'token'])
        self.assertFalse(self.rows(self.start(items[0], pool=[lot('b', 'B', 2)])))

    def test_life_payment_and_terminal_checks(self):
        for who in ('Mana Confluence', 'Tarnished Citadel', 'City of Brass'):
            start = self.start(obj('land', who), life={'A': 1})
            c = self.one(start, kind='W')
            self.assertEqual(len(c['pool']), 1)
            if who == 'City of Brass':
                self.assertIsNone(c['terminal'])
                self.assertEqual(c['life']['A'], 1)
                c = self.settle(c)
            self.assertEqual(c['terminal'], 'LIFE_ZERO')
            self.assertEqual(self.rows(c), [])
        self.assertFalse(self.rows(self.start(obj('x', 'Sol Ring'), priority='B')))

    def test_window_pass_response_and_expiry(self):
        s = self.start(obj('p', 'Rishadan Port'), obj('t', 'Snow-Covered Wastes', controller='B'),
                       pool=[lot()], expire=True)
        c = self.one(s, object='p', target='t')
        self.assertEqual((c['pool'], c['priority'], len(c['stack'])), ([], 'A', 1))
        self.assertFalse(state.get(c, 't')['tapped'])
        self.assertFalse(self.rows(c, object='t'))
        d = self.one(c, op='pass')
        self.assertEqual((d['priority'], d['passes']), ('B', 1))
        b = self.one(d, object='t')
        self.assertEqual((b['priority'], b['passes']), ('B', 0))
        self.assertFalse(self.rows(b, op='resolve'))
        self.assertEqual(b['pool'][0]['player'], 'B')
        # Already tapped on resolution. No extra tap and no confiscation.
        pair = self.one(self.one(b, op='pass'), op='pass')
        [(a, r)] = self.rows(pair)
        self.assertEqual([x['event'] for x in a['events']], ['resolve'])
        self.assertEqual((r['priority'], len(r['pool'])), ('A', 1))
        self.assertFalse(self.rows(r, op='spend'))
        end = self.one(self.one(self.one(r, op='pass'), op='pass'), op='expire')
        self.assertEqual((end['pool'], end['terminal']), ([], 'STEP_ENDED'))

    def test_response_target_lost_costs_committed(self):
        s = self.start(obj('p', 'Rishadan Port'), obj('t', 'Tree of Tales', controller='B'),
                       obj('o', 'Krark-Clan Ironworks', controller='B'), pool=[lot()])
        c = self.one(s, target='t')
        b = self.one(self.one(c, op='pass'), object='o', sacrifice='t')
        r = self.settle(b, outcome='failed_target')
        self.assertTrue(state.get(r, 'p')['tapped'])
        self.assertEqual(state.get(r, 't')['zone'], 'graveyard')
        self.assertEqual([(x['player'], x['amount']) for x in r['pool']], [('B', 2)])

    def test_blink_discontinuity_and_entry(self):
        s = self.start(obj('d', 'Eldrazi Displacer'), obj('v', 'Elvish Visionary', owner='B'),
                       obj('a', 'Prodigal Sorcerer'), pool=[lot(n=3)])
        c = self.one(s, object='a', target='v')
        self.assertFalse(self.rows(c, object='d', target='d'))
        b = self.settle(self.one(c, object='d', target='v'), effect='blink')
        o = state.get(b, 'v')
        self.assertEqual((o['generation'], o['controller'], o['ready'], o['tapped']), (2, 'B', False, True))
        self.assertEqual(b['stack'][-1]['effect'], 'draw')
        r = self.settle(self.settle(b, effect='draw'), outcome='failed_target')
        self.assertEqual((r['drawn'], state.get(r, 'v')['damage']), (dict(A=0, B=1), 0))
        token = self.start(obj('d', 'Eldrazi Displacer'), obj('t', '#creature'), pool=[lot(n=3)])
        end = self.settle(self.one(token, object='d', target='t'))
        self.assertEqual(state.get(end, 't')['zone'], 'ceased')

    def test_trigger_order_and_lki(self):
        for labels in (('x', 'y', 'z'), ('z', 'y', 'x')):
            objects = [obj(k, 'Zulaport Cutthroat') for k in labels[:2]]
            objects.extend([obj(labels[-1], 'Falkenrath Noble', controller='B'),
                            obj('mill', "Ashnod's Altar")])
            rows = self.rows(self.start(*objects), object='mill', sacrifice=labels[0])
            # Two A listeners can be ordered either way. B's targeted
            # trigger has two choices and is always highest on the stack.
            self.assertEqual(len(rows), 4)
            expected = {(pair, who) for pair in permutations(labels[:2]) for who in 'AB'}
            got = set()
            for a, c in rows:
                stack = c['stack']
                self.assertEqual(stack[-1]['player'], 'B')
                self.assertEqual(len({x['cause'] for x in stack}), 1)
                self.assertEqual((len(c['pool']), c['life']['B']), (1, 20))
                got.add((tuple(e['object'] for e in stack[:2]), stack[-1]['target']))
            self.assertEqual(got, expected)

    def test_token_replacement_and_follow_up(self):
        start = self.start(obj('m', "Ashnod's Altar"), obj('v', 'Doomed Traveler'),
                           obj('g', 'Soul Warden'), obj('f', 'Parallel Lives'))
        c = self.one(start, sacrifice='v')
        self.assertEqual(sum(o['token'] for o in c['objects']), 0)
        pair = self.one(self.one(c, op='pass'), op='pass')
        ordered = self.rows(pair)
        self.assertEqual(len(ordered), 2)
        a, first = ordered[0]
        tokens = [o['id'] for o in first['objects'] if o['token']]
        self.assertEqual((len(tokens), len(set(tokens)), len(first['stack'])), (2, 2, 2))
        r = self.one(first, sacrifice=tokens[0])
        self.assertEqual(state.get(r, tokens[0])['zone'], 'ceased')
        self.assertEqual(sum(x['amount'] for x in r['pool']), 4)
        self.assertEqual(self.settle(self.settle(r))['life']['A'], 22)
        # No aliasing between transaction alternatives or their parents.
        first['objects'][0]['tapped'] = True
        self.assertFalse(ordered[1][1]['objects'][0]['tapped'])
        self.assertFalse(c['objects'][0]['tapped'])

    def test_treasure_and_non_token_filter(self):
        s = self.start(obj('m', "Ashnod's Altar"), obj('v', '#creature'),
                       obj('p', 'Pitiless Plunderer'), obj('r', 'Midnight Reaper'))
        c = self.one(s, sacrifice='v')
        self.assertEqual([x['effect'] for x in c['stack']], ['treasure'])
        self.assertFalse(self.rows(c, kind='U'))
        r = self.settle(c)
        t, = [o for o in r['objects'] if o['card'] == '#treasure']
        choices = self.rows(r, object=t['id'])
        self.assertEqual({a['kind'] for a, _ in choices}, set('WUBRG'))
        for a, child in choices:
            self.assertEqual(state.get(child, t['id'])['zone'], 'ceased')
            self.assertEqual(len(child['stack']), 0)
        other = self.one(s, sacrifice='p')
        self.assertEqual([x['effect'] for x in other['stack']], ['draw'])
        self.assertEqual(self.settle(other)['life']['A'], 19)

    def test_counter_eligibility_and_repeat_exit(self):
        for name, sign in [('Young Wolf', 1), ('Safehold Elite', -1)]:
            s = self.start(obj('o', "Ashnod's Altar"), obj('v', name))
            revived = self.settle(self.one(s, sacrifice='v'))
            v = state.get(revived, 'v')
            self.assertEqual((v['generation'], v['ready'], v['counters']), (2, False, sign))
            final = self.one(revived, sacrifice='v')
            self.assertEqual((state.get(final, 'v')['zone'], len(final['stack'])), ('graveyard', 0))
            if sign < 0:
                opposite = self.start(obj('o', "Ashnod's Altar"), obj('v', name, counters=1))
                self.assertEqual(len(self.one(opposite, sacrifice='v')['stack']), 1)

    def test_skeleton_stale_return(self):
        s = self.start(obj('x', 'Reassembling Skeleton', zone='graveyard'),
                       pool=[lot('x1', 'B', 4)])
        c = self.one(self.one(s, object='x'), object='x')
        r = self.settle(c, outcome='resolved')
        x = state.get(r, 'x')
        self.assertEqual((x['zone'], x['ready'], x['tapped'], x['generation']),
                         ('battlefield', False, True, 1))
        self.assertEqual(self.settle(r, outcome='stale_source')['pool'], [])

    def test_doomed_revival_and_first_entry(self):
        s = self.start(obj('n', 'Doomed Necromancer'), obj('t', 'Wall of Omens', zone='graveyard'),
                       obj('v', 'Young Wolf', controller='B', zone='graveyard'),
                       pool=[lot('b', 'B')])
        rows = self.rows(s)
        self.assertEqual([a['target'] for a, _ in rows], ['t'])
        after = rows[0][1]
        self.assertEqual(state.get(after, 'n')['zone'], 'graveyard')
        self.assertEqual(self.settle(self.settle(after))['drawn']['A'], 1)

    def test_yawgmoth_counter_draw_and_failed_target(self):
        s = self.start(obj('y', 'Yawgmoth, Thran Physician'), obj('v', '#creature'),
                       obj('z', 'Young Wolf', counters=1))
        self.assertFalse(self.rows(s, sacrifice='y'))
        no = self.one(s, object='y', sacrifice='v', target=None)
        self.assertEqual(self.settle(no)['drawn']['A'], 1)
        bad = self.one(s, object='y', sacrifice='v', target='v')
        r = self.settle(bad, outcome='failed_target')
        self.assertEqual((r['drawn']['A'], r['life']['A']), (0, 19))
        c = self.settle(self.one(s, object='y', sacrifice='v', target='z'))
        self.assertEqual((state.get(c, 'z')['counters'], c['drawn']['A']), (0, 1))
        self.assertEqual(len(self.one(c, sacrifice='z', target=None)['stack']), 2)

    def test_checkpoint_chain_and_last_known_amount(self):
        self.cards['Leader'] = projection(dict(op='pump'), creature=True)
        self.cards['Spring'] = projection(dict(op='gain', amount='toughness', sacrifice='creature'))
        s = self.start(obj('m', 'Spring'), obj('x', 'Leader'),
                       obj('c', 'Elvish Mystic', damage=1), obj('d', 'Doomed Traveler', damage=1))
        c = self.one(s, sacrifice='x')
        self.assertEqual([state.get(c, key)['zone'] for key in ('x', 'c', 'd')], ['graveyard']*3)
        self.assertEqual(c['stack'][-1]['effect'], 'token')
        self.assertEqual(self.settle(self.settle(c))['life']['A'], 22)
        n = self.one(s, sacrifice='c')
        self.assertEqual(self.settle(n)['life']['A'], 22)

    def test_partial_draw_and_end(self):
        s = self.start(obj('m', 'Hedron Archive'), pool=[lot(n=2)], library={'A': 1})
        c = self.settle(self.one(s, effect='draw'))
        self.assertEqual((c['drawn']['A'], c['library']['A'], c['terminal']),
                         (1, 0, 'EMPTY_LIBRARY_DRAW'))

    def test_unknown_siblings_and_global_cut(self):
        x = obj('x', 'Prodigal Sorcerer')
        s = self.start(x, obj('y', 'Elvish Mystic', eligible=None, ready=None))
        r, gaps = engine.edges(s, self.cards)
        self.assertEqual(gaps, ['CONTROL_DURATION', 'TARGET_ELIGIBILITY'])
        self.assertEqual({a['target'] for a, _ in r}, {'A', 'B', 'x'})
        b = self.start(obj('ring', 'Sol Ring'), obj('island', 'Island'),
                       pool=[lot(n=999999)])
        r, gaps = engine.edges(b, self.cards)
        self.assertEqual((gaps, [a['object'] for a, _ in r]), (['QUANTITY_LIMIT'], ['island']))
        c = self.start(obj('m', "Ashnod's Altar"), obj('x', '#creature'),
                       *[obj(f'w{i}', 'Blood Artist') for i in range(5)])
        rows, gaps = engine.edges(c, self.cards)
        self.assertEqual(gaps, ['EDGE_COUNT_LIMIT'])
        self.assertEqual(len(rows), engine.MAX_EDGES)

    def test_scope_and_input_limits(self):
        o = obj('o', 'Forest')
        for args in (dict(objects=[o, o]), dict(objects=[dict(o, tapped=1)]),
                     dict(objects=[o], stack=[]), dict(objects=[o], palette={'A': ['C']}),
                     dict(objects=[o], pool=[lot(n=10**6), lot('other')]),
                     dict(objects=[o], pool=[lot(uses=['unknown'])]),
                     dict(objects=[o], gameplay=True), dict(objects=[o], sink=True)):
            with self.assertRaises(ValueError):
                engine.initial(args, self.cards)

    def test_external_tap_vs_activated_loss(self):
        for name, pending in [('City of Brass', 1), ('Tarnished Citadel', 0)]:
            s = self.start(obj('p', 'Rishadan Port'), obj('t', name, controller='B'), pool=[lot()])
            c = self.settle(self.one(s, target='t'))
            self.assertEqual((c['life']['B'], len(c['stack'])), (20, pending))
            if pending:
                self.assertEqual(self.settle(c)['life']['B'], 19)
        s = self.start(obj('p', 'Rishadan Port'), obj('t', 'City of Brass', tapped=True),
                       pool=[lot()])
        c = self.settle(self.one(s, target='t'))
        self.assertEqual(c['stack'], [])

    def test_type_unions_and_no_priority(self):
        s = self.start(obj('w', 'Wastes'), obj('z', 'Ornithopter of Paradise'),
                       obj('f', 'Fervor'), obj('p', 'Icy Manipulator'),
                       obj('u', 'Aphetto Alchemist'), pool=[lot()])
        taps = [a['target'] for a, _ in self.rows(s, effect='tap')]
        untaps = [a['target'] for a, _ in self.rows(s, effect='untap')]
        self.assertEqual(sorted(taps), ['p', 'u', 'w', 'z'])
        self.assertEqual(sorted(untaps), ['p', 'u', 'z'])
        self.assertEqual(engine.edges(self.start(obj('p', 'Sol Ring'), priority=None), self.cards),
                         ([], ['PRIORITY']))

    def test_damage_state_and_simultaneous_departures(self):
        # Both sources watch the same last-known simultaneous death batch,
        # including the death of the other listener even though both leave.
        self.cards['Banner'] = projection(dict(op='pump'))
        s = self.start(obj('m', 'Krark-Clan Ironworks'), obj('b', 'Banner'),
                       obj('s', 'Zulaport Cutthroat', damage=1), obj('t', 'Zulaport Cutthroat', damage=1))
        siblings = self.rows(s, sacrifice='b')
        self.assertEqual(len(siblings), 24)
        a, c = siblings[0]
        self.assertEqual(len({e['batch'] for e in a['events'] if e['event'] == 'death'}), 1)
        self.assertEqual(len({e['cause'] for e in c['stack']}), 2)
        for _ in range(4):
            c = self.settle(c)
        self.assertEqual(c['life'], dict(A=24, B=16))
        s = self.start(obj('q', 'Prodigal Pyromancer'), obj('y', 'Elvish Mystic'),
                       obj('z', 'Zulaport Cutthroat'))
        dead = self.settle(self.one(s, target='y'))
        self.assertEqual(state.get(dead, 'y')['zone'], 'graveyard')
        self.assertEqual(self.settle(dead)['life'], dict(A=21, B=19))
        player = self.settle(self.one(s, target='B'))
        self.assertEqual((player['life']['B'], player['stack']), (19, []))

    def test_death_draw_order_and_sacrifice_does_not_require_ready(self):
        s = self.start(obj('r', 'Midnight Reaper'), obj('v', 'Viscera Seer', ready=False),
                       life={'A': 1})
        c = self.one(s, sacrifice='v')
        self.assertEqual([e['effect'] for e in c['stack']], ['scry', 'draw'])
        d = self.one(self.one(c, op='pass'), op='pass')
        [(a, final)] = self.rows(d)
        self.assertEqual([e['event'] for e in a['events']], ['life', 'draw', 'resolve'])
        self.assertEqual((final['drawn']['A'], final['terminal']), (1, 'LIFE_ZERO'))
        self.assertFalse(self.rows(final))

    def test_control_and_all_player_population_predicates(self):
        items = [obj('l', 'Llanowar Elves', owner='B'),
                 obj('m', 'Elvish Mystic', controller='B'), obj('x', 'Forest'),
                 obj('i', 'Island'), obj('d', 'Seat of the Synod')]
        for name, expected in [('Priest of Titania', 3), ("Gaea's Cradle", 1),
                               ('Tolarian Academy', 1)]:
            s = self.start(*items, obj('test', name))
            result = self.one(s, object='test')
            self.assertEqual(result['pool'][0]['amount'], expected)

    def test_incarnation_does_not_transfer_counter(self):
        s = self.start(obj('a', 'Carrion Feeder'), obj('v', '#creature'),
                       obj('d', 'Eldrazi Displacer'), pool=[lot(n=3)])
        c = self.one(s, sacrifice='v')
        plain = self.settle(c)
        self.assertEqual(state.get(plain, 'a')['counters'], 1)
        reset = self.settle(self.settle(self.one(c, target='a', effect='blink')))
        self.assertEqual(state.get(reset, 'a')['counters'], 0)
        self.assertEqual(state.get(reset, 'a')['generation'], 2)
        self.assertEqual(state.get(self.settle(self.one(s, sacrifice='a')), 'a')['zone'],
                         'graveyard')

    def test_unknown_watchers_and_candidate_isolation(self):
        self.cards['Watch'] = projection(dict(op='damage', on='self_death', target='creature'),
                                         creature=True)
        s = self.start(obj('m', "Ashnod's Altar"), obj('x', 'Watch'),
                       obj('u', '#creature', eligible=None))
        rows, gaps = engine.edges(s, self.cards)
        self.assertEqual(gaps, ['TRIGGER_TARGET_ELIGIBILITY'])
        self.assertEqual([a['sacrifice'] for a, _ in rows], ['u'])
        # One unknown target coexists with a known eligible sibling.
        s = self.start(obj('m', "Ashnod's Altar"), obj('x', 'Watch'),
                       obj('u', '#creature', eligible=None), obj('v', '#creature'))
        rows, gaps = engine.edges(s, self.cards)
        self.assertEqual(gaps, ['TRIGGER_TARGET_ELIGIBILITY'])
        self.assertEqual([c['stack'][0]['target'] for a, c in rows if a['sacrifice'] == 'x'],
                         ['v'])
