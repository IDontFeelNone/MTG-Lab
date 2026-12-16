"""Joint funding and independent replay for one fixed, fully known sequence."""

from collections import Counter

from ..procedures import allocation, costs
from ..state_mana import model as m


def _validate(lots, demands, preserve):
    # Validate the true initial inventory before reserving any of it.
    allocation._validate(lots, demands)
    initial = {lot['id']: lot['amount'] for lot in lots if lot['after'] == -1}
    m.require(type(preserve) is dict and len(preserve) <= len(initial), 'INVALID_RESERVE')
    for label, amount in preserve.items():
        m.require(type(label) is str and label in initial and type(amount) is int
                  and 0 < amount <= initial[label], 'INVALID_RESERVE')


def solve(lots, demands, preserve):
    """Keep each protected minimum in its original lot throughout the sequence."""
    if type(preserve) is dict and not preserve:
        return allocation.allocate(lots, demands)
    _validate(lots, demands, preserve)
    spendable = [dict(lot, amount=lot['amount'] - preserve.get(lot['id'], 0)) for lot in lots]
    plan = allocation.allocate(spendable, demands)
    if plan['feasible']:
        for label, amount in preserve.items():
            plan['remaining'][label] += amount
        # The allocator only saw spendable balances. A representative can
        # still overflow once protected quantities are included.
        _replay(lots, demands, preserve, plan)
    return plan


def _consistent(ok):
    m.require(ok, 'INCONSISTENT_WITNESS')


def _replay(lots, demands, preserve, plan):
    """Audit a positive witness from the declared lots without running a matching."""
    _consistent(type(plan) is dict and plan.keys() ==
                {'feasible', 'assignments', 'remaining', 'failed'})
    _consistent(plan['feasible'] is True and type(plan['failed']) is list and not plan['failed'])
    inventory = {lot['id']: lot for lot in lots}
    left = {name: lot['amount'] for name, lot in inventory.items()}
    payments = {action['id']: [] for action in demands}
    rows = plan['assignments']
    # At most one exact and one generic edge per action and lot.
    _consistent(type(rows) is list and len(rows) <= 2 * len(lots) * len(demands))
    seen = set()
    for row in rows:
        _consistent(type(row) is dict and row.keys() ==
                    {'action', 'lot', 'kind', 'requirement', 'amount'})
        _consistent(all(type(row[key]) is str for key in ('action', 'lot', 'kind', 'requirement')))
        edge = row['action'], row['lot'], row['requirement']
        _consistent(row['action'] in payments and row['lot'] in inventory and edge not in seen)
        seen.add(edge)
        payments[row['action']].append(row)

    for i, action in enumerate(demands):
        need = action['cost'].copy()
        for row in payments[action['id']]:
            label, symbol, amount = row['lot'], row['requirement'], row['amount']
            lot = inventory[label]
            _consistent(lot['after'] < i and (not lot['uses'] or action['id'] in lot['uses']))
            _consistent(row['kind'] == lot['kind'] and symbol in ('generic', lot['kind']))
            _consistent(type(amount) is int and 0 < amount <= need.get(symbol, 0))
            need[symbol] -= amount
            left[label] -= amount
            _consistent(left[label] >= preserve.get(label, 0))
        _consistent(not any(need.values()))

        # Include every released lot, even those ineligible for the next action.
        live = Counter()
        for lot in lots:
            if lot['after'] <= i:
                live[lot['kind']] += left[lot['id']]
        m.require(all(n <= m.MAX_QUANTITY for n in live.values()), 'QUANTITY_LIMIT')

    remaining = plan['remaining']
    _consistent(type(remaining) is dict and remaining.keys() == left.keys()
                and all(type(n) is int for n in remaining.values()) and remaining == left)


def check(lots, demands, preserve, plan):
    """Return the existing payment traces only after a complete independent audit."""
    _validate(lots, demands, preserve)
    _replay(lots, demands, preserve, plan)
    return costs.witness(lots, demands, plan)
