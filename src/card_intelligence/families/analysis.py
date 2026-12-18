"""Observations on reconstructed histories and bounded alternative futures."""
from copy import copy

from card_rules_pilot import contract
from ..state_mana import model as m
from ..transitions import schema, state
from . import domain, graph


def pending_shape(s):
    # Only for recurrence diagnostics. Ignore audit serials, never lot IDs,
    # stack order, object links, payment totals, generations or bindings.
    return dict(s, stack=[{k: v for k, v in row.items() if k not in ('id', 'cause')}
                          for row in s['stack']])


def observations(q, plan, history):
    path = plan['decisions']
    states = [q.origin] + [s for s, _ in history]
    labels = [domain.label(s, row) for s, row in zip(states, path)]
    prior = {}
    trace, repeats = [], []
    for i, (s, events) in enumerate(history, 1):
        row = path[i-1]
        repeat = (labels[i-1], 'resolve' in row)
        trace.append(dict(step=i, decision=row, events=events,
                          before_id=state.digest(states[i-1]), after_id=state.digest(s),
                          pool=s['pool'], generations=s['generations'], life=s['life'],
                          pending=[item['id'] for item in s['stack']]))
        if repeat in prior:
            j = prior[repeat]
            was = states[j]
            before, now = state.balances(was), state.balances(s)
            delta = {k: now[k] - before[k] for k in m.KINDS}
            generations = sorted(k for k, v in was['generations'].items()
                                 if v != s['generations'][k])
            life = None if s['life'] is None else s['life'] - was['life']
            changes = list(delta.values()) + [life or 0]
            same = (pending_shape(s) == pending_shape(was)
                    and not any(j < n <= i for n in plan['reached'])
                    and j >= len(q.prefix))
            repeats.append(dict(earlier=j, now=i, label=repeat[0], delta=delta,
                                life_delta=life, generations=generations,
                                same_boundary=same, same_objects=s['objects'] == was['objects'],
                                gain=max(changes) > 0, depletion=min(changes) < 0,
                                remaining=q.limit-i, next=labels[i] if i < len(labels) else None))
        prior[repeat] = i
    return dict(trace=trace, repetitions=repeats, infinite_claim=False, verified=True,
                plan_id=plan['id'], final=plan['final'], reached=plan['reached'])


def divergence(left, right):
    for i, (x, y) in enumerate(zip(left, right), 1):
        if x != y:
            return i
    return min(len(left), len(right)) + 1


def tails(seed, plan, targets, horizon, settled):
    # Preserve the exact prefix. Each named action must occur *again* if
    # already committed. No action can have an eleventh use under V1.
    counts = plan['final']['counts']
    times = {k: counts.get(k, 0) + 1 for k in targets}
    if max(times.values()) > schema.MAX_DEPTH:
        return dict(status='INFEASIBLE', complete=True, count=0, reason='USE_LIMIT')
    # The seed was validated once inside this call. Its declarations are
    # immutable during search. Only replace path-local fields on a new view.
    q = copy(seed)
    spec = dict(times=times, settled=settled)
    q.start = plan['final']
    q.prefix = plan['decisions']
    q.limit = horizon
    q.domains = [domain.stage_domain(q.base, spec)]
    q.specs, q.explicit = [spec], True
    q.id = contract.identity('mechanical-opportunity-v1', dict(
        source=q.id, prefix=plan['id'], horizon=horizon, objective=spec), 'input_id')
    r = graph.Builder(q, True).build()
    result = {k: r[k] for k in ('status', 'complete', 'count', 'mandatory', 'gaps',
                              'stop', 'obstacles', 'evaluated', 'work')}
    if r['found']:
        # Exact prefix was already reconstructed by compare. Replay the tail
        # directly and expose one concrete route per positive cell.
        witness, _ = domain.reconstruct(q, graph.select(r, 0))
        result.update(suffix=witness['decisions'][len(q.prefix):],
                      final_id=state.digest(witness['final']))
    return result


def compare(request, options, horizon, settled):
    """Compare separate continuations and one joint objective on the same prefix."""
    seed = domain.Question(request)
    schema.number(horizon, seed.limit, domain.MAX_HORIZON)
    m.require(type(options) is list and 2 <= len(options) <= 3
              and all(type(k) is str and k in seed.base.actions for k in options)
              and len(options) == len(set(options)) and type(settled) is bool,
              'INVALID_OPTIONS')
    graph0 = graph.Builder(seed, True).build()
    rows, differences = [], []
    complete = graph0['complete'] and graph0['found'] <= 8
    for i in range(min(graph0['found'], 8)):
        plan, _ = domain.reconstruct(seed, graph.select(graph0, i))
        single = {k: tails(seed, plan, [k], horizon, settled) for k in options}
        joint = tails(seed, plan, options, horizon, settled)
        complete = complete and joint['complete'] and all(r['complete'] for r in single.values())
        possible = [k for k in options if single[k]['status'] == 'FEASIBLE']
        excluded = [k for k in options if single[k]['status'] == 'INFEASIBLE']
        for j, earlier in enumerate(rows):
            lost = sorted(set(earlier['possible']) & set(excluded))
            gained = sorted(set(earlier['excluded']) & set(possible))
            if lost or gained:
                differences.append(dict(left=j, right=i, lost=lost, gained=gained,
                                        first_difference=divergence(earlier['path'], plan['decisions'])))
        rows.append(dict(path=plan['decisions'], plan_id=plan['id'], score=plan['score'],
                         retained=plan['final']['pool'], possible=possible, excluded=excluded,
                         separate=single, joint=joint))
    # Only a complete panel can prove that no other checkpoint history
    # sharing this initial segment preserves the opportunity.
    if complete:
        for row in rows:
            lost_at = {}
            for label in row['excluded']:
                preserving = [other for other in rows if label in other['possible']]
                if preserving:
                    lost_at[label] = max(divergence(row['path'], other['path'])
                                         for other in preserving)
            row['lost_at'] = lost_at
    return dict(options=list(options), horizon=horizon, settled=settled, complete=complete,
                prefixes=rows, prefix_count=graph0['count'], differences=differences,
                prefix_stop=graph0['stop'], prefix_status=graph0['status'],
                prefix_gaps=graph0['gaps'], truncated=graph0['found'] > 8,
                all_separately=any(len(x['possible']) == len(options) for x in rows) or
                (False if complete else None),
                jointly=any(x['joint']['status'] == 'FEASIBLE' for x in rows) or
                (False if complete else None))
