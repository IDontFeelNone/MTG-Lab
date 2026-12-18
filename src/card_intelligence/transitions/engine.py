"""Generate legal declared steps. Audit mode follows only the offered decision."""
from itertools import product

from ..candidate_mana_costs import _prefix
from ..mana_qualification.evaluation import _lower
from ..procedures import costs, population
from ..state_mana import model as m
from . import payment, state
from .state import Blocked, Stage, known, need, reference, target_check, terms


def eligible(d, s, a):
    key, ref = a['id'], a['object']
    need(s['counts'].get(key, 0) < a.get('limit', 1), 'USE_LIMIT')
    need(all(k in s['counts'] for k in a.get('requires', [])), 'PREREQUISITE')
    if 'respond_to' in a:
        need(s['stack'] and s['stack'][-1]['action'] == a['respond_to'], 'RESPONSE_WINDOW')
    need(set(a.get('seen', [])) <= set(s['occurred']), 'EVENT_REQUIRED')
    need(set(a.get('after', [])) <= set(s['resolved']), 'RESOLUTION_REQUIRED')
    if a.get('available'):
        pool = state.balances(s)
        need(all(pool[k] >= n for k, n in a['available'].items()), 'BALANCE_REQUIRED')
    cast = a['kind'] == 'cast'
    main = a.get('speed', 'main' if cast else 'priority') == 'main'
    need(not (main and s['stack']), 'STACK_OCCUPIED')
    fields = ('active', 'main', 'priority') if main else ('priority',)
    need(all(d.window[k] != 'NO' for k in fields), 'WINDOW_CLOSED')
    need(reference(s, a) == s['generations'][ref], 'STALE_ORIGIN')
    obj = next(o for o in s['objects'] if o['id'] == ref)
    need(known(obj.get('zone'), 'ZONE') == ('hand' if cast else 'battlefield'), 'ORIGIN_ZONE')
    field = 'owner' if cast else 'controller'
    need(known(obj.get(field), field.upper()) == d.actor, 'ORIGIN_' + field.upper())
    if any(d.window[k] == 'UNKNOWN' for k in fields):
        raise Blocked('WINDOW_FACTS', 'UNRESOLVED')
    return obj


def payments(tx, a, cost, run, claim):
    reserve = tx.d.obj.get('reserve', {})
    lots = [lot if lot['kind'] in a.get('spend', m.KINDS) else dict(lot, uses=[':blocked'])
            for lot in tx.s['pool']]
    args = lots, a['id'], cost, reserve
    if claim is not None:
        plan, steps = payment.rebuild(*args, claim['payment'])
        tx.checks[a['id']]['funding'] = steps
        yield plan
    else:
        found = False
        for plan in payment.options(*args, run.tick):
            found = True
            yield plan
        need(found, 'PAYMENT_SHORTAGE')


def increment(s, key):
    count = s['counts'][key] = s['counts'].get(key, 0) + 1
    return count


def production(tx, a, run, claim):
    key, ref = a['id'], a['object']
    d = tx.d
    eligible(d, tx.s, a)
    tx.action = key
    checks = tx.checks[key] = {}
    if 'condition' in a:
        checks['gate'] = terms(d, tx.s, a)
    need(not known(tx.objects[ref].get('tapped'), 'TAPPED'), 'ALREADY_TAPPED')
    prefix = _prefix(a['definition']['cost'])
    charge = dict(generic=int(prefix['digits']) if prefix else 0)
    if key in d.timing:
        report = d.timing[key]
        if report['decision'] == 'NEEDS_FACTS':
            raise Blocked('TIMING_FACTS', 'UNRESOLVED')
        need(report['decision'] == 'PAYMENT_TIMING_EXCEPTION_APPLIES', 'PAYMENT_WINDOW')
        checks['timing'] = report
    names = sorted(a['definition']['choices'])
    fixed = a.get('bindings', {})
    alternatives = [[fixed[k]] if k in fixed else a['definition']['choices'][k] for k in names]
    matched = False
    for values in product(*alternatives):
        bindings = dict(zip(names, values))
        if claim is not None and bindings != claim['bindings']:
            continue
        shared = tx.s['shared'].copy()
        linked = [(d.groups[key + ':' + k], v) for k, v in bindings.items()
                  if key + ':' + k in d.groups]
        if any(shared.setdefault(group, v) != v for group, v in linked):
            continue
        matched = True
        run.tick()
        with run.guard():
            # Compute each permitted choice in isolation. A refused alternative
            # cannot invalidate a witness under a different binding.
            snapshot = state.population(tx.s)
            state.check_bounds(snapshot, a['definition'], bindings, d.variables)
            result = population.evaluate(a['definition'], snapshot, bindings, d.variables)
            row, = result['alternatives']
            yield from release(tx, a, row, result, shared, charge, run, claim)
    need(matched, 'SHARED_CHOICE')


def release(tx, a, row, result, shared, charge, run, claim):
    d, key, ref = tx.d, a['id'], a['object']
    checks = tx.checks[key]
    report = d.timing.get(key)
    checks.update(production=row, definition=result['definition_id'], policies=result['policy_ids'])
    for plan in payments(tx, a, charge, run, claim):
        with run.guard():
            branch = tx.fork()
            branch.s['shared'] = shared
            branch.charge(ref, dict(op='tap'))
            branch.spend(plan)
            count = increment(branch.s, key)
            branch.emit('produce', object=ref)
            # Actual, exclusive lot deductions precede all compatible additions.
            # Stage even established lower bounds before reporting uncertainty.
            additions = [(f"{key}:{count}:{c['id']}", c['kind'], _lower(c['trace']))
                         for c in row['components']]
            branch.release(additions, a.get('uses', []))
            if key in d.timing:
                current = report['input']['state']['current_mana_output']
                positive = any(_lower(c['trace']) for c in row['components'])
                if current != 'UNKNOWN' and (positive or row['resolved']):
                    m.require(positive == (current == 'NONZERO'), 'OUTPUT_DECLARATION_MISMATCH')
            if not row['resolved']:
                raise Blocked('PRODUCTION_FACTS', 'UNRESOLVED')
            yield branch, dict(action=key, payment=plan['assignments'], bindings=row['bindings'],
                               costs=[ref])


def windows(tx, a, run, claim):
    if claim is None or 'during' not in claim:
        yield tx, {}
    for key in sorted(tx.d.timing):
        source = tx.d.actions[key]
        if source['during'] != a['id']:
            continue
        if claim is not None and claim.get('during', {}).get('action') != key:
            continue
        with run.guard():
            given = None if claim is None else claim['during']
            for branch, sub in production(tx.fork(), source, run, given):
                branch.action = a['id']
                yield branch, dict(during=sub)


def action(tx, a, run, claim):
    obj = eligible(tx.d, tx.s, a)
    targets = [dict(t, generation=reference(tx.s, t)) for t in a.get('targets', [])]
    if 'select' not in a:
        yield from selected(tx, a, run, claim, obj, targets)
        return
    pick = a['select']
    for name in pick['candidates']:
        if claim is not None and claim.get('selected') != name:
            continue
        with run.guard():
            run.tick()
            target = dict(object=name, zone=pick['zone'], where=pick['where'], generation=0)
            for paid, row in selected(tx.fork(), a, run, claim, obj, targets + [target]):
                yield paid, dict(row, selected=name)


def selected(tx, a, run, claim, obj, targets):
    d, key, ref = tx.d, a['id'], a['object']
    locked = terms(d, tx.s, a) if 'condition' in a or 'surcharge' in a else dict(surcharge=dict(value=0))
    tx.checks[key] = dict(targets=target_check(d, tx.s, key, targets), terms=locked)
    cast = a['kind'] == 'cast'
    tokens = obj.get('mana_cost') if cast else a.get('cost', [])
    # Derive the bounded occurrence choices independently of the dynamic
    # price, just as in structural validation. A numeric hybrid mode can
    # exceed the generic ceiling while its colored sibling remains payable.
    choices = costs.options(tokens, a.get('modes', {}), {}, dict(value=0))
    modes = []
    for choice in choices:
        if claim is not None and choice['modes'] != claim['modes']:
            continue
        with run.guard():
            mode, = costs.options(tokens, choice['modes'], d.variables, locked['surcharge'])
            modes.append(mode)
    if not modes:
        return
    refs = tx.capture(a)
    if cast:
        tx.change(ref, 'cast', origin='hand', to='stack')
    generation = tx.s['generations'][ref]
    clauses = a.get('extra', [])
    for base, extra in windows(tx, a, run, claim):
        for selection in product(*(c['objects'] for c in clauses)):
            if claim is not None and list(selection) != claim['costs']:
                continue
            with run.guard():
                run.tick()
                charged = base.fork()
                for selected, clause in zip(selection, clauses):
                    charged.charge(selected, clause)
                if a.get('pay_life'):
                    charged.life(-a['pay_life'], cost=True)
                for mode in modes:
                    with run.guard():
                        if mode['unsupported']:
                            raise Blocked(mode['unsupported'][0], 'UNSUPPORTED')
                        if mode['pending']:
                            reason = mode['pending'][0]
                            raise Blocked(reason, 'UNSUPPORTED' if reason.endswith('_UNSUPPORTED')
                                          else 'UNRESOLVED')
                        charged.checks[key]['cost'] = mode
                        for plan in payments(charged, a, mode['known'], run, claim):
                            with run.guard():
                                paid = charged.fork()
                                paid.spend(plan)
                                increment(paid.s, key)
                                paid.emit(a['kind'], object=ref, source_generation=generation)
                                if a.get('stack', cast):
                                    paid.s['stack'].append(dict(
                                        id=f'a{tx.step}:{key}', action=key, kind=a['kind'],
                                        object=ref, generation=generation, targets=targets, refs=refs))
                                else:
                                    paid.apply(a, refs.copy())
                                yield paid, dict(action=key, payment=plan['assignments'],
                                                 costs=list(selection), modes=mode['modes'], **extra)


def resolve(tx):
    d, s = tx.d, tx.s
    if d.passes == 'unknown':
        raise Blocked('PASS_FACTS', 'UNRESOLVED')
    need(d.passes == 'both', 'OTHER_PRIORITY' if d.passes == 'actor_only' else 'NO_PASSES')
    entry = s['stack'].pop()
    key, ref = entry['action'], entry['object']
    item = d.listeners.get(key) or d.actions[key]
    if item.get('retain_source'):
        obj = tx.objects[ref]
        need(s['generations'][ref] == entry['generation'] and obj['zone'] == 'battlefield'
             and known(obj.get('controller'), 'CONTROLLER') == d.actor, 'SOURCE_DEPARTED')
    tx.checks[key] = dict(recheck=target_check(d, s, key, entry.get('targets', [])))
    tx.apply(item, entry['refs'])
    if entry['kind'] == 'cast':
        tx.change(ref, 'resolve', origin='stack', to='graveyard')
    tx.emit('resolve', entry=entry['id'])
    if key not in s['resolved']:
        s['resolved'].append(key)
    yield tx, dict(resolve=entry['id'])


def edges(d, s, step, run, claim=None):
    keys = sorted(d.actions.keys() - d.timing.keys(),
                  key=lambda k: (k not in d.obj['required'], k))
    if s['stack']:
        keys.insert(0, None)
    for key in keys:
        if claim is not None and key != claim.get('action'):
            continue
        run.tick()
        run.action = key or 'pass_pair'
        with run.guard():
            if key is None:
                variants = resolve(Stage(d, s, step, s['stack'][-1]['action']))
            else:
                a = d.actions[key]
                generate = production if a['kind'] == 'produce' else action
                variants = generate(Stage(d, s, step, key), a, run, claim)
            for tx, decision in variants:
                # A local refusal must not close the generator that owns
                # the next candidate. Global search stops escape guard().
                with run.guard():
                    for after, outcome in tx.branches():
                        run.tick()
                        if after is None:
                            if claim is None:
                                run.fail(*outcome)
                            continue
                        full = dict(decision, listeners=outcome)
                        if claim is None or full == claim:
                            yield full, after, tx
