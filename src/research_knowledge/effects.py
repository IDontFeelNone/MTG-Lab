"""Private transactions, last-known observations, and stack placement.

One activated ability is placed before paying costs. No listener can resolve
during that cost. Mana production itself is immediate. Observed triggers are
placed only after the transaction and its state-based checks.
"""
from copy import deepcopy
from itertools import permutations

from card_intelligence.state_mana import model as m

from .state import (MAX_BOARD, MAX_STACK, PLAYERS, battlefield, card, check_pool,
                    get, lethal, num, static_bonus)


class Gap(Exception):
    """A candidate cannot be established with the supplied declarations."""


def other(player):
    return 'B' if player == 'A' else 'A'


def target_type(ability):
    return 'creature' if ability['op'] == 'shrink_draw' else ability.get('target')


def legal(state, cards, entry):
    """Check the same reference again, even after a round trip."""
    target = entry.get('target')
    if target is None or target in PLAYERS:
        return True
    obj = get(state, target)
    if obj['generation'] != entry['target_generation']:
        return False
    ability = card(cards, get(state, entry['object']))['abilities'][entry['ability']]
    if ability['op'] == 'return_target':
        if obj['zone'] != 'graveyard' or obj['owner'] != entry['player']:
            return False
    elif obj['zone'] != 'battlefield':
        return False
    kind = target_type(ability)
    if kind == 'other_creature' and entry['object'] == target:
        return False
    if kind in ('any', 'other_creature'):
        kind = 'creature'
    required = {'creature_or_artifact': ('creature', 'artifact'),
                'creature_artifact_land': ('creature', 'artifact', 'land')}.get(kind, (kind,))
    if kind != 'permanent' and not set(required).intersection(card(cards, obj)['types']):
        return False
    return obj['eligible']


def targets(state, cards, entry):
    """Each yielded entry binds its choice independently. None denotes uncertainty."""
    a = card(cards, get(state, entry['object']))['abilities'][entry['ability']]
    kind = target_type(a)
    if kind is None or a['op'] == 'shrink_draw':
        yield entry
    if kind in ('opponent', 'player', 'any'):
        for player in PLAYERS:
            if kind != 'opponent' or player != entry['player']:
                yield dict(entry, target=player)
    if kind not in (None, 'opponent', 'player'):
        for obj in state['objects']:
            choice = dict(entry, target=obj['id'], target_generation=obj['generation'])
            ok = legal(state, cards, choice)
            if ok is not False:
                yield choice if ok else None


def make_entry(obj, index, a, *, player=None, **extra):
    return dict(object=obj['id'], generation=obj['generation'], player=player or obj['controller'],
                ability=index, effect=a['op'], **extra)


def _observes(cards, event, obj, watcher, a, opposing_pairs):
    """Read both sides at the event boundary, before removing a death batch."""
    on = a.get('on')
    if on is None:
        return False
    same = obj['id'] == watcher['id']
    own = obj['controller'] == watcher['controller']
    if event == 'tap':
        return on == 'tap' and same
    if event == 'sacrifice':
        return on == 'sacrifice' and own
    if on == 'self_enter' and event == 'enter':
        return same
    if 'creature' not in card(cards, obj)['types']:
        return False
    if event == 'enter':
        return (on == 'enter' or (on == 'own_enter' and own) or
                (on == 'another_enter' and not same) or
                (on == 'another_own_enter' and own and not same))
    if event != 'death':
        return False
    if a['op'] == 'undying' and (opposing_pairs or obj['counters'] > 0):
        return False
    if a['op'] == 'persist' and (opposing_pairs or obj['counters'] < 0):
        return False
    return (on == 'death' or (on == 'own_death' and own) or
            (on == 'self_death' and same) or (on == 'another_death' and own and not same)
            or (on == 'own_nontoken_death' and own and not obj['token'])
            or (on == 'another_nontoken_death' and own and not same and not obj['token']))


class Transaction:
    def __init__(self, state, cards):
        self.cards = cards
        self.s = deepcopy(state)
        self.s['serial'] += 1
        self.s['passes'] = 0
        self.events = []
        self.pending = []
        # Settled states need only the signed net. Within one transaction
        # preserve unmatched cancellation work per incarnation. Net + pairs
        # uniquely recovers both counts until the simultaneous checkpoint.
        self.pairs = {}

    def emit(self, event, **fields):
        m.require(len(self.events) < 128, 'EVENT_LIMIT')
        key = f"{self.s['serial']}:{len(self.events)}"
        self.events.append(dict(id=key, event=event, **fields))
        return key

    def observe(self, event, obj, batch=None):
        pairs = self.pairs.get((obj['id'], obj['generation']), 0)
        snapshot = self._stock(obj, pairs) if event == 'death' else {}
        cause = self.emit(event, **snapshot, object=obj['id'], generation=obj['generation'],
                          controller=obj['controller'], token=obj['token'], batch=batch)
        for watcher in battlefield(self.s):
            for i, a in enumerate(card(self.cards, watcher)['abilities']):
                if _observes(self.cards, event, obj, watcher, a, pairs):
                    m.require(len(self.pending) < 8, 'TRIGGER_LIMIT')
                    self.pending.append(make_entry(watcher, i, a, cause=cause))

    def remove(self, objects):
        # An entire simultaneous batch observes the original population.
        batch = len(self.events)
        for obj in objects:
            if 'creature' in card(self.cards, obj)['types']:
                self.observe('death', obj, batch)
        for obj in objects:
            self.emit('move', object=obj['id'], generation=obj['generation'], to='graveyard',
                      last_controller=obj['controller'], counters=obj['counters'], batch=batch)
            obj.update(generation=obj['generation'] + 1, zone='graveyard', counters=0,
                       tapped=False, damage=0, ready=False, controller=obj['owner'])
            if obj['token']:
                obj['zone'] = 'ceased'
                self.emit('cease', object=obj['id'])

    def change_tap(self, obj, tap):
        if obj['tapped'] is None:
            raise Gap('TAP_STATUS')
        if obj['tapped'] != tap:
            obj['tapped'] = tap
            self.observe('tap' if tap else 'untap', obj)

    def change_life(self, who, delta):
        self.s['life'][who] += delta
        num(self.s['life'][who], -m.MAX_QUANTITY)
        self.emit('life', player=who, delta=delta)

    def produce(self, entry, a, source):
        player = entry['player']
        n = a.get('amount', 1)
        if type(n) is str:
            atom = {'swamps': 'swamp', 'creatures': 'creature', 'elves': 'elf',
                    'artifacts': 'artifact'}[n]
            n = sum(atom in card(self.cards, o)['types'] for o in battlefield(self.s)
                    if atom == 'elf' or o['controller'] == player)
        lot = dict(id=f"mana:{self.s['serial']}", kind=entry['kind'], amount=n,
                   uses=sorted(a.get('uses', [])), player=player, source=entry['object'],
                   generation=entry['generation'], ability=entry['ability'])
        self.emit('produce', lot=lot['id'], player=player, kind=lot['kind'], amount=n,
                  object=source['id'], generation=entry['generation'])
        if n:
            self.s['pool'].append(lot)
            check_pool(self.s['pool'])

    def create(self, player, a):
        n = a.get('amount', 1)
        # Only identical, commuting doublers. More general replacements
        # require a separate independently supported ordering procedure.
        n *= 2 ** static_bonus(self.s, self.cards, {'controller': player}, 'double_tokens')
        m.require(len(self.s['objects']) + n <= MAX_BOARD, 'OBJECT_LIMIT')
        name = '#treasure' if a['op'] == 'treasure' else a.get('token_card', '#creature')
        created = [dict(id=f"token:{self.s['serial']}:{i}", card=name, owner=player,
                        controller=player, generation=0, token=True, tapped=a.get('tapped', False),
                        zone='battlefield', ready=False, eligible=True, enabled=True,
                        counters=0, damage=0) for i in range(n)]
        self.s['objects'].extend(created)
        batch = len(self.events)
        for obj in created:
            self.observe('enter', obj, batch)

    def draw(self, player, n):
        units = min(self.s['library'][player], n)
        self.s['drawn'][player] += units
        self.s['library'][player] -= units
        self.emit('draw', player=player, amount=units)
        if n > units:
            self.emit('empty_draw', player=player)
            self.s['terminal'] = 'EMPTY_LIBRARY_DRAW'

    def apply(self, entry):
        player = entry['player']
        ref = entry.get('target')
        obj = get(self.s, entry['object'])
        a = card(self.cards, obj)['abilities'][entry['ability']]
        op = a['op']
        n = a.get('amount', 1)
        allowed = legal(self.s, self.cards, entry)
        if allowed is None:
            raise Gap('TARGET_ELIGIBILITY')
        if not allowed:
            return 'failed_target'
        if op == 'mana':
            self.produce(entry, a, obj)
        elif op in ('tap', 'untap'):
            if ref:
                self.change_tap(get(self.s, ref), op == 'tap')
            elif obj['zone'] == 'battlefield' and obj['generation'] == entry['generation']:
                self.change_tap(obj, op == 'tap')
        elif op in ('blink', 'return_target'):
            victim = get(self.s, ref)
            if op == 'blink':
                self.emit('move', object=ref, to='exile', generation=victim['generation'])
                victim.update(generation=victim['generation'] + 1, zone='exile',
                              tapped=False, counters=0, damage=0, ready=False)
                if victim['token']:
                    victim['zone'] = 'ceased'
                    self.emit('cease', object=ref)
                    return 'resolved'
            self.emit('move', object=ref, to='battlefield', generation=victim['generation'])
            victim.update(generation=victim['generation'] + 1, zone='battlefield',
                          controller=victim['owner'], ready=False, tapped=a.get('tapped', False))
            self.observe('enter', victim)
        elif op in ('return', 'undying', 'persist'):
            expected = entry['generation'] + int(op != 'return')
            if obj['generation'] != expected or obj['zone'] != 'graveyard':
                return 'stale_source'
            delta = {'return': 0, 'undying': 1, 'persist': -1}[op]
            obj.update(generation=expected + 1, zone='battlefield', ready=False,
                       controller=obj['owner'], tapped=a.get('tapped', False), counters=delta)
            self.observe('enter', obj)
        elif op == 'damage':
            self.emit('damage', target=ref, amount=n)
            if ref in PLAYERS:
                self.change_life(ref, -n)
            else:
                victim = get(self.s, ref)
                victim['damage'] += n
                num(victim['damage'])
        elif op == 'gain':
            self.change_life(player, entry['last_toughness'] if n == 'toughness' else n)
        elif op == 'lose':
            self.change_life(player if a.get('self') else other(player), -n)
        elif op == 'drain':
            self.change_life(ref or other(player), -n)
            self.change_life(player, n)
        elif op in ('token', 'treasure'):
            self.create(player, a)
        elif op == 'counter':
            target = get(self.s, ref) if ref else obj
            if ref or (obj['zone'] == 'battlefield' and obj['generation'] == entry['generation']):
                self.counter(target, n)
        elif op == 'shrink_draw':
            if ref:
                self.counter(get(self.s, ref), -1)
            self.draw(player, 1)
        elif op == 'scry':
            self.s['scry'][player] += n
            num(self.s['scry'][player])
            self.emit('scry', player=player, amount=n)
        elif op == 'draw':
            # The supported life-loss-and-draw template applies loss first.
            # Neither part runs a state-based checkpoint mid-resolution.
            if a.get('loss'):
                self.change_life(player, -a['loss'])
            self.draw(player, n)
        else:
            raise Gap('UNSUPPORTED_EFFECT')
        if op != 'draw' and a.get('loss'):
            self.change_life(player, -a['loss'])
        return 'resolved'

    @staticmethod
    def _stock(obj, pairs):
        return dict(positive=max(0, obj['counters']) + pairs,
                    negative=max(0, -obj['counters']) + pairs)

    def counter(self, obj, n):
        key = obj['id'], obj['generation']
        stock = self._stock(obj, self.pairs.get(key, 0))
        positive = stock['positive'] + max(n, 0)
        negative = stock['negative'] + max(-n, 0)
        num(positive)
        num(negative)
        obj['counters'] = positive - negative
        if positive and negative:
            self.pairs[key] = min(positive, negative)
        self.emit('counter', object=obj['id'], delta=n, generation=obj['generation'])

    def checkpoint(self):
        # Each round removes at least one permanent or stops. A removed
        # continuous bonus can expose a second simultaneous death batch.
        if min(self.s['life'].values()) <= 0:
            self.s['terminal'] = 'LIFE_ZERO'
        if self.s['terminal']:
            self.s['priority'] = 'closed'
            return
        while True:
            victims = []
            for obj in battlefield(self.s):
                dead = lethal(self.s, self.cards, obj)
                if dead is None:
                    raise Gap('TOUGHNESS')
                if dead:
                    victims.append(obj)
            # Determine both actions on the same pre-batch population.
            # Death listeners see the separate counts, including any pairs
            # that disappear in this batch. Only survivors carry the net
            # into the next lethality check (e.g. a lost peer bonus).
            batch = len(self.events)
            if victims:
                self.remove(victims)
            for (key, generation), count in self.pairs.items():
                self.emit('cancel_counters', object=key, generation=generation,
                          pairs=count, batch=batch)
            self.pairs.clear()
            if not victims:
                break

    def branches(self, gaps, tick):
        self.checkpoint()
        if self.s['terminal'] or not self.pending:
            yield self.s, []
            return
        choices = []
        for entry in self.pending:
            selections = list(targets(self.s, self.cards, entry))
            unknown = None in selections
            if unknown:
                gaps.add('TRIGGER_TARGET_ELIGIBILITY')
                selections = [choice for choice in selections if choice is not None]
                if not selections:
                    return
            if selections:
                choices.append(selections)
            else:
                self.emit('trigger_without_target', cause=entry['cause'])
        m.require(len(self.s['stack']) + len(choices) <= MAX_STACK, 'STACK_LIMIT')

        def assign(index, ordered):
            if index == len(choices):
                active = self.s['active']
                first = [e for e in ordered if e['player'] == active]
                second = [e for e in ordered if e['player'] != active]
                for a in permutations(first):
                    for b in permutations(second):
                        tick()
                        placement = list(a + b)
                        yield deepcopy(dict(self.s, stack=self.s['stack']+placement)), placement
            else:
                for item in choices[index]:
                    tick()
                    yield from assign(index+1, ordered+[item])

        yield from assign(0, [])
