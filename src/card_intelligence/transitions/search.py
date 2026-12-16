"""Finite first-hit histories. No merging, assumed passes or optimistic witnesses."""
from collections import Counter
import hashlib
from contextlib import contextmanager

from card_rules_pilot import contract
from ..planning.search import MAX_PLAN_BYTES, MAX_PLAN_NODES, _nodes
from ..state_mana import model as m
from . import engine, state
from .schema import Domain, VERSION

MAX_WORK = 32768


class Stop(Exception):
    """A search horizon imposed by the evaluator, never a negative answer."""


class Run:
    def __init__(self, audit=False):
        self.audit, self.work, self.evaluated = audit, 0, 0
        self.obstacles, self.gaps, self.recurrences = Counter(), Counter(), Counter()
        self.samples, self.cuts, self.repeats, self.plans = [], [], [], []
        self.size = self.nodes = 0
        self.action, self.path = 'objective', []

    def tick(self):
        if self.work == MAX_WORK:
            raise Stop('WORK_LIMIT')
        self.work += 1

    def fail(self, reason, status='INFEASIBLE'):
        if self.audit:
            raise m.Invalid('INVALID_WITNESS')
        if status != 'INFEASIBLE':
            self.gaps[status] += 1
        self.obstacles[reason] += 1
        if len(self.samples) < 16 and self.obstacles[reason] == 1:
            self.samples.append(dict(prefix=[x.get('action', x.get('resolve')) for x in self.path],
                                     attempted=self.action, status=status, reason=reason,
                                     committed=False))

    @contextmanager
    def guard(self):
        try:
            yield
        except state.Blocked as exc:
            self.fail(exc.reason, exc.status)
        except m.Invalid as exc:
            if self.audit:
                raise
            self.fail(exc.code, 'REFUSED')

    def retain(self, plan):
        self.size += len(contract.canonical(plan))
        self.nodes += _nodes(plan)
        if self.size > MAX_PLAN_BYTES or self.nodes > MAX_PLAN_NODES:
            raise Stop('WITNESS_STORAGE_LIMIT')
        self.plans.append(plan)


def goal(d, s):
    obj = d.obj
    if ((s['stack'] and obj.get('settled', True))
            or ('terminal' in obj and obj['terminal'] != s['terminal'])
            or not set(obj['required']) <= s['counts'].keys()
            or not set(obj.get('resolved', [])) <= set(s['resolved'])
            or not set(obj.get('events', [])) <= set(s['occurred'])
            or any(s['counts'].get(k, 0) < n for k, n in obj.get('times', {}).items())):
        return False
    amounts = state.balances(s)
    if any(amounts[k] < n for k, n in obj.get('mana', {}).items()):
        return False
    if 'life_min' in obj and state.known(s['life'], 'LIFE') < obj['life_min']:
        return False
    if 'condition' in obj:
        try:
            state.terms(d, s, obj)
        except state.Blocked as exc:
            if exc.status == 'INFEASIBLE':
                return False
            raise
    return True


def winner(d, path, s):
    actions = []
    for decision in path:
        if 'during' in decision:
            actions.append(decision['during']['action'])
        if 'action' in decision:
            actions.append(decision['action'])
    scores = dict(actions=len(actions), spent=s['spent'], steps=len(path),
                  max_remaining=-sum(state.balances(s).values()))
    plan = dict(order=actions, decisions=path, final=s,
                score=[scores[k] for k in d.obj.get('rank', [])])
    return dict(plan, id=contract.identity('mechanical-transition-witness-v1',
                                         dict(input=d.input_id, plan=plan), 'id'))


def exclusion(d, s):
    """Forget ordering, routes, generic costs and taps to overestimate supply.
    Restrict this proof to total static outputs and ordinary fixed demands.
    """
    if (d.listeners or d.timing or s['stack'] or 'condition' in d.obj
            or 'life_min' in d.obj or 'UNKNOWN' in d.window.values()):
        return
    supply = state.balances(s)
    demand = Counter()
    for key, a in d.actions.items():
        if set(a) - {'id', 'kind', 'object', 'uses', 'cost', 'definition', 'speed', 'limit'}:
            return
        obj = d.objects[a['object']]
        if a['kind'] == 'produce':
            definition = a['definition']
            if (definition['cost'] != '{T}' or definition['choices']
                    or type(obj.get('tapped')) is not bool):
                return
            for part in definition['outputs']:
                if part['quantity']['op'] != 'constant':
                    return
                supply[part['kind']] += part['quantity']['value'] * a.get('limit', 1)
        else:
            cost = obj.get('mana_cost') if a['kind'] == 'cast' else a.get('cost', [])
            if type(cost) is not list or any(token[1:-1] not in m.KINDS for token in cost):
                return
            count = max(int(key in d.obj['required']), d.obj.get('times', {}).get(key, 0))
            for token in cost:
                demand[token[1]] += count
        if any(type(obj.get(f)) is not str for f in
               ('zone', 'owner' if a['kind'] == 'cast' else 'controller')):
            return
    if max(supply.values(), default=0) <= m.MAX_QUANTITY:
        for kind in m.KINDS:
            if demand[kind] > supply[kind]:
                return dict(rule='FIXED_KIND_DEFICIT', kind=kind, demand=demand[kind],
                            optimistic=supply[kind], input_id=d.input_id)


def domain(request):
    d = Domain(request)
    d.input_id = contract.identity(VERSION, request, 'input_id')
    return d


def verify_cut(request, certificate):
    d = domain(request)
    expected = exclusion(d, state.initial(d))
    m.require(expected and contract.canonical(m.own(certificate)) == contract.canonical(expected),
              'INVALID_EXCLUSION')
    return True


def recurrence(s, trail, run):
    """Observe recurring pending obligations, never use this to skip a path.
    Listener entry and event serials affect the audit trail only. No operation
    reads their serial numbers. Keep all object references and spent lots.
    """
    if not s['stack'] or s['stack'][-1]['kind'] != 'listener':
        return trail
    stack = [{k: v for k, v in row.items() if k not in ('id', 'cause')} for row in s['stack']]
    shape = dict(s, stack=stack)
    resources = shape.pop('pool'), shape.pop('life'), shape.pop('opponent_life')
    for depth, earlier, prior in reversed(trail):
        if shape == earlier:
            label = 'EQUIVALENT_PENDING' if resources == prior else 'RESOURCE_CHANGING'
            run.recurrences[label] += 1
            if len(run.repeats) < 8:
                run.repeats.append(dict(type=label, earlier=depth, now=len(run.path),
                                        snapshot=state.digest(s)))
            break
    return trail + [(len(run.path), shape, resources)]


def visit(d, s, path, trail, run):
    run.path, run.action = path, 'objective'
    with run.guard():
        if goal(d, s):
            run.retain(winner(d, path, s))
            return
        if s['terminal']:
            run.fail('TERMINAL')
            return
        trail = recurrence(s, trail, run)
        if len(path) >= d.obj['depth']:
            run.fail('DECLARED_DEPTH')
            return
        for decision, after, _ in engine.edges(d, s, len(path) + 1, run):
            if run.evaluated == d.obj['budget']:
                raise Stop('SEARCH_BUDGET')
            run.evaluated += 1
            previous = run.action
            visit(d, after, path + [decision], trail, run)
            run.path, run.action = path, previous


def reserved(d, s):
    return all(lot['amount'] >= d.obj.get('reserve', {}).get(lot['id'], 0) for lot in s['pool'])


def compute(request, *, prune=True):
    m.require(type(prune) is bool, 'INVALID_SEARCH_MODE')
    d, run = domain(request), Run()
    start = state.initial(d)
    stop = None
    try:
        if not reserved(d, start):
            run.fail('INITIAL_RESERVE')
        elif prune and (cut := exclusion(d, start)):
            run.cuts.append(cut)
            run.fail(cut['rule'])
        else:
            visit(d, start, [], [], run)
    except Stop as exc:
        stop = str(exc)
    complete = not stop and not run.gaps
    score = min((p['score'] for p in run.plans), default=None)
    if run.plans:
        status = 'FEASIBLE'
    elif stop:
        status = 'INCOMPLETE'
    elif run.gaps:
        status = next(k for k in ('REFUSED', 'UNSUPPORTED', 'UNRESOLVED') if k in run.gaps)
    else:
        status = 'INFEASIBLE'
    return dict(status=status, complete=complete, stop=stop, evaluated=run.evaluated,
                work=run.work, input_id=d.input_id, gaps=dict(run.gaps), prune=prune,
                plans=run.plans, best=[p['id'] for p in run.plans if complete and p['score'] == score],
                obstacles=dict(run.obstacles), samples=run.samples, cuts=run.cuts,
                recurrences=dict(run.recurrences), examples=run.repeats,
                scope='FIRST_HIT_WITHIN_DECLARED_DEPTH', infinite_claim=False)


def verify(request, plan):
    """One direct path, no matching, optimization or exclusion."""
    plan = m.own(plan, m.REPORT_BYTES)
    d, run = domain(request), Run(audit=True)
    s = state.initial(d)
    m.require(type(plan) is dict and type(plan.get('decisions')) is list
              and len(plan['decisions']) <= d.obj['depth'] and reserved(d, s), 'INVALID_WITNESS')
    path, trace = [], []
    try:
        for i, claim in enumerate(plan['decisions'], 1):
            m.require(type(claim) is dict and not s['terminal'] and not goal(d, s), 'INVALID_WITNESS')
            edge = next(engine.edges(d, s, i, run, claim), None)
            m.require(edge is not None, 'INVALID_WITNESS')
            decision, after, tx = edge
            points = (['pass_actor', 'pass_other', 'before_resolution', 'resolve_top', 'after_resolution']
                      if 'resolve' in claim else ['lock', 'pay', 'commit', 'enqueue'])
            row = dict(before_id=state.digest(s), after=after, checks=tx.checks, decision=decision,
                       events=tx.events, detected=tx.pending, checkpoints=points)
            # Full reconstruction always runs. Retain bounded receipts
            # for disproportionately large repeated population traces.
            if len(contract.canonical(row['checks'])) > 16384:
                row['checks'] = dict(recomputed_sha256=hashlib.sha256(
                    contract.canonical(row['checks'])).hexdigest())
            trace.append(row)
            path.append(decision)
            s = after
        m.require(goal(d, s) and contract.canonical(plan) == contract.canonical(winner(d, path, s)),
                  'INVALID_WITNESS')
    except (Stop, state.Blocked, KeyError, AttributeError, TypeError) as exc:
        raise m.Invalid('INVALID_WITNESS') from exc
    compact = len(contract.canonical(trace)) > 384 * 1024 or _nodes(trace) > 60000
    if compact:
        trace = [dict(decision=t['decision'], before_id=t['before_id'],
                      after_id=state.digest(t['after']), checkpoints=t['checkpoints'],
                      step_sha256=hashlib.sha256(contract.canonical(t)).hexdigest()) for t in trace]
    return dict(trace=trace, compact=compact, input_id=d.input_id, plan_id=plan['id'], verified=True)
