"""Conditional two-participant procedure over native transactions, never a game session.

Every external condition, including the opponent response and the outcome
of any intervening target change, must be supplied. Only the five listed
retained descriptors are carried into the analytical record.
"""
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import re

from card_intelligence import mana_window as window
from card_intelligence.families import reports
from card_intelligence.transitions import payment, schema, state
from card_intelligence.transitions.state import Blocked, Stage, need, known
from card_rules_pilot import contract, land_context

VERSION = 'conditional-priority-procedure-v1'
CONTEXT = 'sha256:59eb902055e8f597f9b0761ac176ad37406365c53a87098e3dcf621a1c5df478'
MANA = ('W', 'U', 'B', 'R', 'G', 'C')
OPEN = ('activation permission and effective characteristics', 'legal targets and restrictions',
        'complete costs and payment timing', 'priority and response legality',
        'trigger placement, replacements, prevention and resolution',
        'state-based actions, real game rollback and execution approval')


def _implementation():
    return contract.identity(VERSION, dict(native=reports.implementation_identity(),
        procedure=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()), 'id')


_LOADED = _implementation()


def _require(ok):
    if not ok:
        raise ValueError('invalid procedure declaration')


def _evidence():
    # Re-open only the retained metadata route. No Card acquisition or source path.
    context = land_context.read_context(Path('reference-reviews'))
    _require(context['retained_rules']['context_id'] == CONTEXT)
    facts = context['rule_facts']
    props = window._propositions(facts)
    criteria = facts['605.1a']['rule']['semantic_distinctions']
    _require(criteria['all_criteria_required'] and criteria['requires_target'] is False
             and criteria['ability_kind'] == 'ACTIVATED' and criteria['could_add_mana_to_player_pool_on_resolution']
             and criteria['classification_distinct_from_activation_eligibility'])
    ids = {k: facts[k]['rule']['rule_id'] for k in ('605.1a', *dict(window.RULE_IDS))}
    _require(all(ids[k] == v for k, v in window.RULE_IDS))
    return props, ids


def _domain(q):
    required = {'sources', 'utility', 'target', 'eligible', 'priority', 'steps'}
    _require(type(q) is dict and required <= q.keys() <= required | {
        'pool', 'target_tapped', 'target_mana', 'target_on_tap_damage', 'target_immediate_damage', 'life', 'opponent_life'})
    _require(type(q['sources']) is list and 1 <= len(q['sources']) <= 8)
    _require(all(v is None or type(v) is bool for v in (q['eligible'], q['priority'])))
    _require(type(q.get('target_tapped', False)) is bool)
    _require(q.get('target_mana', 'C') in (*MANA, None))
    for field in ('life', 'opponent_life', 'target_on_tap_damage', 'target_immediate_damage'):
        if field in q:
            schema.number(q[field], 1)
    target = q['target']
    by_id = {}
    for row in q['sources']:
        _require(type(row) is dict and {'id', 'mana'} <= row.keys() <= {
            'id', 'mana', 'uses', 'tapped', 'price', 'allocation', 'amount', 'on_tap_damage', 'immediate_damage'})
        _require(type(row['id']) is str and row['id'] not in by_id and row['mana'] in MANA)
        _require(type(row.get('tapped', False)) is bool)
        uses = row.get('uses', [])
        _require(type(uses) is list and all(k in ('fund', 'activate', 'spend') for k in uses)
                 and len(uses) == len(set(uses)))
        for k in ('on_tap_damage', 'immediate_damage'):
            if k in row:
                schema.number(row[k], 1)
        schema.number(row.get('price', 0))
        if row.get('amount', 1) is not None:
            schema.number(row.get('amount', 1))
        if 'allocation' in row:
            parts = row['allocation']
            _require(type(parts) is dict and 1 <= len(parts) <= 24)
            for value in parts.values():
                schema.number(value, 1)
            _require(sum(parts.values()) == row.get('price'))
        by_id[row['id']] = row
    _require(all(type(k) is str and re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,30}', k)
                 for k in [target, *by_id]))
    _require(target not in by_id and type(q['utility']) is str and q['utility'] in by_id)
    allowed = {'pass:A', 'pass:B', 'respond:B', 'resolve', 'replace', 'invalidate'}
    allowed.update(f'{op}:{k}' for op in ('produce', 'activate', 'spend') for k in by_id)
    initial_pool = q.get('pool', [])
    _require(type(initial_pool) is list and len(initial_pool) <= 24)
    for lot in initial_pool:
        _require(type(lot) is dict and type(lot.get('id')) is str and
                 re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,30}', lot['id'])
                 and lot['id'] not in by_id and lot['id'] != target)
        allowed.update(f"{op}:{lot['id']}" for op in ('spend', 'activate'))
    _require(type(q['steps']) is list and len(q['steps']) <= 32 and
             all(type(x) is str and x in allowed for x in q['steps']))
    objects = [dict(id=k, zone='battlefield', controller='A', tapped=row.get('tapped', False))
               for k, row in sorted(by_id.items())]
    objects.append(dict(id=target, zone='battlefield', controller='B', tapped=q.get('target_tapped', False)))
    domain = schema.Domain(dict(version=schema.VERSION, actor='A', state=dict(objects=objects),
        life=q.get('life', 20), opponent_life=q.get('opponent_life', 20), pool=initial_pool,
        actions=[dict(kind='activate', id='activate', object=q['utility'], cost=['{1}'], stack=True),
                 dict(kind='activate', id='spend', object=q['utility']),
                 dict(kind='activate', id='fund', object=q['utility'])],
        objective=dict(required=['activate'], depth=1, budget=32)))
    return domain, by_id


def _option(s, q):
    # The option concerns mana already held. A producer yet to be used is separate.
    utility = next(o for o in s['objects'] if o['id'] == q['utility'])
    if (s['terminal'] or utility['tapped'] or s['holder'] in ('B', 'resolution', 'closed')
            or s['eligible'] is False or not any(lot['amount'] and
                (not lot['uses'] or 'activate' in lot['uses']) for lot in s['pool'])):
        return False
    if s['eligible'] is None or s['holder'] is None:
        return None
    return True


def _view(s, q):
    return dict(s, lots=sorted(lot['id'] for lot in s['pool'] if lot['amount']),
                tapped=sorted(o['id'] for o in s['objects'] if o['tapped']),
                option=_option(s, q), resolved=s['outcome'])


def _pay(tx, lot_id, op):
    lots = tx.s['pool']
    lot = next((l for l in lots if l['id'] == lot_id and l['amount']), None)
    need(lot, 'NO_LOT')
    need(not lot['uses'] or op in lot['uses'], 'RESTRICTED_LOT')
    chosen = dict(action=op, lot=lot_id, kind=lot['kind'], amount=1, requirement='generic')
    plan, _ = payment.rebuild(lots, op, {'generic': 1}, {}, [chosen])
    tx.spend(plan)
    tx.checks['payment'] = chosen


def _tap(tx, ref, damage):
    # Observation records the tap immediately. Pending consequences are put
    # above the originating entry, only after the complete step succeeds.
    tx.change(ref, 'tap')
    if damage:
        tx.s['stack'].append(dict(kind='trigger', amount=damage, source=ref,
                                  player=tx.objects[ref]['controller'], cause=tx.events[-1]['id']))


def _fund(tx, row):
    # A sole matching payment is deterministic. Multiple exact lot matrices
    # require a supplied choice. The pending output has no payment edge.
    price = row.get('price', 0)
    if not price:
        return
    lots, cost = tx.s['pool'], {'generic': price}
    if 'allocation' in row:
        active = {lot['id']: lot for lot in lots}
        assignments = []
        for label, amount in sorted(row['allocation'].items()):
            lot = active.get(label)
            need(lot and lot['amount'] >= amount, 'FUNDING_SHORTAGE')
            need(not lot['uses'] or 'fund' in lot['uses'], 'RESTRICTED_LOT')
            assignments.append(dict(action='fund', lot=label, amount=amount,
                                    kind=lot['kind'], requirement='generic'))
    else:
        matches = payment.options(lots, 'fund', cost, {}, lambda: None)
        first = next(matches, None)
        need(first, 'FUNDING_SHORTAGE')
        if next(matches, None) is not None:
            raise Blocked('FUNDING_CHOICE_REQUIRED', 'UNRESOLVED')
        assignments = first['assignments']
    plan, _ = payment.rebuild(lots, 'fund', cost, {}, assignments)
    tx.spend(plan)
    tx.checks['funding'] = assignments


def _produce(tx, ref, row, props, opponent=False):
    need(not tx.objects[ref]['tapped'], 'ALREADY_TAPPED')
    kind = known(row['mana'], 'MANA')
    context = window.hypothetical_context(classification='ACTIVATED_MANA', stack_use='NO',
        priority_opportunity='YES', held_priority_before_activation='YES',
        activation_resolved='YES', same_ability_unresolved='NO', payment_opportunity='ABSENT')
    findings = window.evaluate_propositions(props, context)['findings']
    applied = [r['key'] for r in findings if r['consequence_established']]
    _require({'ordinary-priority-opportunity', 'no-stack-immediate-resolution',
              'post-resolution-priority-return'} <= set(applied))
    tx.checks['applicable'] = applied
    _fund(tx, row)
    amount = known(row.get('amount', 1), 'PRODUCTION')
    tx.emit('activate', object=ref)
    _tap(tx, ref, row.get('on_tap_damage'))
    if opponent:
        tx.s['opponent_mana'] += 1
        label = f"{ref}:{tx.s['generations'][ref]}"
        tx.s['opponent_lots'].append(dict(id=label, kind=kind, amount=1))
        tx.emit('mana', lot=label, kind=kind, amount=1, player='B')
    else:
        tx.release([(ref, kind, amount)], row.get('uses', []))
    if row.get('immediate_damage'):
        tx.life(-row['immediate_damage'], 'opponent' if opponent else 'actor')
    tx.emit('resolve', object=ref)


def _advance(tx, q, rows, props):
    s, target, utility = tx.s, q['target'], q['utility']
    op, _, ref = tx.action.partition(':')
    stack = s['stack']
    need(not s['terminal'], 'CHECKPOINT_STOP')
    if op == 'pass':
        need(stack, 'EMPTY_STACK')
        need(s['holder'] == ref, 'WRONG_PRIORITY')
        s['passes'].append(ref)
        s['holder'] = 'resolution' if len(s['passes']) == 2 else ('A' if ref == 'B' else 'B')
        return
    if op == 'resolve':
        need(stack and s['holder'] == 'resolution', 'PASSES_REQUIRED')
        item = stack.pop()
        tx.emit('resolve', cause=item['cause'])
        if item['kind'] == 'trigger':
            tx.life(-item['amount'], 'actor' if item['player'] == 'A' else 'opponent')
        elif item['generation'] != s['generations'][target] or not s['eligible']:
            s['outcome'] = 'TARGET_LOST'
        elif tx.objects[target]['tapped']:
            s['outcome'] = 'ALREADY_TAPPED'
        else:
            _tap(tx, target, q.get('target_on_tap_damage'))
            s['outcome'] = 'TAPPED'
        s.update(holder='A', passes=[])
        return
    if op in ('invalidate', 'replace'):
        need(any(item['kind'] == 'tap' for item in stack), 'NO_TARGETED_ENTRY')
        need(s['holder'] != 'resolution', 'PASSES_FINAL')
        if op == 'replace':
            tx.change(target, 'move', origin='battlefield', to='hand')
            tx.change(target, 'move', origin='hand', to='battlefield', tapped=False, controller='B')
        else:
            s['eligible'] = False
        s['passes'] = []
        return
    if op == 'respond':
        need(stack and s['holder'] == 'B', 'RESPONSE_WINDOW')
        _produce(tx, target, dict(mana=q.get('target_mana', 'C'),
                                  on_tap_damage=q.get('target_on_tap_damage'),
                                  immediate_damage=q.get('target_immediate_damage')), props, True)
    else:
        need(known(s['holder'], 'PRIORITY') == 'A', 'WRONG_PRIORITY')
        if op == 'produce':
            _produce(tx, ref, rows[ref], props)
        elif op == 'spend':
            _pay(tx, ref, op)
        else:
            need(known(s['eligible'], 'TARGET') is True, 'INELIGIBLE_TARGET')
            need(not tx.objects[utility]['tapped'], 'ALREADY_TAPPED')
            _pay(tx, ref, op)
            tx.emit('activate', object=utility, target=target)
            stack.append(dict(kind='tap', target=target, generation=s['generations'][target],
                              cause=tx.events[-1]['id']))
            _tap(tx, utility, rows[utility].get('on_tap_damage'))
    s['passes'] = []


def evaluate(request):
    q = json.loads(contract.owned(request, limit=8192))
    domain, rows = _domain(q)
    props, ids = _evidence()
    _require(_implementation() == _LOADED)
    holder = {True: 'A', False: 'closed', None: None}[q['priority']]
    current = dict(state.initial(domain), passes=[], holder=holder, eligible=q['eligible'],
                   opponent_mana=0, opponent_lots=[], outcome=None)
    trace, status, reason = [], 'SATISFIED', None
    for step, token in enumerate(q['steps'], 1):
        tx = Stage(domain, current, step, token)
        before = state.digest(current)
        try:
            _advance(tx, q, rows, props)
        except Blocked as error:
            status = 'UNRESOLVED' if error.status == 'UNRESOLVED' else 'REFUSED'
            reason = error.reason
            trace.append(dict(step=token, before=before, after=before, events=[], reason=reason))
            break
        current = tx.s
        current['terminal'] = min(current['life'], current['opponent_life']) <= 0
        trace.append(dict(step=token, before=before, after=state.digest(current), events=tx.events,
                          checks=tx.checks, state=_view(current, q)))
    return contract.seal(VERSION, dict(version=VERSION, request=q, implementation=_LOADED,
        retained_context=CONTEXT, dependencies=ids, trace=trace, status=status, reason=reason,
        state=_view(current, q), unresolved=list(OPEN), legal_activation='NOT_ESTABLISHED',
        real_execution='BLOCKED', scope='CONDITIONAL_DECLARATIONS_ONLY'), 'id')


def replay(request, report, *, expected_id, through=None):
    fresh = evaluate(request)
    _require(fresh['id'] == expected_id)
    contract.exact(report, fresh)
    if through is None:
        return fresh
    _require(type(through) is int and 0 <= through <= len(fresh['trace']))
    return evaluate(dict(request, steps=request['steps'][:through]))
