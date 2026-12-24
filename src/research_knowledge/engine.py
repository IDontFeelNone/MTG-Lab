"""Bounded successors over validated analytical positions, without a gameplay profile.

The search owner reconstructs from initial requests. Intermediate states and
catalogs are internal values. They confer no semantic or execution authority.
"""
from collections import Counter
from copy import deepcopy

from card_intelligence.state_mana import model as m
from card_intelligence.transitions import payment

from .effects import Gap, Transaction, make_entry, other, targets
from .state import (MAX_STACK, STATIC, battlefield, card, get, initial, prices,
                    static_bonus, toughness)

MAX_WORK = 16384
MAX_EDGES = 256


class Cut(Exception):
    pass


class Frontier:
    """Storage and enumeration budgets apply to a single successor expansion."""

    def __init__(self):
        self.gaps = set()
        self.results = []
        self.work = 0

    def tick(self):
        self.work += 1
        if self.work > MAX_WORK:
            raise Cut('EDGE_WORK_LIMIT')

    def add(self, action, state):
        if len(self.results) >= MAX_EDGES:
            raise Cut('EDGE_COUNT_LIMIT')
        self.results.append((action, state))

    def finish(self, tx, action):
        for state, placed in tx.branches(self.gaps, self.tick):
            # Keep siblings independent even if a caller edits a returned path.
            self.add(deepcopy(dict(action, events=tx.events, placed=placed)), state)


def _sacrifices(state, cards, obj, a):
    choice = a.get('sacrifice')
    if choice is None:
        yield None
    else:
        for victim in battlefield(state):
            if victim['controller'] != obj['controller']:
                continue
            types = card(cards, victim)['types']
            same = victim['id'] == obj['id']
            if ((choice == 'self' and same)
                    or (choice == 'token' and victim['token'])
                    or (choice == 'another' and not same and 'creature' in types)
                    or (choice in ('artifact', 'creature') and choice in types)):
                yield victim['id']


def _payments(f, state, player, a):
    """Only pre-activation lots may fund this cost. Keep hybrid modes separate."""
    if not a.get('cost'):
        yield {}
        return
    lots = [{k: row[k] for k in ('id', 'kind', 'amount', 'uses')}
            for row in state['pool'] if row['player'] == player]
    for price in prices(a):
        if price['pending'] or price['unsupported']:
            f.gaps.update(price['pending'] + price['unsupported'])
            continue
        for plan in payment.options(lots, a['op'], price['known'], {}, f.tick):
            paid = Counter()
            for edge in plan['assignments']:
                paid[edge['lot']] += edge['amount']
            yield dict(payment=dict(paid), assignments=plan['assignments'], modes=price['modes'])


def _pay(tx, action):
    for lot in tx.s['pool']:
        n = action.get('payment', {}).get(lot['id'], 0)
        if n:
            lot['amount'] -= n
            tx.emit('spend', lot=lot['id'], kind=lot['kind'], amount=n,
                    player=lot['player'], batch=0)
    tx.s['pool'] = [lot for lot in tx.s['pool'] if lot['amount']]


def _activate(f, state, cards, a, entry, paid, sacrifice):
    f.tick()
    tx = Transaction(state, cards)
    if a.get('amount') == 'toughness':
        last = toughness(state, cards, get(state, sacrifice))
        if last is None:
            raise Gap('TOUGHNESS')
        entry = dict(entry, last_toughness=last)
    action = dict(entry, op='activate', **paid)
    src = get(tx.s, entry['object'])
    tx.emit('activate', object=src['id'], generation=entry['generation'],
            effect=a['op'], ability=entry['ability'])
    if a['op'] != 'mana':
        m.require(len(state['stack']) < MAX_STACK, 'STACK_LIMIT')
        tx.s['stack'].append(deepcopy(entry))
    _pay(tx, action)
    if a.get('life'):
        tx.change_life(entry['player'], -a['life'])
    if a.get('tap') or a.get('untap'):
        tx.change_tap(src, bool(a.get('tap')))
    if sacrifice:
        victim = get(tx.s, sacrifice)
        action['sacrifice'] = sacrifice
        tx.observe('sacrifice', victim)
        tx.remove([victim])
    if a['op'] == 'mana':
        action['outcome'] = tx.apply(entry)
        tx.emit('resolve', object=src['id'], generation=entry['generation'], immediate=True)
    f.finish(tx, action)


def _choices(f, state, cards, obj, index, a):
    p = state['priority']
    if obj['zone'] != ('graveyard' if a['op'] == 'return' else 'battlefield'):
        return
    if p != obj['controller'] or obj['enabled'] is False or state['life'][p] < a.get('life', 0):
        return
    missing = set()
    if obj['enabled'] is None:
        missing.add('ACTIVATION_PERMISSION')
    if a.get('tap') or a.get('untap'):
        if obj['tapped'] is None:
            missing.add('TAP_STATUS')
        elif obj['tapped'] == bool(a.get('tap')):
            return
        spec = card(cards, obj)
        if 'creature' in spec['types'] and not (spec.get('haste') or static_bonus(state, cards, obj, 'haste')):
            if obj['ready'] is False:
                return
            if obj['ready'] is None:
                missing.add('CONTROL_DURATION')
    choices = [None]
    if a['op'] == 'mana':
        if a['kinds'] == 'palette':
            choices = state['palette'][p]
            if choices is None:
                missing.add('NEED_PALETTE')
            elif not choices:
                # This color-choice profile requires a legal selection.
                return
        else:
            choices = a['kinds']
    sacrifices = list(_sacrifices(state, cards, obj, a))
    entry = make_entry(obj, index, a)
    potential = list(targets(state, cards, entry))
    if not sacrifices or not potential:
        return
    for paid in _payments(f, state, p, a):
        # A known veto above, including absence of payment, discharges
        # irrelevant uncertainty. Missing potential choices are not negatives.
        if missing:
            f.gaps.update(missing)
            return
        for target in potential:
            if target is None:
                f.gaps.add('TARGET_ELIGIBILITY')
                continue
            for sacrifice in sacrifices:
                for kind in choices:
                    mode = dict(target, kind=kind) if kind else target
                    try:
                        _activate(f, state, cards, a, mode, paid, sacrifice)
                    except (Gap, m.Invalid) as err:
                        # A transaction refusal cannot erase alternate payments,
                        # targets, victims, outputs or other activation edges.
                        f.gaps.add(str(err))


def _resolution(f, state, cards):
    tx = Transaction(state, cards)
    if not state['stack']:
        tx.emit('expire', lots=[r['id'] for r in state['pool']])
        tx.s.update(pool=[], priority='closed', terminal='STEP_ENDED')
        f.finish(tx, dict(op='expire'))
        return
    top = tx.s['stack'].pop()
    outcome = tx.apply(top)
    tx.emit('resolve', object=top['object'], generation=top['generation'],
            immediate=False, outcome=outcome)
    tx.s['priority'] = tx.s['active']
    f.finish(tx, dict(top, op='resolve', outcome=outcome))


def _expand(f, state, cards):
    p = state['priority']
    if p == 'closed' or state['terminal']:
        return
    if p is None:
        f.gaps.add('PRIORITY')
        return
    if p == 'resolution':
        _resolution(f, state, cards)
        return
    if state['stack'] or state['expire']:
        tx = Transaction(state, cards)
        tx.s['passes'] = state['passes']+1
        tx.s['priority'] = 'resolution' if state['passes'] else other(p)
        tx.emit('pass', player=p)
        f.finish(tx, dict(op='pass', player=p))
    if p == 'A' and state['sink']:
        # Explicit independent objective cost, no Card or stack semantics.
        for paid in _payments(f, state, p, dict(op='spend', cost=[str(state['sink'])])):
            tx = Transaction(state, cards)
            _pay(tx, paid)
            f.finish(tx, dict(op='spend', player=p, **paid))
    for obj in state['objects']:
        for i, a in enumerate(card(cards, obj)['abilities']):
            if 'on' not in a and a['op'] not in STATIC:
                try:
                    _choices(f, state, cards, obj, i, a)
                except (Gap, m.Invalid) as err:
                    f.gaps.add(str(err))


def edges(state, cards):
    """Return positive (action, child) witnesses and explicit coverage gaps."""
    f = Frontier()
    try:
        _expand(f, state, cards)
    except (Cut, Gap, m.Invalid) as err:
        f.gaps.add(str(err))
    return f.results, sorted(f.gaps)
