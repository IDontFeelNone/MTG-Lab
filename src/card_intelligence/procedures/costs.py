"""Turn occurrence-indexed requirements into mutually exclusive demand vectors."""
from collections import Counter
from itertools import product
from math import prod

from gameplay_rules.costs import plan_mana_payment
from probability import resource_assignment as static
from ..mana_qualification import model, symbols
from ..state_mana import model as m


def options(tokens, modes, variables, surcharge):
    """Include only known contributions in an incomplete cost, never authorize it."""
    m.require(type(modes) is dict, 'INVALID_MODES')
    pending, unsupported, choices, seen = [], [], [], set()
    if type(tokens) is not list:
        pending.append('MANA_COST_' + (tokens or {}).get('status', 'MISSING'))
        tokens = []
    m.require(len(tokens) <= m.MAX_COST, 'COST_DOMAIN')
    for index, token in enumerate(tokens):
        parsed = symbols.parse(token)
        key = str(index)
        family = parsed['family']
        if family in ('colored', 'colorless'):
            choices.append([(token[1], 1)])
        elif family == 'generic':
            choices.append([('generic', parsed['number'])])
        elif family in ('hybrid', 'numeric_hybrid'):
            pairs = [(c, 1) for c in parsed['colors']]
            if parsed['number'] is not None:
                pairs.append(('generic', parsed['number']))
            if key in modes:
                pairs = [pair for pair in pairs if pair[0] == modes[key]]
                m.require(pairs, 'INVALID_MODES')
            seen.add(key)
            choices.append(pairs)
        elif family == 'variable':
            name = parsed['variable']
            if name not in variables:
                pending.append('VARIABLE_' + name)
            choices.append([('generic', variables.get(name))])
        else:
            unsupported.append('COST_' + family.upper())
            choices.append([(family, None)])
    m.require(modes.keys() <= seen, 'INVALID_MODES')
    m.require(prod(map(len, choices)) <= model.MAX_ALTERNATIVES, 'ALTERNATIVE_LIMIT')
    if surcharge['value'] is None:
        pending.append('SURCHARGE')
    rows = []
    for selection in product(*choices):
        amounts = Counter()
        for kind, value in selection:
            if value is not None:
                amounts[kind] += value
        amounts['generic'] += (surcharge.get('lower_bound', 0) if surcharge['value'] is None
                               else surcharge['value'])
        m.require(max(amounts.values()) <= m.MAX_QUANTITY, 'QUANTITY_LIMIT')
        rows.append(dict(modes={k: selection[int(k)][0] for k in sorted(seen)},
                         known=dict(amounts), pending=pending, unsupported=unsupported))
    return rows


def _static(pool, demand):
    """Cross-check a complete small pool as one fully observed declared population."""
    size = sum(pool.values())
    needs = {k: n for k, n in demand.items() if n}
    if (not 1 <= size <= static.MAX_OBSERVED or not needs or len(needs) > static.MAX_KINDS
            or max(needs.values()) > static.MAX_DEMAND):
        return None
    counts = Counter()
    for kind, amount in pool.items():
        if amount:
            counts[tuple(k for k in sorted(needs) if k in ('generic', kind))] += amount
    result = static.assess_resource_assignment(dict(
        schema_version=static.INPUT_VERSION, population_id='eligible-lots', complete=True,
        population_size=size, cards_seen=size, resource_kinds=sorted(needs), demands=needs,
        target=dict(minimum=0, mode='observe'), assumptions=dict(static.ASSUMPTIONS),
        classes=[dict(copies=n, resources=list(keys), target=False) for keys, n in counts.items()]))
    m.require(result['event'] == 'POSSIBLE', 'INCONSISTENT_WITNESS')
    return result['report_id']


def witness(lots, demands, plan):
    """Reconstruct actual availability before each hypothetical action from the witness."""
    remaining = {lot['id']: lot['amount'] for lot in lots}
    steps = []
    for index, action in enumerate(demands):
        eligible = {lot['id']: lot['kind'] for lot in lots if lot['after'] < index
                    and (not lot['uses'] or action['id'] in lot['uses'])}
        pool, payment = Counter(), Counter()
        for label, kind in eligible.items():
            pool[kind] += remaining[label]
        for row in plan['assignments']:
            if row['action'] == action['id']:
                label = row['lot']
                m.require(eligible.get(label) == row['kind'] and remaining[label] >= row['amount'],
                          'INCONSISTENT_WITNESS')
                remaining[label] -= row['amount']
                payment[row['kind']] += row['amount']
        demand = action['cost']
        cost = dict(kind='mana', generic=demand.get('generic', 0), known=True, unsupported=[],
                    colored={k: v for k, v in demand.items() if k != 'generic'})
        result = plan_mana_payment(cost, pool, m.KINDS, payment=payment).to_dict()
        m.require(result['status'] == 'LEGAL', 'INCONSISTENT_WITNESS')
        steps.append(dict(action=action['id'], eligible=dict(pool), paid=dict(payment),
                          eligible_after=result['pool_after'], static_check=_static(pool, demand)))
    m.require(remaining == plan['remaining'], 'INCONSISTENT_WITNESS')
    return steps
