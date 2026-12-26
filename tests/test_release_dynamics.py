"""Hand-derived behavioral controls. IDs D001 onward in RELEASE_DYNAMICS.md.

The small instruments isolate distinctions that cannot be asserted from a
single projected Card. The separate questions panel uses named subjects.
"""
from copy import deepcopy
from itertools import permutations, product
from unittest import TestCase

from card_intelligence.state_mana.model import Invalid
from research_knowledge import cards, engine
from research_knowledge.state import get
from release_intelligence import dynamics as d


def obj(key, name=None, **facts):
    return dict(id=key, card=name or key, **facts)


def prop(*abilities, types='artifact', **fields):
    return dict(types=types.split(), abilities=[dict(op=a) if type(a) is str else a
                                               for a in abilities], **fields)


def creature(*abilities, **facts):
    return prop(*abilities, types='creature', toughness=2, **facts)


def fund(n, uses=()):
    return dict(id='seed', kind='C', amount=n, uses=list(uses))


def listeners(*names):
    return prop(*(dict(op='scry', on=name) for name in names))


class Dynamics(TestCase):
    def setUp(self):
        self.defs = cards.descriptors()

    def start(self, *items, **extra):
        return d.initial(dict(objects=[obj(x) if type(x) is str else x for x in items],
                              **extra), self.defs)

    def rows(self, s, **fields):
        before = deepcopy(s)
        rows, gaps = d.edges(s, self.defs)
        self.assertEqual(before, s)
        self.assertFalse(gaps)
        return [(a, t) for a, t in rows if all(a.get(k) == v for k, v in fields.items())]

    def one(self, s, **filters):
        rows = self.rows(s, **filters)
        self.assertEqual(len(rows), 1, filters)
        return rows[0][1]

    def passed(self, s):
        return self.one(self.one(s, op='pass'), op='pass')

    def settle(self, s):
        return self.one(self.passed(s), op='resolve')

    def resolved(self, s, **fields):
        return self.settle(self.one(s, op='activate', **fields))

    def test_life_ownership_and_batches(self):
        # D001–008. A drain is two observations even with one affected player.
        self.defs.update(x=prop(dict(op='drain', amount=3, target='player')),
                         y=listeners('gain', 'loss', 'opponent_gain', 'opponent_loss'))
        for target, active in product('AB', repeat=2):
            s = self.start('x', 'y', obj('z', 'y', controller='B'), active=active)
            t = self.one(s, target=target)
            self.assertEqual(t['life'], {'A': 20, 'B': 20})
            rows = self.rows(self.passed(t))
            self.assertEqual(len(rows), 4)
            expected = {'y': {0, 1 if target == 'A' else 3}, 'z': {2, 3 if target == 'A' else 1}}
            for a, end in rows:
                self.assertEqual(end['life'], {'A': 20, 'B': 20} if target == 'A' else {'A': 23, 'B': 17})
                self.assertEqual([e['player'] for e in a['placed']], sorted('AABB', reverse=active == 'B'))
                for key in expected:
                    self.assertEqual({p['ability'] for p in end['stack'] if p['object'] == key}, expected[key])
                self.assertEqual([e['event_amount'] for e in end['stack']], [3] * 4)
                self.assertEqual({p['cause'] for p in end['stack']}, {e['id'] for e in a['events']
                                                                    if e['event'] == 'life'})

    def test_life_windows(self):
        # D009–016. Self leaves between life payment and immediate production.
        self.defs.update(x=creature(dict(op='mana', kinds='G', life=1, loss=3, sacrifice='self'),
                                    dict(op='gain', on='loss', amount='event')),
                         y=prop(dict(op='lose', on='loss', amount='event')))
        rows = self.rows(self.start('x', 'y'))
        self.assertEqual(len(rows), 6)
        for a, t in rows:
            self.assertEqual(t['life']['A'], 16)
            self.assertEqual([(l['kind'], l['amount']) for l in t['pool']], [('G', 1)])
            self.assertEqual(sorted((e['object'], e['event_amount']) for e in a['placed']),
                             [('x', 1), ('y', 1), ('y', 3)])
        s = next(t for a, t in rows if a['placed'][-1]['object'] == 'x')
        self.assertEqual(get(s, 'x')['zone'], 'graveyard')
        self.assertEqual(self.settle(s)['life']['A'], 17)
        s = next(t for a, t in rows if a['placed'][-1]['event_amount'] == 3)
        self.assertEqual(self.settle(s)['life']['B'], 17)
        t = self.one(self.start('x', 'y', life={'A': 4}))
        self.assertEqual((t['priority'], t['stack']), ('closed', []))
        self.assertEqual(self.rows(t), [])

    def test_life_replacement_orders(self):
        # D017–024. Independent reference enumerates distinct operator words.
        self.defs.update(x=prop(dict(op='gain', amount=2)), a=prop('extra_life'),
                         b=prop('double_life'), y=prop(dict(op='lose', on='gain', amount='event')))
        for extra, double in product(range(3), repeat=2):
            subjects = [obj('p' + str(i), 'a') for i in range(extra)]
            subjects += [obj('m' + str(i), 'b') for i in range(double)]
            s = self.start('x', 'y', obj('foe', 'a', controller='B'), *subjects)
            pending = self.one(s)
            rows = self.rows(self.passed(pending))
            expected = {}
            for word in set(permutations(['add'] * extra + ['double'] * double)):
                amount = 2
                for op in word:
                    amount = amount + 1 if op == 'add' else amount * 2
                expected[word] = amount
            observed = {}
            for action, t in rows:
                events = action['events']
                word = tuple(events[0].get('order', []))
                observed[word] = t['life']['A'] - 20
                self.assertEqual(t['stack'][-1]['event_amount'], expected[word])
                self.assertEqual(self.settle(t)['life']['B'], 20 - expected[word])
            self.assertEqual(len(rows), len(expected))
            self.assertEqual(observed, expected)

    def test_replacement_races(self):
        # D025–031. Removing the amplifier matters before gain, never after it.
        self.defs.update(x=prop('gain'), y=prop('double_life'), z=prop(dict(op='destroy', target='artifact')),
                         w=prop(dict(op='lose', on='gain', amount='event')))
        s = self.one(self.start('x', 'y', 'z', 'w'), object='x')
        plain = self.settle(self.resolved(s, target='y'))
        self.assertEqual(plain['life']['A'], 21)
        amplified = self.settle(s)
        self.assertEqual(amplified['life']['A'], 22)
        t = self.resolved(amplified, target='y')
        self.assertEqual(self.settle(t)['life'], dict(A=22, B=18))
        t = self.resolved(amplified, target='w')
        self.assertEqual(self.settle(t)['life']['B'], 18)
        self.defs['x'] = prop(dict(op='gain', amount=499990))
        self.defs['a'] = prop('extra_life')
        s = self.start('x', 'y', 'a', life={'A': 19})
        rows, gaps = d.edges(self.passed(self.one(s)), self.defs)
        self.assertEqual(gaps, ['QUANTITY_LIMIT'])
        self.assertEqual([t['life']['A'] for _, t in rows], [1000000])
        self.assertEqual(rows[0][0]['events'][0]['order'], ['double', 'add'])

    def test_draws(self):
        # D032–039. Causes and ordinals distinguish two draws from the same effect.
        self.defs.update(x=prop(dict(op='draw', amount=2)), y=listeners('draw', 'opponent_draw'))
        s = self.start('x', 'y', obj('z', 'y', controller='B'), library={'A': 2})
        rows = self.rows(self.passed(self.one(s)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(len({str(a) for a, _ in rows}), 4)
        for a, t in rows:
            self.assertEqual(t['drawn'], dict(A=2, B=0))
            self.assertEqual(t['library']['A'], 0)
            self.assertIsNone(t['terminal'])
            self.assertEqual([p['ability'] for p in a['placed']], [0, 0, 1, 1])
            self.assertEqual({p['draw_index'] for p in a['placed']}, {0, 1})
            self.assertEqual({p['cause'] for p in a['placed']}, {a['events'][0]['id']})
            self.assertEqual(self.settle(t)['scry'], dict(A=0, B=1))

    def test_mill(self):
        # D040–047. Library depletion by mill is neither a draw nor a draw failure.
        self.defs.update(x=prop(dict(op='mill', amount=4, self=False)), y=listeners('opponent_draw', 'draw'),
                         z=prop('draw', dict(op='mill', amount=3)))
        s = self.start('x', 'y', 'z', library={'A': 2, 'B': 3})
        t = self.resolved(s, object='x')
        self.assertEqual(t['milled'], dict(A=0, B=3))
        self.assertEqual(t['library'], dict(A=2, B=0))
        self.assertEqual(t['drawn'], dict(A=0, B=0))
        self.assertEqual(t['stack'], [])
        t = self.resolved(t, object='x')
        self.assertEqual(t['milled']['B'], 3)
        t = self.resolved(t, object='z', effect='mill')
        self.assertEqual(t['milled']['A'], 2)
        self.assertIsNone(t['terminal'])
        t = self.resolved(t, object='z', effect='draw')
        self.assertEqual((t['terminal'], t['stack']), ('EMPTY_LIBRARY_DRAW', []))

    def test_draw_races(self):
        # D048–054. Depletion while pending, succession, and two limits.
        self.defs.update(x=prop(dict(op='draw', amount=2)), y=listeners('draw'), z=prop('mill'))
        s = self.one(self.start('x', 'y', 'z', library={'A': 2}), object='x')
        t = self.settle(self.resolved(s, object='z'))
        self.assertEqual(t['drawn']['A'], 1)
        self.assertEqual(t['milled']['A'], 1)
        self.assertEqual((t['terminal'], t['stack']), ('EMPTY_LIBRARY_DRAW', []))
        self.defs['y'] = prop(dict(op='draw', on='draw'))
        t = self.resolved(self.start('z', 'y', obj('a', '#clue'), pool=[fund(2)], library={'A': 2}),
                          object='a')
        self.assertEqual(len(t['stack']), 1)
        self.assertEqual(self.settle(t)['drawn']['A'], 2)
        self.assertEqual(self.settle(self.settle(t))['terminal'], 'EMPTY_LIBRARY_DRAW')
        self.defs['x'] = prop(dict(op='draw', amount=9))
        rows, gaps = d.edges(self.passed(self.one(self.start('x', 'y'))), self.defs)
        self.assertEqual((rows, gaps), ([], ['TRIGGER_LIMIT']))
        self.defs['x'] = prop(dict(op='draw', amount=6))
        rows, gaps = d.edges(self.passed(self.one(self.start('x', 'y'))), self.defs)
        self.assertEqual((len(rows), gaps), (256, ['EDGE_COUNT_LIMIT']))

    def test_token_conversion(self):
        # D055–063. The artifact tokens have three different conversion contracts.
        self.defs['x'] = prop('food', 'clue', 'treasure')
        for op in ('food', 'clue', 'treasure'):
            s = self.resolved(self.start('x', pool=[fund(2)]), effect=op)
            token, = [o for o in s['objects'] if o['token']]
            self.assertEqual((token['card'], token['controller']), ('#' + op, 'A'))
            rows = self.rows(s, object=token['id'])
            self.assertEqual(len(rows), 5 if op == 'treasure' else 1)
            if op == 'treasure':
                self.assertEqual({a['kind'] for a, _ in rows}, set('WUBRG'))
                self.assertTrue(all(t['pool'][-1]['source'] == token['id'] for _, t in rows))
            else:
                a, child = rows[0]
                self.assertEqual(a['payment'], {'seed': 2})
                self.assertEqual(any(e['event'] == 'tap' for e in a['events']), op == 'food')
                self.assertEqual(get(child, token['id'])['zone'], 'ceased')
                self.assertFalse(self.rows(child, object=token['id']))
                end = self.settle(child)
                self.assertEqual((end['life']['A'], end['drawn']['A']),
                                 (23, 0) if op == 'food' else (20, 1))
        for name in ('#food', '#clue'):
            self.assertFalse(self.rows(self.start(obj('a', name), pool=[fund(1)])))
            rows = self.rows(self.start(obj('a', name, tapped=True), pool=[fund(2)]))
            self.assertEqual(len(rows), int(name == '#clue'))

    def test_sacrifice_selectors(self):
        # D064–072. Token marker and subtype are independent facts.
        self.defs.update(f=prop(types='artifact food'), g=prop(types='artifact land'))
        items = ['x', 'f', 'g', obj('u', '#food'), obj('c', '#clue'), obj('t', '#treasure'),
                 obj('o', '#food', controller='B'), obj('v', 'f', zone='graveyard')]
        choices = {'food': 'fu', 'land': 'g', 'treasure': 't', 'clue': 'c',
                   'token': 'uct', 'permanent': 'xfguct'}
        for selector, candidates in choices.items():
            self.defs['x'] = prop(dict(op='draw', sacrifice=selector, life=1, cost=['1'], tap=True))
            s = self.start(*items, pool=[fund(1)])
            rows = self.rows(s, object='x')
            self.assertEqual({a['sacrifice'] for a, _ in rows}, set(candidates))
            self.assertEqual(len(rows), len(candidates))
            for a, t in rows:
                self.assertEqual((t['pool'], t['life']['A']), ([], 19))
                self.assertEqual(get(t, a['sacrifice'])['zone'],
                                 'ceased' if a['sacrifice'] in 'uct' else 'graveyard')
                self.assertLess([e['event'] for e in a['events']].index('tap'),
                                [e['event'] for e in a['events']].index('sacrifice'))
                self.assertEqual(self.settle(t)['drawn']['A'], 1)
            self.assertFalse(self.rows(self.start(*items), object='x'))
        self.defs['x'] = prop(dict(op='gain', sacrifice='food'))
        self.assertFalse(self.rows(self.start('x', obj('o', '#food', controller='B'))))

    def test_sacrifice_observers(self):
        # D073–082. Separate sacrifice and departure boundaries.
        self.defs.update(x=prop(dict(op='gain', sacrifice='food')),
                         y=listeners('artifact_sacrifice', 'food_sacrifice', 'token_sacrifice',
                                     'creature_sacrifice', 'artifact_death'),
                         z=listeners('any_sacrifice', 'artifact_sacrifice', 'artifact_death'),
                         u=prop(dict(op='scry', on='artifact_death'), types='artifact food'))
        rows = self.rows(self.start('x', obj('f', '#food'), 'y', obj('z', controller='B')))
        self.assertEqual(len(rows), 24)
        for action, t in rows:
            events = {e['event']: e['id'] for e in action['events']}
            self.assertNotIn('death', events)
            self.assertEqual(get(t, 'f')['zone'], 'ceased')
            self.assertEqual({e['ability'] for e in t['stack'] if e['object'] == 'y'}, {0, 1, 2, 4})
            self.assertEqual((t['stack'][-1]['object'], t['stack'][-1]['ability']), ('z', 0))
            self.assertEqual(t['stack'][0]['object'], 'x')
            for entry in action['placed']:
                self.assertEqual(entry['cause'], events['move' if entry['ability'] == 4 else 'sacrifice'])
        rows = self.rows(self.start('x', 'u', 'y'))
        self.assertEqual(len(rows), 24)
        for _, t in rows:
            self.assertEqual({e['ability'] for e in t['stack'] if e['object'] == 'y'}, {0, 1, 4})
            self.assertIn(('u', 0), [(e['object'], e['generation']) for e in t['stack']])

    def test_creature_death_filters(self):
        # D083–089. Four combinations distinguish token creatures and controller.
        self.defs.update(x=prop(dict(op='destroy', target='creature')),
                         y=listeners('own_token_death', 'opponent_death', 'artifact_death',
                                     'creature_sacrifice', 'own_nontoken_death'),
                         v=prop(types='artifact creature', toughness=1))
        for own, token in product((True, False), repeat=2):
            s = self.start('x', 'y', obj('v', token=token, controller='A' if own else 'B', owner='B'))
            rows = self.rows(self.passed(self.one(s)))
            self.assertEqual(len(rows), 2 if own else 1)
            for a, t in rows:
                expected = ({0, 2} if token else {2, 4}) if own else {1}
                self.assertEqual({p['ability'] for p in a['placed']}, expected)
                self.assertEqual(get(t, 'v')['zone'], 'ceased' if token else 'graveyard')
                self.assertEqual(get(t, 'v')['controller'], 'B')
        s = self.start(obj('a', "Ashnod's Altar"), 'y', obj('u', '#creature'))
        self.assertEqual({e['ability'] for e in self.rows(s)[0][1]['stack']}, {0, 3})
        self.assertEqual(len(self.rows(s)), 2)

    def test_entry_filters(self):
        # D090–098. A single object can satisfy distinct entry predicates.
        self.defs.update(x=prop('food', 'token', dict(op='token', token_card='v', tapped=True)),
                         v=prop(types='artifact land'),
                         y=listeners('artifact_enter', 'token_enter', 'own_enter', 'land_enter'))
        for i, expected in enumerate(({0, 1}, {1, 2}, {0, 1, 3})):
            s = self.start('x', 'y', obj('z', 'y', controller='B'))
            rows = self.rows(self.passed(self.one(s, ability=i)))
            self.assertEqual(len(rows), 6 if i == 2 else 2)
            for a, t in rows:
                self.assertEqual({p['object'] for p in a['placed']}, {'y'})
                self.assertEqual({p['ability'] for p in a['placed']}, expected)
                self.assertEqual(len({p['cause'] for p in a['placed']}), 1)
                self.assertEqual(t['objects'][-1]['tapped'], i == 2)
        s = self.start('x', 'y', obj('p', 'Parallel Lives'))
        rows = self.rows(self.passed(self.one(s, ability=0)))
        self.assertEqual(len(rows), 24)
        for a, t in rows:
            self.assertEqual(len({p['cause'] for p in a['placed']}), 2)
            self.assertEqual(len({e['batch'] for e in a['events'] if e['event'] == 'enter'}), 1)
            self.assertEqual(len([o for o in t['objects'] if o['card'] == '#food']), 2)

    def test_hand_movements(self):
        # D099–107. Returning to hand clears battlefield facts and misses death filters.
        self.defs.update(x=prop(dict(op='bounce', target='creature')),
                         y=listeners('death', 'artifact_death', 'sacrifice'),
                         v=prop(dict(op='mana', kinds='U'), types='artifact creature', toughness=1))
        s = self.start('x', 'y', obj('v', owner='B', counters=2, damage=1, tapped=True))
        t = self.resolved(s, target='v')
        v = get(t, 'v')
        self.assertEqual((v['owner'], v['controller'], v['zone']), ('B', 'B', 'hand'))
        self.assertEqual((v['generation'], v['counters'], v['damage']), (1, 0, 0))
        self.assertFalse(v['ready'] or v['tapped'])
        self.assertEqual(t['stack'], [])
        self.assertEqual(self.rows(t), [])
        t = self.resolved(self.start('x', 'y', obj('v', token=True)), target='v')
        self.assertEqual(get(t, 'v')['zone'], 'ceased')
        self.assertFalse(t['stack'])
        s = self.start('x', 'y', obj('v', eligible=None), obj('a', '#creature'))
        rows, gaps = d.edges(s, self.defs)
        self.assertEqual(gaps, ['TARGET_ELIGIBILITY'])
        self.assertEqual([a['target'] for a, _ in rows if a['object'] == 'x'], ['a'])

    def test_destroy_races(self):
        # D108–115. Invalidation never refunds a committed targeted cost.
        self.defs.update(x=prop(dict(op='destroy', target='artifact', cost=['2'], tap=True, loss=2)),
                         y=prop(dict(op='bounce', target='artifact')), z=listeners('artifact_death'))
        s = self.start('x', 'y', 'z', obj('v', 'Sol Ring'), pool=[fund(2, ['destroy'])])
        t = self.one(s, object='x', target='v')
        u = self.resolved(t, object='y', target='v')
        (action, end), = self.rows(self.passed(u))
        self.assertEqual(action['outcome'], 'failed_target')
        self.assertEqual(end['stack'], [])
        self.assertEqual(end['pool'], [])
        self.assertTrue(get(end, 'x')['tapped'])
        self.assertEqual(end['life']['A'], 20)
        end = self.settle(t)
        self.assertEqual((get(end, 'v')['zone'], end['life']['A']), ('graveyard', 18))
        self.assertEqual([p['object'] for p in end['stack']], ['z'])
        self.assertFalse(self.rows(self.start('x', 'y', pool=[fund(2, ['bounce'])]), object='x'))

    def test_regrow(self):
        # D116–123. Preserve graveyard binding through a competing resurrection.
        self.defs.update(x=prop(dict(op='regrow', target='creature')),
                         y=prop(dict(op='return_target', target='creature')),
                         z=prop(dict(op='regrow', on='artifact_sacrifice', target='artifact')))
        s = self.start('x', 'y', obj('a', 'Young Wolf', zone='graveyard'),
                       obj('b', 'Llanowar Elves', zone='graveyard', controller='B'),
                       obj('c', 'Sol Ring', zone='graveyard'), obj('d', 'Birds of Paradise'))
        self.assertEqual([a['target'] for a, _ in self.rows(s, object='x')], ['a'])
        pending = self.one(s, object='x')
        self.assertEqual(pending['stack'][-1]['effect'], 'regrow')
        self.assertEqual(get(self.settle(pending), 'a')['zone'], 'hand')
        raised = self.resolved(pending, object='y')
        (a, end), = self.rows(self.passed(raised))
        self.assertEqual(a['outcome'], 'failed_target')
        self.assertEqual(get(end, 'a')['zone'], 'battlefield')
        s = self.start('z', obj('m', 'Mind Stone'), pool=[fund(1)])
        t = self.one(s, sacrifice='m')
        self.assertEqual(t['stack'][-1]['target_generation'], 1)
        self.assertEqual(t['stack'][-1]['effect'], 'regrow')
        self.assertEqual(get(self.settle(t), 'm')['zone'], 'hand')

    def test_untap_all(self):
        # D124–131. Untap acts once on each changed controlled creature.
        self.defs.update(x=prop('untap_all'), y=creature(dict(op='draw', on='untap')),
                         z=creature(dict(op='mana', kinds='B', untap=True), dict(op='gain', on='untap')))
        s = self.start('x', obj('a', 'y', tapped=True, ready=False), 'y', obj('z', tapped=True),
                       obj('b', 'y', tapped=True, controller='B'), obj('c', 'Sol Ring', tapped=True))
        rows = self.rows(self.passed(self.one(s, object='x')))
        self.assertEqual(len(rows), 2)
        for a, t in rows:
            self.assertEqual({e['object'] for e in a['events'] if e['event'] == 'untap'}, {'a', 'z'})
            self.assertEqual({p['object'] for p in a['placed']}, {'a', 'z'})
            self.assertTrue(get(t, 'b')['tapped'] and get(t, 'c')['tapped'])
            self.assertFalse(get(t, 'a')['ready'])
            self.assertEqual(self.settle(self.settle(t))['drawn']['A'], 1)
        t = self.one(s, object='z')
        self.assertEqual([e['effect'] for e in t['stack']], ['gain'])
        self.assertEqual(self.settle(t)['life']['A'], 21)
        s = self.start('x', obj('y', tapped=None))
        self.assertEqual(d.edges(self.passed(self.one(s)), self.defs), ([], ['TAP_STATUS']))

    def test_positive_counter_replacements(self):
        # D132–140. Beneficiary is the permanent's controller.
        self.defs.update(x=prop(dict(op='counter', target='permanent', amount=2)),
                         a=prop('extra_counter'), b=prop('double_counters'),
                         y=creature(dict(op='gain', on='counter')))
        s = self.start('x', 'a', 'b', 'y', obj('z', 'y', controller='B'))
        rows = self.rows(self.passed(self.one(s, target='y')))
        self.assertEqual(sorted(get(t, 'y')['counters'] for _, t in rows), [5, 6])
        for a, t in rows:
            self.assertEqual(len(a['placed']), 1)
            self.assertEqual(a['placed'][0]['cause'], next(e['id'] for e in a['events'] if e['event'] == 'counter'))
            self.assertEqual(self.settle(t)['life']['A'], 21)
        self.assertEqual(get(self.resolved(s, target='a'), 'a')['counters'], 4)
        t = self.resolved(s, target='z')
        self.assertEqual(get(t, 'z')['counters'], 2)
        self.assertEqual(self.settle(t)['life']['B'], 21)
        s = self.start('x', 'a', obj('y', counters=-1))
        t = self.resolved(s, target='y')
        self.assertEqual(get(t, 'y')['counters'], 2)
        self.assertEqual(len(t['stack']), 1)
        s = self.start('x', 'a', obj('y', 'Kitchen Finks'), obj('z', "Ashnod's Altar"))
        self.assertEqual(get(self.settle(self.one(s, sacrifice='y')), 'y')['counters'], -1)

    def test_return_and_pm282(self):
        # D141–147. Include both positive reentry and PM-282-001.
        self.defs.update(a=prop('extra_counter'), b=prop('double_counters'),
                         y=creature(dict(op='undying', on='self_death'), dict(op='draw', on='counter')))
        s = self.start('a', 'b', 'y', obj('z', "Ashnod's Altar"))
        rows = self.rows(self.passed(self.one(s, sacrifice='y')))
        self.assertEqual(sorted(get(t, 'y')['counters'] for _, t in rows), [3, 4])
        for a, t in rows:
            self.assertEqual(t['stack'][-1]['generation'], 2)
            self.assertEqual(self.settle(t)['drawn']['A'], 1)
            self.assertFalse(self.one(self.settle(t), op='activate', sacrifice='y')['stack'])
        for damage in (0, 1):
            s = self.start(obj('x', 'Yawgmoth, Thran Physician'), obj('z', 'Silver Myr'),
                           obj('y', 'Young Wolf', damage=damage, counters=1), 'a', 'b')
            t = self.one(s, target='y', sacrifice='z')
            (a, end), = self.rows(self.passed(t))
            self.assertFalse(end['stack'])
            self.assertEqual(get(end, 'y')['counters'], 0)
            if damage:
                death, = [e for e in a['events'] if e['event'] == 'death']
                cancel, = [e for e in a['events'] if e['event'] == 'cancel_counters']
                self.assertEqual((death['positive'], death['negative'], death['batch']), (1, 1, cancel['batch']))
            else:
                self.assertEqual(self.one(end, sacrifice='y', target=None)['stack'][-1]['effect'], 'undying')

    def test_invalid_inputs(self):
        for a in [dict(op='draw', amount='event'), dict(op='food', token_card='#clue'),
                  dict(op='counter', amount='event', on='draw'), dict(op='extra_life', on='death'),
                  dict(op='regrow', target='player'), dict(op='mill', self='A'),
                  dict(op='untap_all', target='creature'), dict(op='mana', kinds='G', sacrifice='food'),
                  dict(op='gain', amount='toughness', sacrifice='food'), dict(op='food', unknown=True),
                  dict(op='destroy', target='artifact', tapped=True), dict(op='draw', on='counter', cost=['2'])]:
            with self.subTest(a=a), self.assertRaises(Invalid):
                d.validate({'x': prop(a)})
        with self.assertRaises(Invalid):
            d.validate({'x': prop(dict(op='token', token_card='missing'))})
        with self.assertRaises(Invalid):
            d.validate({'#food': prop('draw')})
        for facts in (dict(token=False), dict(zone='graveyard'), dict(zone='hand')):
            with self.assertRaises(Invalid):
                self.start(obj('a', '#food', **facts))

    def test_baseline(self):
        d.validate(self.defs)
        for name in self.defs:
            raw = dict(objects=[obj('x', name), obj('y', 'Llanowar Elves')], pool=[fund(3)])
            native = engine.initial(raw, self.defs)
            extended = d.initial(raw, self.defs)
            rows, gaps = d.edges(extended, self.defs)
            for _, child in rows:
                del child['milled']
            self.assertEqual((rows, gaps), engine.edges(native, self.defs), name)

    def test_loss_draw_timing(self):
        self.defs.update(x=prop(dict(op='draw', loss=2, amount=2)), y=listeners('draw', 'loss'))
        rows = self.rows(self.passed(self.one(self.start('x', 'y'))))
        self.assertEqual(len(rows), 6)
        for a, t in rows:
            self.assertEqual([e['event'] for e in a['events']], ['life', 'draw', 'resolve'])
            self.assertEqual(sorted((e['ability'], e.get('event_amount', 0)) for e in t['stack']),
                             [(0, 0), (0, 0), (1, 2)])
        t = self.resolved(self.start('x', 'y', life={'A': 2}))
        self.assertEqual((t['drawn']['A'], t['terminal'], t['stack']), (2, 'LIFE_ZERO', []))

    def test_generated_graveyard_listener(self):
        self.defs.update(x=prop(dict(op='token', token_card='v')),
                         v=creature(dict(op='regrow', on='self_enter', target='creature')))
        s = self.start('x', obj('u', 'Young Wolf', zone='graveyard'), obj('w', 'Llanowar Elves'))
        t = self.resolved(s, object='x')
        entry, = t['stack']
        self.assertEqual((entry['effect'], entry['target'], entry['target_generation']), ('regrow', 'u', 0))
        self.assertEqual(get(self.settle(t), 'u')['zone'], 'hand')

    def test_return_cost(self):
        # D148–154. An outside sacrifice is paid at activation, even if the
        # graveyard source leaves before the return resolves.
        self.defs.update(x=creature(dict(op='return', sacrifice='food'),
                                    dict(op='drain', on='self_enter')),
                         y=listeners('food_sacrifice'))
        own = obj('x', zone='graveyard')
        self.assertFalse(self.rows(self.start(own, obj('o', '#food', controller='B'))))
        self.assertFalse(self.rows(self.start('x', obj('f', '#food'))))
        self.assertFalse(self.rows(self.start(own, obj('a', '#treasure')), object='x'))
        s = self.start(own, obj('f', '#food', tapped=True), 'y')
        t = self.one(s, object='x')
        self.assertEqual((get(t, 'f')['zone'], get(t, 'x')['zone']), ('ceased', 'graveyard'))
        self.assertEqual([e['effect'] for e in t['stack']], ['return', 'scry'])
        u = self.settle(self.settle(t))
        self.assertEqual([e['effect'] for e in u['stack']], ['drain'])
        self.assertEqual(self.settle(u)['life'], dict(A=21, B=19))
        s = self.start(own, obj('a', '#food'), obj('b', '#food'))
        t = self.one(self.one(s, sacrifice='a'), sacrifice='b')
        (action, end), = self.rows(self.passed(self.settle(self.settle(t))))
        self.assertEqual(action['outcome'], 'stale_source')
        self.assertEqual([get(end, k)['zone'] for k in 'ab'], ['ceased', 'ceased'])
        self.assertEqual(end['life'], dict(A=21, B=19))

    def test_clue_cost(self):
        # D155–158. A subtype can be paid by a nontoken artifact.
        self.defs.update(x=prop(dict(op='draw', sacrifice='clue')),
                         y=listeners('clue_sacrifice', 'food_sacrifice', 'token_sacrifice'),
                         z=prop(types='artifact clue'))
        rows = self.rows(self.start('x', 'y', 'z', obj('f', '#food'), obj('c', '#clue')))
        self.assertEqual({a['sacrifice'] for a, _ in rows}, {'c', 'z'})
        for action, t in rows:
            expected = {0, 2} if action['sacrifice'] == 'c' else {0}
            self.assertEqual({p['ability'] for p in action['placed']}, expected)
            self.assertEqual(t['drawn']['A'], 0)
            self.assertEqual(t['stack'][0]['effect'], 'draw')

    def test_entry_tapped(self):
        # D159–163. Entry status is a modification, not a subsequent action.
        self.defs.update(x=prop(dict(op='blink', target='land')),
                         y=prop('enter_tapped', dict(op='draw', on='tap'),
                                dict(op='mana', kinds='B', tap=True), types='land'),
                         z=listeners('land_enter'))
        s = self.start('x', 'y', 'z')
        self.assertEqual(len(self.rows(s, object='y')), 1)
        (action, t), = self.rows(self.passed(self.one(s, object='x')))
        self.assertTrue(get(t, 'y')['tapped'])
        self.assertNotIn('tap', [row['event'] for row in action['events']])
        self.assertEqual([p['object'] for p in t['stack']], ['z'])
        self.assertFalse(self.rows(t, object='y'))

    def test_simultaneous_artifact_departures(self):
        # D164–167. A sacrificed helper removes a toughness bonus, killing two
        # artifact creatures together. Each must still see both departures.
        self.defs.update(x=creature('pump'),
                         y=prop(dict(op='gain', on='artifact_death'), types='creature artifact', toughness=1))
        s = self.start(obj('a', "Ashnod's Altar"), 'x', obj('u', 'y', damage=1), obj('v', 'y', damage=1))
        rows = self.rows(s, sacrifice='x')
        self.assertEqual(len(rows), 24)
        for a, t in rows:
            moved = {e['id']: e for e in a['events'] if e['event'] == 'move' and e['object'] in 'uv'}
            self.assertEqual(len({e['batch'] for e in moved.values()}), 1)
            self.assertEqual({(e['object'], moved[e['cause']]['object']) for e in a['placed']},
                             set(product('uv', repeat=2)))
            self.assertTrue(all(get(t, k)['zone'] == 'graveyard' for k in 'uv'))
