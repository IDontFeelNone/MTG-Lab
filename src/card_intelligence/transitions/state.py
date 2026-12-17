"""Private transaction staging. Only returned successors publish events to this search."""
from collections import Counter
from copy import deepcopy
from itertools import permutations, product

from card_rules_pilot import contract
from ..mana_qualification import symbols
from ..procedures import population as queries, sequence
from ..state_mana import evaluation as base, model as m


class Blocked(Exception):
    def __init__(self, reason, status='INFEASIBLE'):
        super().__init__(reason)
        self.reason, self.status = reason, status


def need(ok, reason):
    if not ok:
        raise Blocked(reason)


def known(value, field):
    if value is None or type(value) is dict:
        gap = (value or {}).get('status', 'MISSING')
        raise Blocked(field + '_' + gap, 'UNSUPPORTED' if gap == 'UNSUPPORTED' else 'UNRESOLVED')
    return value


def digest(x):
    return contract.identity('mechanical-transition-state-v1', dict(state=x), 'digest')


def initial(d):
    return dict(objects=d.q['state']['objects'], pool=sorted(d.q['pool'], key=lambda r: r['id']),
                life=d.q.get('life'), opponent_life=d.q.get('opponent_life'),
                generations=dict.fromkeys(d.objects, 0), links={}, shared={}, stack=[], counts={},
                resolved=[], occurred=[], spent=0, terminal=False)


def population(s):
    # Procedure selectors have no stack zone. Stack objects are retained in
    # the transition snapshot but outside the procedure population.
    return dict(objects=[o for o in s['objects'] if o.get('zone') != 'stack'])


class _QuantifiedBounds(queries._Evaluation):
    """Check the unordered candidate domain before accepting a short proof."""

    def select(self, node, trace):
        rows = super().select(node, trace)
        if node['op'] not in ('exists', 'forall'):
            yield from rows
            return
        # The predecessor stops after a single witness. Keep its truth
        # semantics, but check every eligible row for arithmetic and work
        # limits, including nested scans. Never enter an inactive branch.
        first = None
        for row in rows:
            if first is None:
                first = row
        if first is not None:
            yield first


def _quantified(node):
    if type(node) is list:
        return any(map(_quantified, node))
    if type(node) is dict:
        return node.get('op') in ('exists', 'forall') or any(map(_quantified, node.values()))
    return False


def check_bounds(snapshot, item, bindings, variables):
    """Use only validated definitions and the existing per-query work meter."""
    if not _quantified(item):
        return
    check = _QuantifiedBounds(snapshot['objects'], symbols.inventory(snapshot),
                              item.get('policies', {}), variables)
    if 'outputs' in item:
        outputs = item['outputs']
    else:
        one, zero = dict(op='constant', value=1), dict(op='constant', value=0)
        gate = (dict(op='if', condition=item['condition'], then=one, otherwise=zero)
                if 'condition' in item else one)
        outputs = sequence._query([('gate', gate), ('extra', item.get('surcharge', zero))],
                                  item.get('policies', {}))['outputs']
    # A short predecessor proof must not hide a trace limit either. Use
    # its single fully bound alternative envelope on the exhaustive scan.
    row = check.alternative(outputs, bindings)
    try:
        contract.owned(row, limit=base.MAX_TRACE_BYTES)
    except contract.PilotError as exc:
        raise m.Invalid('TRACE_LIMIT') from exc
    m.own(dict(status='EVALUATED' if row['resolved'] else 'UNRESOLVED', pending=[],
               alternatives=[row], scope='GROSS_POTENTIAL_ONLY', work=check.work),
          base.MAX_TRACE_BYTES)


def terms(d, s, item):
    checks = []
    snapshot = population(s)
    check_bounds(snapshot, item, {}, d.variables)
    trace = sequence._terms(dict(item, id=item.get('id', 'test')), snapshot,
                            d.variables, checks)
    if checks[0]['status'] == 'UNKNOWN':
        raise Blocked('CONDITION_FACTS', 'UNRESOLVED')
    need(checks[0]['status'] == 'YES', 'CONDITION_FALSE')
    return trace


def target_check(d, s, key, targets):
    items = []
    for t in targets:
        ref = t['object']
        need(s['generations'][ref] == t['generation'], 'STALE_TARGET')
        items.append({k: t[k] for k in ('object', 'zone', 'where')})
    checks = []
    objects = {o['id']: o for o in population(s)['objects']}
    need(all(t['object'] in objects for t in items), 'TARGET_ON_STACK')
    sequence._targets(dict(id=key, targets=items), objects, checks)
    need(not any(r['status'] == 'NO' for r in checks), 'TARGET_INELIGIBLE')
    # Procedure checks reduce both absent and unsupported facts to
    # UNKNOWN. Recover only dependencies the selector actually needed.
    pending = [r for r in checks if r['status'] == 'UNKNOWN']
    for row in pending:
        if row['field'] == 'target_filter':
            gaps = row['evidence']['unresolved'].get(row['object'], {})
            unsupported = 'UNSUPPORTED' in gaps.values()
        else:
            unsupported = row['actual'] == {'status': 'UNSUPPORTED'}
        if unsupported:
            raise Blocked('TARGET_FACTS', 'UNSUPPORTED')
    if pending:
        raise Blocked('TARGET_FACTS', 'UNRESOLVED')
    return checks


def reference(s, item):
    obj = item['object']
    if 'link' not in item:
        return 0
    ref = s['links'].get(item['link'])
    need(ref and ref['object'] == obj, 'MISSING_LINK')
    return ref['generation']


def balances(s):
    totals = Counter()
    for lot in s['pool']:
        totals[lot['kind']] += lot['amount']
    return totals


class Stage:
    def __init__(self, d, state, step, action):
        self.d, self.step, self.action = d, step, action
        self.s = deepcopy(state)
        self.objects = {o['id']: o for o in self.s['objects']}
        self.events, self.pending = [], []
        self.checks = {}
        self.listener_gaps = set()

    def fork(self):
        # Domain declarations are immutable during search. Each staged
        # transaction owns its mutable state, event list and pending entries.
        return deepcopy(self, {id(self.d): self.d})

    def emit(self, event, *, before=None, **details):
        self._boundary(event, [details], before)

    def _boundary(self, event, occurrences, before):
        """One observation point. Occurrence serials carry provenance only."""
        if not occurrences:
            return
        start = len(self.events)
        m.require(start + len(occurrences) <= 48, 'EVENT_LIMIT')
        for details in occurrences:
            row = dict(id=f'e{self.step}:{len(self.events)}', type=event, action=self.action,
                       **details)
            if len(occurrences) > 1:
                row['simultaneous'] = f'e{self.step}:{start}'
            ref = row.get('object')
            if ref:
                obj = self.objects[ref]
                row.update(generation=self.s['generations'][ref], controller=obj.get('controller'),
                           owner=obj.get('owner'))
            self.events.append(row)
        if event not in self.s['occurred']:
            self.s['occurred'].append(event)
        # Across boundaries retain chronology. Within one boundary only
        # declared listener priority can order different consequences.
        for key, listener in self.d.listeners.items():
            if listener['on'] != event:
                continue
            matches = [row for row in self.events[start:]
                       if all(listener[k] == row.get(k)
                              for k in ('action', 'kind', 'object') if k in listener)]
            if not matches:
                continue
            # A watcher examines the snapshot on its specified side of
            # this event. Ordinary payout is always a later resolution.
            view = before if before is not None and listener.get('observe', 'before') == 'before' else self.s
            watcher = listener.get('watch')
            if watcher:
                obj = next(o for o in view['objects'] if o['id'] == watcher)
                try:
                    zone = known(obj.get('zone'), 'WATCH_ZONE')
                except Blocked as error:
                    self.listener_gaps.add((error.reason, error.status))
                    continue
                if zone != 'battlefield':
                    continue
            if 'condition' in listener:
                try:
                    terms(self.d, view, listener)
                except Blocked as error:
                    if error.status != 'INFEASIBLE':
                        self.listener_gaps.add((error.reason, error.status))
                    continue
            m.require(len(self.pending) + len(matches) <= 6, 'LISTENER_LIMIT')
            for row in matches:
                self.pending.append(dict(id=row['id'] + ':' + key, kind='listener', action=key,
                                         cause=row['id'], object=watcher,
                                         generation=view['generations'].get(watcher),
                                         controller=obj.get('controller') if watcher else None,
                                         refs=self.capture(listener, view)))

    def capture(self, item, view=None):
        generations = (self.s if view is None else view)['generations']
        return {op['object']: generations[op['object']]
                for op in item.get('effects', []) if 'object' in op}

    def snapshot(self):
        if self.d.listeners:
            return deepcopy(self.s)

    def change(self, ref, op, **attrs):
        need(ref not in self.d.obj.get('protect', []), 'PROTECTED_OBJECT')
        before = self.snapshot()
        o = self.objects[ref]
        if op in ('tap', 'untap', 'control'):
            need(known(o.get('zone'), 'ZONE') == 'battlefield', 'NOT_BATTLEFIELD')
            if op == 'control':
                old = known(o.get('controller'), 'CONTROLLER')
                if old != attrs['controller']:
                    o.update(controller=attrs['controller'])
                    self.emit(op, before=before, object=ref, previous=old, controller=o['controller'])
            elif known(o.get('tapped'), 'TAPPED') != (op == 'tap'):
                o['tapped'] = op == 'tap'
                self.emit(op, before=before, object=ref)
            return
        old = known(o.get('zone'), 'ZONE')
        need(old == attrs['origin'], 'ZONE_MISMATCH')
        prior = o.get('controller')
        o['zone'] = attrs['to']
        self.s['generations'][ref] += 1
        o.pop('tapped', None)
        o.pop('controller', None)
        if o['zone'] == 'battlefield':
            o.update(tapped=attrs['tapped'], controller=attrs['controller'])
        gen = self.s['generations'][ref]
        if 'link' in attrs:
            self.s['links'][attrs['link']] = dict(object=ref, generation=gen)
        self.emit('move', before=before, object=ref, origin=old, to=o['zone'],
                  prior_generation=gen - 1, reason=op, prior_controller=prior)
        if op in ('sacrifice', 'discard'):
            self.emit(op, before=before, object=ref, prior_generation=gen - 1)

    def charge(self, ref, clause):
        # Called for each extra cost in its declared order.
        o, op = self.objects[ref], clause['op']
        zone = 'hand' if op == 'discard' else 'battlefield'
        need(known(o.get('zone'), 'ZONE') == zone, 'COST_ZONE')
        field = 'owner' if op == 'discard' else 'controller'
        need(known(o.get(field), field.upper()) == self.d.actor, 'COST_' + field.upper())
        if clause.get('where'):
            target_check(self.d, self.s, self.action, [dict(object=ref, zone=zone,
                         where=clause['where'], generation=self.s['generations'][ref])])
        if op == 'tap':
            need(not known(o.get('tapped'), 'TAPPED'), 'ALREADY_TAPPED')
            self.change(ref, 'tap')
        else:
            self.change(ref, op, origin=zone, to='graveyard')

    def life(self, delta, player='actor', cost=False):
        field = 'life' if player == 'actor' else 'opponent_life'
        old = known(self.s[field], 'LIFE')
        if cost:
            need(old + delta >= 0, 'LIFE_SHORTAGE')
        m.require(abs(old + delta) <= m.MAX_QUANTITY, 'QUANTITY_LIMIT')
        if delta:
            before = self.snapshot()
            self.s[field] += delta
            self.emit('life', before=before, player=player, delta=delta)

    def spend(self, plan):
        grouped = Counter()
        for edge in plan['assignments']:
            grouped[edge['lot']] += edge['amount']
        if not grouped:
            return
        before = self.snapshot()
        events = []
        for lot in self.s['pool']:
            paid = grouped[lot['id']]
            if paid:
                lot['amount'] = plan['remaining'][lot['id']]
                self.s['spent'] += paid
                events.append(dict(lot=lot['id'], amount=paid, kind=lot['kind']))
        self._boundary('spend', events, before)

    def check_release(self, additions):
        # Effects do not spend mana. No order of these additions can repair
        # a known excess, even if another effect has a missing dependency.
        totals = balances(self.s)
        for kind, n in additions:
            totals[kind] += n
            m.require(totals[kind] <= m.MAX_QUANTITY, 'QUANTITY_LIMIT')

    def release(self, components, uses):
        additions = [(label, kind, n) for label, kind, n in components if n]
        if not additions:
            return
        self.check_release((kind, n) for _, kind, n in additions)
        m.require(len(self.s['pool']) + len(additions) <= 40, 'ALLOCATION_LIMIT')
        before = self.snapshot()
        events = []
        for label, kind, amount in additions:
            self.s['pool'].append(dict(id=label, kind=kind, amount=amount, uses=uses))
            events.append(dict(lot=label, kind=kind, amount=amount))
        self._boundary('mana', events, before)

    def apply(self, item, refs):
        self.check_release((op['kind'], op['amount']) for op in item.get('effects', [])
                           if op['op'] == 'mana')
        for index, op in enumerate(item.get('effects', [])):
            kind = op['op']
            if kind == 'mana':
                self.release([(f'{self.action}:{self.step}:{index}', op['kind'], op['amount'])],
                             op.get('uses', []))
            elif kind == 'life':
                self.life(op['delta'], op.get('player', 'actor'))
            else:
                ref = op['object']
                need(self.s['generations'][ref] == refs[ref], 'STALE_EFFECT')
                if kind == 'move':
                    self.change(ref, kind, origin=op['from'], **{k: v for k, v in op.items() if k != 'op'})
                    # One authored effect sequence may track its own moves.
                    refs[ref] += 1
                else:
                    self.change(ref, kind, **{k: v for k, v in op.items() if k == 'controller'})

    def branches(self):
        # A gap belongs to this staged payment or selection. Report every
        # distinct cause without publishing the transaction or unwinding
        # the caller's iterator over independent variants.
        if self.listener_gaps:
            for gap in sorted(self.listener_gaps):
                yield None, gap
            return
        s = self.s
        s['terminal'] = any(s[k] is not None and s[k] <= 0 for k in ('life', 'opponent_life'))
        groups = [([x, None] if self.d.listeners[x['action']].get('optional') else [x])
                  for x in self.pending if not s['terminal']]
        for subset in product(*groups):
            active = [x for x in subset if x]
            if len(active) > 1 and self.d.order == 'unknown':
                yield None, ('ORDER_REQUIRED', 'UNRESOLVED')
                continue
            if len(s['stack']) + len(active) > 12:
                yield None, ('STACK_LIMIT', 'REFUSED')
                continue
            orders = permutations(active) if self.d.order == 'choice' else (active,)
            for order in orders:
                stack = s['stack'] + list(reversed(order))
                yield dict(s, stack=stack), [x['id'] for x in order]
