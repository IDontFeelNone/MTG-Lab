"""Hypothetical assignment of declared mana lots to an ordered list of costs.

The static one-copy matching in probability.resource_assignment cannot represent
release times or large capacities. Here each positive requirement and each lot
is one vertex, regardless of quantity. No payment or action is performed.
"""
from collections import deque
import re

from ..state_mana.model import KINDS, MAX_QUANTITY, require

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


def _flow(lots, demands):
    jobs = [(i, action['id'], symbol, action['cost'][symbol])
            for i, action in enumerate(demands)
            for symbol in REQUIREMENTS if action['cost'].get(symbol)]
    source = len(jobs) + len(lots)
    sink = source + 1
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
        edge(k, sink, lot['amount'])
    _maximize(residual, source, sink)
    failed = [dict(action=action, requirement=symbol, missing=residual[source][j])
              for j, (_, action, symbol, _) in enumerate(jobs) if residual[source][j]]
    return jobs, residual, sink, failed


def _check_subtotals(lots, demands):
    """Enforce known per-kind minima after each prefix, including partial outputs.

    Matching only this kind to earlier and current costs grants the largest
    possible deduction. Unrelated spending or more production cannot reduce
    the remainder below this bound. These rows never establish availability.
    """
    for kind in KINDS:
        batch = [row for row in lots if row['kind'] == kind]
        if sum(row['amount'] for row in batch) > MAX_QUANTITY:
            jobs, residual, sink, _ = _flow(batch, demands)
            _quantity(sum(residual[i][sink] for i in range(len(jobs), sink - 1)))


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
