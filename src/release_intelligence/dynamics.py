"""Bounded mechanical successors from unchanged authored descriptor maps.

Use initial() for external positions. An intermediate state is a private
search value. An unresolved branch always contributes a gap.
"""
from collections import ChainMap
from copy import deepcopy
from itertools import combinations

from card_intelligence.state_mana import model as m
from research_knowledge import effects, engine, state
from research_knowledge.effects import Gap, other
from research_knowledge.state import battlefield, card, get

from .dynamics_schema import (ON, OP, SACRIFICES, STATIC, TOKENS, catalog,
                              check_ability, initial, token_name, validate)


def _targets(s, defs):
    """Both graveyard effects share native target selection and rechecking."""
    bindings = {}
    for name in {o['card'] for o in s['objects']}:
        spec = defs[name]
        if any(a['op'] == 'regrow' for a in spec['abilities']):
            bindings[name] = dict(spec, abilities=[
                dict(a, op='return_target') if a['op'] == 'regrow' else a
                for a in spec['abilities']])
    return ChainMap(bindings, defs)


class _Ordering(Exception):
    """There is one affected quantity per supported resolution."""

    def __init__(self, extra, double):
        self.extra, self.double = extra, double

    def options(self):
        n = self.extra + self.double
        for indices in combinations(range(n), self.extra):
            yield ['add' if i in indices else 'double' for i in range(n)]


def _matches(on, event, same, own, obj, types):
    if event == 'sacrifice':
        return on == 'any_sacrifice' or own and (
            (on == 'token_sacrifice' and obj['token']) or
            (on in ('artifact_sacrifice', 'food_sacrifice', 'clue_sacrifice', 'creature_sacrifice')
             and on.split('_')[0] in types))
    if event == 'death':
        return (on == 'opponent_death' and not own) or (
            on == 'own_token_death' and own and obj['token'])
    if event == 'move':
        return on == 'artifact_death' and own and 'artifact' in types
    if event == 'enter':
        return own and ((on == 'token_enter' and obj['token']) or
                        (on in ('artifact_enter', 'land_enter') and on.split('_')[0] in types))
    return same and on == event and event in ('counter', 'untap')


class Transaction(effects.Transaction):
    def __init__(self, s, defs, bindings, *, base=None, order=None):
        self.defs, self.order = defs, order
        if base is None:
            super().__init__(s, bindings)
        else:
            # The native activation planner has already paid this exact cost,
            # including immediate mana, without running its checkpoint.
            self.s, self.cards = base.s, bindings
            self.events, self.pending, self.pairs = base.events, base.pending, base.pairs
            self._activation_events(s)

    def _watch(self, position):
        for watcher in battlefield(position):
            for i, a in enumerate(card(self.defs, watcher)['abilities']):
                if 'on' in a and a['on'] not in state.ON:
                    yield watcher, i, a

    def _queue(self, watcher, i, a, event, **data):
        m.require(len(self.pending) < 8, 'TRIGGER_LIMIT')
        self.pending.append(effects.make_entry(watcher, i, a, cause=event['id'], **data))

    def _observe_object(self, position, obj, row):
        if row['event'] == 'move' and row['to'] != 'graveyard':
            return
        types = card(self.defs, obj)['types']
        for watcher, i, a in self._watch(position):
            if _matches(a['on'], row['event'], watcher['id'] == obj['id'],
                        watcher['controller'] == obj['controller'], obj, types):
                self._queue(watcher, i, a, row)

    def _observe_life(self, position, row):
        if row['delta']:
            name = 'gain' if row['delta'] > 0 else 'loss'
            for watcher, i, a in self._watch(position):
                prefix = '' if watcher['controller'] == row['player'] else 'opponent_'
                if a['on'] == prefix + name:
                    self._queue(watcher, i, a, row, event_amount=abs(row['delta']))

    def _activation_events(self, before):
        # One victim at most. Life paid before sacrifice sees the old population,
        # but loss following immediate production sees only surviving watchers.
        position = before
        for row in self.events:
            if row['event'] in ('sacrifice', 'death', 'untap', 'move'):
                self._observe_object(before, get(before, row['object']), row)
                if row['event'] == 'move' and row['to'] == 'graveyard':
                    position = self.s
            elif row['event'] == 'life':
                self._observe_life(position, row)

    def remove(self, objects):
        # Artifact departures include noncreatures. A whole batch must see all
        # watchers, even if a watcher leaves earlier in physical list order.
        before = dict(self.s, objects=[o.copy() for o in self.s['objects']])
        start = len(self.events)
        super().remove(objects)
        for row in self.events[start:]:
            if row['event'] == 'move' and row['to'] == 'graveyard':
                self._observe_object(before, get(before, row['object']), row)

    def observe(self, event, obj, batch=None):
        if event == 'enter' and any(a['op']=='enter_tapped'
                                    for a in card(self.defs,obj)['abilities']):
            # Entering tapped is not a tap event. Entry observers see final status.
            obj['tapped'] = True
            self.emit('entry_status', object=obj['id'], generation=obj['generation'], tapped=True)
        # In this profile the only entry with positive counters is undying.
        if event == 'enter' and obj['counters'] > 0:
            obj['counters'] = self._replace(obj['controller'], obj['counters'], obj, entering=True)
            self.emit('counter', object=obj['id'], generation=obj['generation'],
                      delta=obj['counters'], entering=True)
            self._observe_object(self.s, obj, self.events[-1])
        super().observe(event, obj, batch)
        self._observe_object(self.s, obj, self.events[-1])

    def _replace(self, player, n, obj=None, entering=False):
        plus, times = ('extra_life', 'double_life') if obj is None else ('extra_counter', 'double_counters')
        applies = [a['op'] for o in battlefield(self.s) if o['controller'] == player
                   and not (entering and o is obj) for a in card(self.defs, o)['abilities']]
        extra, double = applies.count(plus), applies.count(times)
        if obj is not None and 'creature' not in card(self.defs, obj)['types']:
            extra = 0
        if not (extra or double):
            return n
        if extra and double and self.order is None:
            raise _Ordering(extra, double)
        order = self.order or ['add'] * extra + ['double'] * double
        result = n
        for op in order:
            result = result + 1 if op == 'add' else result * 2
        state.num(result)
        self.emit('replacement', player=player, object=obj['id'] if obj else None,
                  original=n, amount=result, order=order)
        return result

    def change_life(self, who, delta):
        super().change_life(who, self._replace(who, delta) if delta > 0 else delta)
        self._observe_life(self.s, self.events[-1])

    def counter(self, obj, n):
        super().counter(obj, self._replace(obj['controller'], n, obj) if n > 0 else n)
        if n > 0:
            self._observe_object(self.s, obj, self.events[-1])

    def draw(self, player, n):
        index = len(self.events)
        super().draw(player, n)
        row = self.events[index]
        for watcher, i, a in self._watch(self.s):
            if a['on'] == ('draw' if watcher['controller'] == player else 'opponent_draw'):
                for ordinal in range(row['amount']):
                    self._queue(watcher, i, a, row, draw_index=ordinal)

    def _to_hand(self, victim):
        self.emit('move', object=victim['id'], generation=victim['generation'],
                  to='hand', owner=victim['owner'], last_controller=victim['controller'])
        victim.update(zone='hand', generation=victim['generation'] + 1,
                      controller=victim['owner'], counters=0, damage=0, tapped=False, ready=False)
        if victim['token']:
            victim['zone'] = 'ceased'
            self.emit('cease', object=victim['id'])

    def apply(self, entry):
        obj = get(self.s, entry['object'])
        spec = card(self.defs, obj)
        a = spec['abilities'][entry['ability']]
        op, player = a['op'], entry['player']
        n = a.get('amount', 1)
        if op in state.OP:
            if n != 'event':
                return super().apply(entry)
            # Only the resolving ability reads the captured amount. All target,
            # incarnation, counter, damage and loss checks remain native.
            abilities = spec['abilities'].copy()
            abilities[entry['ability']] = dict(a, amount=entry['event_amount'])
            bindings = self.cards
            self.cards = ChainMap({obj['card']: dict(spec, abilities=abilities)}, bindings)
            try:
                return super().apply(entry)
            finally:
                self.cards = bindings
        ok = effects.legal(self.s, self.cards, entry)
        if ok is None:
            raise Gap('TARGET_ELIGIBILITY')
        if not ok:
            return 'failed_target'
        if n == 'event':
            n = entry['event_amount']
        if op in ('food', 'clue'):
            self.create(player, dict(a, amount=n, token_card=token_name(a)))
        elif op == 'destroy':
            self.remove([get(self.s, entry['target'])])
        elif op in ('regrow', 'bounce'):
            self._to_hand(get(self.s, entry['target']))
        elif op == 'untap_all':
            for victim in battlefield(self.s):
                if victim['controller'] == player and 'creature' in card(self.defs, victim)['types']:
                    self.change_tap(victim, False)
        elif op == 'mill':
            who = player if a.get('self', True) else other(player)
            amount = min(n, self.s['library'][who])
            self.s['library'][who] -= amount
            self.s['milled'][who] += amount
            self.emit('mill', player=who, amount=amount)
        else:
            raise Gap('UNSUPPORTED_EFFECT')
        if 'loss' in a:
            self.change_life(player, -a['loss'])
        return 'resolved'

    def checkpoint(self):
        super().checkpoint()
        if self.pending:
            self.cards = _targets(self.s, self.defs)
        # Native observers use target bindings. Retain the original operation
        # even when a return-to-hand trigger shares the graveyard predicate.
        for entry in self.pending:
            obj = get(self.s, entry['object'])
            entry['effect'] = card(self.defs, obj)['abilities'][entry['ability']]['op']


class Frontier(engine.Frontier):
    """Keep native permission, cost, target choice and payment enumeration."""

    def __init__(self, s, defs):
        super().__init__()
        self.start, self.defs = s, defs
        self.bindings = _targets(s, defs)
        self.victims = None

    def finish(self, base, action):
        if isinstance(base, Transaction):
            return super().finish(base, action)
        tx = Transaction(self.start, self.defs, self.bindings, base=base)
        if self.victims is None:
            return super().finish(tx, action)
        # An extended nonmana cost ends with the chosen sacrifice. It must
        # commit before the common checkpoint and any trigger placement.
        for victim in self.victims:
            self.tick()
            try:
                branch = deepcopy(tx, {id(self.defs): self.defs, id(self.bindings): self.bindings})
                obj = get(branch.s, victim)
                branch.observe('sacrifice', obj)
                branch.remove([obj])
                super().finish(branch, dict(action, sacrifice=victim))
            except (m.Invalid, Gap) as err:
                self.gaps.add(str(err))

    def activate(self, source, index, ability):
        selector = ability.get('sacrifice')
        self.victims = None
        if selector in SACRIFICES:
            self.victims = [o['id'] for o in battlefield(self.start)
                            if o['controller'] == source['controller'] and
                            (selector == 'permanent' or selector in card(self.defs, o)['types'])]
            if not self.victims:
                return
            ability = ability.copy()
            del ability['sacrifice']
        engine._choices(self, self.start, self.bindings, source, index, ability)

    def resolve(self, order=None):
        tx = Transaction(self.start, self.defs, self.bindings, order=order)
        top = tx.s['stack'].pop()
        try:
            outcome = tx.apply(top)
        except _Ordering as choose:
            for selection in choose.options():
                self.tick()
                try:
                    self.resolve(selection)
                except (m.Invalid, Gap) as err:
                    self.gaps.add(str(err))
            return
        tx.emit('resolve', object=top['object'], generation=top['generation'],
                immediate=False, outcome=outcome)
        tx.s['priority'] = tx.s['active']
        self.finish(tx, dict(top, op='resolve', outcome=outcome))

    def expand(self):
        s, p = self.start, self.start['priority']
        if p not in state.PLAYERS or s['terminal']:
            if p == 'resolution' and s['stack'] and not s['terminal']:
                self.resolve()
            else:
                engine._expand(self, s, self.bindings)
            return
        if s['stack'] or s['expire']:
            tx = Transaction(s, self.defs, self.bindings)
            tx.s.update(passes=s['passes'] + 1, priority='resolution' if s['passes'] else other(p))
            tx.emit('pass', player=p)
            self.finish(tx, dict(op='pass', player=p))
        if p == 'A' and s['sink']:
            for paid in engine._payments(self, s, p, dict(op='spend', cost=[str(s['sink'])])):
                tx = Transaction(s, self.defs, self.bindings)
                engine._pay(tx, paid)
                self.finish(tx, dict(op='spend', player=p, **paid))
        for obj in s['objects']:
            for i, a in enumerate(card(self.defs, obj)['abilities']):
                if 'on' not in a and a['op'] not in STATIC:
                    try:
                        self.activate(obj, i, a)
                    except (m.Invalid, Gap) as err:
                        self.gaps.add(str(err))


def edges(s, defs):
    """Return native labelled alternatives, plus gaps that preclude exact counts."""
    frontier = Frontier(s, catalog(defs))
    try:
        frontier.expand()
    except (m.Invalid, Gap, engine.Cut) as err:
        frontier.gaps.add(str(err))
    return frontier.results, sorted(frontier.gaps)
