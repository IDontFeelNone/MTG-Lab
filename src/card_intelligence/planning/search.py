"""Budgeted search and replayable, declaration-relative feasibility claims."""
from collections import Counter

from card_rules_pilot import contract
from ..state_mana import model as m
from .domain import Domain
from .projection import Projection

MAX_PLAN_BYTES = 262144
MAX_PLAN_NODES = 48000
MAX_SAMPLES = 12
_LIMITS = {'QUANTITY_LIMIT', 'ALLOCATION_LIMIT', 'TRACE_LIMIT', 'WORK_LIMIT',
           'EVALUATION_LIMIT', 'STRUCTURE_LIMIT', 'BYTE_LIMIT', 'INVALID_OR_EXCESSIVE_JSON'}


def _nodes(o):
    if type(o) is dict:
        return 1 + sum(map(_nodes, o.values()))
    if type(o) is list:
        return 1 + sum(map(_nodes, o))
    return 1


def _inspect(domain, choice):
    branch = Projection(domain, choice)
    try:
        branch.project()
        status, result = branch.decision()
    except m.Invalid as err:
        if err.code in _LIMITS:
            return branch, 'REFUSED', [err.code]
        if err.code == 'OUTPUT_DECLARATION_MISMATCH':
            return branch, 'REFUSED', [err.code]
        raise
    return branch, status, result


def _identify(plan, input_id):
    return dict(plan, id=contract.identity('mechanical-plan-v1',
                                           dict(input=input_id, witness=plan), 'id'))


def _compute(domain):
    obj = domain.objective
    plans, samples = [], []
    counts, obstacles = Counter(), Counter()
    left_bytes, left_nodes = MAX_PLAN_BYTES, MAX_PLAN_NODES
    input_id = domain.input_id
    stop = None
    visited = 0
    for choice in domain.candidates():
        if visited == obj['budget']:
            stop = 'SEARCH_BUDGET'
            break
        visited += 1
        branch, status, result = _inspect(domain, choice)
        counts[status] += 1
        if status == 'FEASIBLE':
            plan = _identify(result, input_id)
            left_bytes -= len(contract.canonical(plan))
            left_nodes -= _nodes(plan)
            if left_bytes < 0 or left_nodes < 0:
                stop = 'WITNESS_STORAGE_LIMIT'
                break
            plans.append(plan)
        else:
            obstacles.update(set(result))
            if len(samples) < MAX_SAMPLES:
                samples.append(dict(choice, status=status, reasons=sorted(set(result))[:8]))
    if not visited:
        obstacles.update(domain.pruned)
    gaps = [key for key in ('REFUSED', 'UNSUPPORTED', 'UNRESOLVED') if counts[key]]
    complete = not stop and not gaps
    best = []
    if plans:
        status = 'FEASIBLE'
        if complete:
            optimum = min(p['score'] for p in plans)
            best = [p['id'] for p in plans if p['score'] == optimum]
    elif stop:
        status = 'INCOMPLETE'
    elif gaps:
        status = gaps[0] if len(gaps) == 1 else 'INDETERMINATE'
    else:
        status = 'INFEASIBLE'
    return dict(input_id=input_id, status=status, plans=plans, best=best, complete=complete,
                exhausted=stop is None, stop=stop, evaluated=visited,
                withheld=counts['FEASIBLE'] - len(plans), counts=dict(counts),
                excluded_orders=dict(domain.pruned), obstacles=dict(sorted(obstacles.items())),
                examples=samples, rank=obj['rank'])


def compute(request):
    return _compute(Domain(request))


def inspect(request, decision, witness=None):
    """Replay one member, including a positive payment audit independent of search.

    Enumeration checks membership only. For supplied witnesses no matching
    is run to find a feasible assignment. Reconstruct all mechanical inputs
    and validate each edge of the claimed payment directly.
    """
    domain = Domain(request)
    decision = m.own(decision)
    for i, choice in enumerate(domain.candidates()):
        if i >= domain.objective['budget']:
            break
        if choice == decision:
            break
    else:
        raise m.Invalid('NOT_A_CANDIDATE')
    m.require(i < domain.objective['budget'] and choice == decision, 'NOT_A_CANDIDATE')
    if witness is None:
        branch, status, result = _inspect(domain, choice)
    else:
        branch = Projection(domain, choice)
        branch.project()
        m.require(all(c['status'] == 'YES' for c in branch.checks)
                  and not branch.pending and not branch.unsupported, 'UNPROVEN_PREREQUISITE')
        m.require(type(witness) is dict and 'allocation' in witness, 'INVALID_WITNESS')
        status, result = 'FEASIBLE', branch.witness(witness['allocation'])
        current = _identify(result, domain.input_id)
        m.require(contract.canonical(current) == contract.canonical(witness), 'WITNESS_MISMATCH')
    return dict(status=status, decision=decision, result=result, checks=branch.checks,
                production=branch.production, timing=branch.timing, terms=branch.terms,
                demands=branch.demands, known_lots=branch.lots, preserve=branch.preserve, pending=branch.pending,
                unsupported=branch.unsupported, state_after_assumed_steps=branch.state)
