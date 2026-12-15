"""Hypothetical assignment of declared mana lots to an ordered list of costs.

The static one-copy matching in probability.resource_assignment cannot represent
release times or large capacities. Here each positive requirement and each lot
is one vertex, regardless of quantity. No payment or action is performed.
"""
from collections import deque
import re

from ..state_mana.model import Invalid, KINDS, MAX_QUANTITY, require

MAX_LOTS = 72
MAX_DEMANDS = 10
REQUIREMENTS = (*KINDS, 'generic')


def _valid(ok):
    require(ok, 'INVALID_ALLOCATION')


def _identifier(value):
    _valid(type(value) is str and re.fullmatch(r'[a-zA-Z0-9_:-]{1,80}', value))


def _quantity(value):
    _valid(type(value) is int and value >= 0)
    require(value <= MAX_QUANTITY, 'QUANTITY_LIMIT')


def _rows(rows, limit, fields):
    _valid(type(rows) is list)
    require(len(rows) <= limit, 'ALLOCATION_LIMIT')
    seen = set()
    for row in rows:
        _valid(type(row) is dict and len(row) == len(fields) and row.keys() == fields)
        _identifier(row['id'])
        _valid(row['id'] not in seen)
        seen.add(row['id'])
        yield row


def _validate(lots, demands):
    for action in _rows(demands, MAX_DEMANDS, {'id', 'cost'}):
        cost = action['cost']
        _valid(type(cost) is dict and len(cost) <= len(REQUIREMENTS))
        for symbol, amount in cost.items():
            _valid(type(symbol) is str and symbol in REQUIREMENTS)
            _quantity(amount)

    # Batch 0 is initial inventory. Batch i+1 appears after action i.
    batches = [dict.fromkeys(KINDS, 0) for _ in range(len(demands) + 1)]
    for lot in _rows(lots, MAX_LOTS, {'id', 'kind', 'amount', 'after', 'uses'}):
        kind, after, uses = lot['kind'], lot['after'], lot['uses']
        _valid(type(kind) is str and kind in KINDS)
        _valid(type(after) is int and -1 <= after < len(demands))
        _valid(type(uses) is list)
        require(len(uses) <= MAX_DEMANDS, 'ALLOCATION_LIMIT')
        for action_id in uses:
            _identifier(action_id)
        _valid(len(set(uses)) == len(uses))
        _quantity(lot['amount'])
        batch = batches[after + 1]
        batch[kind] += lot['amount']
        _quantity(batch[kind])
    return batches


def _maximize(residual, source, sink):
    """Edmonds-Karp on integer capacities, with stable adjacency order.

    At most 144 vertices and 1,582 forward edges (a lot can feed at most
    two symbols per action). The O(V E²) bound is independent of amounts.
    A reverse edge can release a lot reserved for an earlier generic cost.
    """
    while True:
        parent = {source: None}
        queue = deque([source])
        while queue and sink not in parent:
            node = queue.popleft()
            for other, capacity in residual[node].items():
                if capacity and other not in parent:
                    parent[other] = node
                    queue.append(other)
        if sink not in parent:
            return
        path = []
        node = sink
        while node != source:
            path.append((parent[node], node))
            node = parent[node]
        amount = min(residual[u][v] for u, v in path)
        for u, v in path:
            residual[u][v] -= amount
            residual[v][u] += amount


def _flow(lots, demands, *, caps=None):
    jobs = [(i, action['id'], symbol, action['cost'][symbol])
            for i, action in enumerate(demands)
            for symbol in REQUIREMENTS if action['cost'].get(symbol)]
    source = len(jobs) + len(lots)
    # Optional kind caps share generic slots across the mandatory excesses.
    channels = {} if caps is None else {k: source + 1 + i for i, k in enumerate(caps)}
    sink = source + 1 + len(channels)
    residual = [{} for _ in range(sink + 1)]

    def edge(u, v, amount):
        residual[u][v] = amount
        residual[v][u] = 0

    for j, (i, action, symbol, amount) in enumerate(jobs):
        edge(source, j, amount)
        for k, lot in enumerate(lots, start=len(jobs)):
            if (lot['after'] < i and symbol in (lot['kind'], 'generic')
                    and (not lot['uses'] or action in lot['uses'])):
                edge(j, k, amount)
    for k, lot in enumerate(lots, start=len(jobs)):
        edge(k, sink if caps is None else channels[lot['kind']], lot['amount'])
    for kind, channel in channels.items():
        edge(channel, sink, caps[kind])
    _maximize(residual, source, sink)
    failed = [dict(action=action, requirement=symbol, missing=residual[source][j])
              for j, (_, action, symbol, _) in enumerate(jobs) if residual[source][j]]
    return jobs, residual, sink, failed


def _deadline_flow(costs, obligations, limits):
    """Route each rise in required deductions to a payment no later than its deadline."""
    n = len(costs)
    source = len(limits) + n
    sink = source + 1
    residual = [{} for _ in range(sink + 1)]

    def edge(u, v, amount):
        residual[u][v] = amount
        residual[v][u] = 0

    for i, cost in enumerate(costs):
        edge(len(limits) + i, sink, cost)
    for j, amount in enumerate(obligations):
        edge(source, j, amount)
        edge(j, len(limits) + j % n, limits[j])
        if j % n:
            edge(j, j - 1, MAX_QUANTITY)
    _maximize(residual, source, sink)
    if not any(residual[source].values()):
        return [residual[len(limits) + j % n][j] for j in range(len(limits))]
    return None


def _check_subtotals(lots, demands):
    """Require one consistent history of deductions for all known excesses.

    Keep only the earliest necessary withdrawals of each kind. Source costs
    are upper bounds on deductions, never evidence of an actual payment.
    """
    n = len(demands)
    _valid(1 <= n <= 6 and all(d['cost'].keys() <= {'generic'} for d in demands))
    costs = [d['cost'].get('generic', 0) for d in demands]
    caps = {k: max(0, sum(row['amount'] for row in lots if row['kind'] == k) - MAX_QUANTITY)
            for k in KINDS}
    if not any(caps.values()):
        return
    # Match only withdrawals needed to absorb the final excess. Saturating
    # these shared caps is necessary even if other costs cannot be paid.
    jobs, residual, sink, _ = _flow(lots, demands, caps=caps)
    require(sum(residual[sink].values()) == sum(caps.values()), 'QUANTITY_LIMIT')
    # This witness may defer a necessary deduction too long. Try another
    # distribution only if an earlier prefix would actually overflow.
    for i in range(n - 1):
        balances = dict.fromkeys(KINDS, 0)
        for k, lot in enumerate(lots, start=len(jobs)):
            if lot['after'] <= i:
                balances[lot['kind']] += lot['amount'] - sum(
                    residual[k].get(j, 0) for j, job in enumerate(jobs) if job[0] <= i)
        if max(balances.values()) > MAX_QUANTITY:
            break
    else:
        return

    limits, cuts, obligations = [], [], []
    for kind, excess in caps.items():
        if not excess:
            continue
        batch = [lot for lot in lots if lot['kind'] == kind and lot['amount']]
        start = len(limits)
        previous = 0
        for i, cost in enumerate(costs):
            released = sum(lot['amount'] for lot in batch if lot['after'] <= i)
            minimum = max(0, released - MAX_QUANTITY)
            obligations.append(minimum - previous)
            previous = minimum
            limits.append(min(cost, excess))

        # Capacitated Hall condition. For each subset of payment stages
        # count a lot once if any stage can use it. At most 63 cuts per
        # kind suffice to certify that the cell amounts admit a lot matching.
        routes = [(lot['amount'], sum(1 << i for i, d in enumerate(demands)
                   if lot['after'] < i and (not lot['uses'] or d['id'] in lot['uses'])))
                  for lot in batch]
        for mask in range(1, 1 << n):
            indices = [start + i for i in range(n) if mask & (1 << i)]
            capacity = sum(amount for amount, route in routes if route & mask)
            if len(indices) == 1:
                limits[indices[0]] = min(limits[indices[0]], capacity)
            elif capacity < min(excess, sum(limits[i] for i in indices)):
                cuts.append((indices, capacity))

    # A saturated flow respects every deadline and stage budget. If it
    # violates a lot cut, cover all possible repairs with tighter bounds.
    # Search exhaustion is a work refusal, never evidence of overflow.
    pending = [limits]
    seen = set()
    while pending:
        bounds = pending.pop()
        if tuple(bounds) in seen:
            continue
        seen.add(tuple(bounds))
        require(len(seen) <= 1024, 'ALLOCATION_LIMIT')
        cells = _deadline_flow(costs, obligations, bounds)
        if cells is None:
            continue
        for indices, capacity in cuts:
            gap = sum(cells[i] for i in indices) - capacity
            if gap > 0:
                # Some positive cell must shrink by at least the average
                # shortfall. Branch on that bound, keeping action order fixed.
                positive = [i for i in indices if cells[i]]
                step = (gap + len(positive) - 1) // len(positive)
                for i in positive:
                    if cells[i] >= step:
                        child = bounds.copy()
                        child[i] = cells[i] - step
                        pending.append(child)
                break
        else:
            return
    raise Invalid('QUANTITY_LIMIT')


def allocate(lots, demands):
    """Find one complete witness, or report unfilled jobs of one maximum flow.

    A shortage describes this matching, not necessarily the only possible
    deficit. A quantity overflow in the representative plan raises a bounded
    refusal, making no claim about other plans. Input objects are never mutated.
    """
    batches = _validate(lots, demands)
    lots = sorted(lots, key=lambda lot: lot['id'])
    jobs, residual, sink, failed = _flow(lots, demands)
    if failed:
        return dict(feasible=False, assignments=[], remaining={}, failed=failed)

    # Reverse capacities hold the assigned amounts. Convert each output
    # batch to the change in inventory after its action's payment.
    assignments = []
    for j, (stage, action, symbol, _) in enumerate(jobs):
        for k, lot in enumerate(lots, start=len(jobs)):
            amount = residual[k].get(j, 0)
            if amount:
                assignments.append(dict(action=action, lot=lot['id'], kind=lot['kind'],
                                        requirement=symbol, amount=amount))
                batches[stage + 1][lot['kind']] -= amount

    pool = batches[0]
    for change in batches[1:]:
        for kind in KINDS:
            pool[kind] += change[kind]
            _quantity(pool[kind])
    remaining = {lot['id']: residual[k][sink] for k, lot in enumerate(lots, start=len(jobs))}
    return dict(feasible=True, assignments=assignments, remaining=remaining, failed=[])
