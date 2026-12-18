"""Single-action exact payments from an already released inventory."""

from ..planning import funding
from ..procedures import allocation
from ..state_mana import model as m

MAX_LOTS = 40


def _inputs(lots, action, cost):
    m.require(type(lots) is list and len(lots) <= MAX_LOTS, 'ALLOCATION_LIMIT')
    for lot in lots:
        # Never convert a declaration with a future release into initial credit.
        m.fields(lot, ('id', 'kind', 'amount', 'uses'))
    return [dict(lot, after=-1) for lot in lots], [dict(id=action, cost=cost)]


def _splits(rows, index, need, capacity, tick):
    """All bounded compositions, greatest spend from the first lot first."""
    if not need:
        yield ()
        return
    label, kind, available = rows[index]
    tail = capacity - available
    # Take enough here that all later lots together can cover the rest.
    for n in range(min(available, need), max(0, need - tail) - 1, -1):
        tick()
        for rest in _splits(rows, index + 1, need - n, tail, tick):
            yield ((label, kind, n),) + rest if n else rest


def options(lots, action, cost, preserve, tick):
    """Yield one plan per lot/requirement matrix. Work cuts propagate to search."""
    tick()
    released, demands = _inputs(lots, action, cost)
    # Use the joint matcher only for feasibility. Its first witness may spend
    # the only lot usable by a later action or change which listeners fire.
    if not funding.solve(released, demands, preserve)['feasible']:
        return
    ready = sorted((lot['id'], lot['kind'], preserve.get(lot['id'], 0))
                   for lot in released if not lot['uses'] or action in lot['uses'])
    jobs = [(s, cost[s]) for s in allocation.REQUIREMENTS if cost.get(s)]

    def pay(index, left, assignments):
        if index == len(jobs):
            yield dict(feasible=True, assignments=[row.copy() for row in assignments],
                       remaining=left, failed=[])
            return
        # Exact requirements have disjoint kinds. Each way to pay them leaves
        # the same total eligible capacity for generic, which comes last.
        symbol, need = jobs[index]
        rows = [(label, kind, left[label] - floor) for label, kind, floor in ready
                if symbol in (kind, 'generic') and left[label] > floor]
        # Charge split work by capacity profile. Permuting labels of
        # equally sized candidates cannot change the size of this tree.
        rows.sort(key=lambda row: row[2])
        for split in _splits(rows, 0, need, sum(row[2] for row in rows), tick):
            balances, edges = left.copy(), assignments.copy()
            # A witness still serializes one requirement in lot-id order.
            for label, kind, amount in sorted(split):
                balances[label] -= amount
                edges.append(dict(action=action, lot=label, kind=kind,
                                  requirement=symbol, amount=amount))
            yield from pay(index + 1, balances, edges)

    yield from pay(0, {lot['id']: lot['amount'] for lot in released}, [])


def audit(lots, action, cost, preserve, plan):
    """Validate the claimed edges and balances without matching or enumeration."""
    released, demands = _inputs(lots, action, cost)
    steps = funding.check(released, demands, preserve, plan)
    order = [(allocation.REQUIREMENTS.index(row['requirement']), row['lot'])
             for row in plan['assignments']]
    m.require(order == sorted(order), 'INCONSISTENT_WITNESS')
    return steps


def rebuild(lots, action, cost, preserve, rows):
    """Reconstruct a plan from a decision's assignment list and audit it."""
    m.require(type(rows) is list and len(rows) <= 2 * len(lots), 'INCONSISTENT_WITNESS')
    left = {lot['id']: lot['amount'] for lot in lots}
    for row in rows:
        m.require(type(row) is dict and type(row.get('lot')) is str and row['lot'] in left
                  and type(row.get('amount')) is int and 0 < row['amount'] <= left[row['lot']],
                  'INCONSISTENT_WITNESS')
        left[row['lot']] -= row['amount']
    plan = dict(feasible=True, assignments=rows, remaining=left, failed=[])
    steps = audit(lots, action, cost, preserve, plan)
    plan['assignments'] = [row.copy() for row in rows]
    return plan, steps
