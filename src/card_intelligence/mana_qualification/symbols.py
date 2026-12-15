"""Closed hypothetical symbol vocabulary and occurrence-level projections.

The descriptor names potential requirement shapes only. No alternative is
chosen, priced, paid or asserted to be legally available.
"""
import re

from card_rules_pilot import contract
from ..state_mana import model as m
from ..state_mana.evaluation import _ordinary


VERSION = 'contribution-v1'
FAMILIES = ('colored', 'colorless', 'generic', 'hybrid', 'numeric_hybrid',
            'phyrexian', 'hybrid_phyrexian', 'variable', 'snow')
VARIABLES = ('X', 'Y', 'Z')
_PAIRS = ('W/U', 'U/B', 'B/R', 'R/G', 'G/W', 'W/B', 'U/R', 'B/G', 'R/W', 'G/U')
_MEASURES = ('once', 'matching_colors', 'number', 'variable')


def parse(token):
    """Recognize exactly one braced spelling. Keep the original component order."""
    m.require(type(token) is str and re.fullmatch(r'\{[A-Z0-9/]{1,5}\}', token),
              'INVALID_SYMBOL')
    body = token[1:-1]
    components = body.split('/')
    ordinary = _ordinary(token)
    number = variable = special = None
    if ordinary in m.COLORS:
        family = 'colored'
    elif ordinary == 'C':
        family = 'colorless'
    elif ordinary == 'generic':
        family, number = 'generic', int(body)
    elif body in _PAIRS:
        family = 'hybrid'
    elif body.startswith('2/') and body[2:] in m.COLORS:
        family, number = 'numeric_hybrid', 2
    elif body.endswith('/P') and body[:-2] in (*m.COLORS, *_PAIRS):
        family = 'phyrexian' if len(components) == 2 else 'hybrid_phyrexian'
        special = 'life_alternative'
    elif body in VARIABLES:
        family, variable = 'variable', body
    elif body == 'S':
        family, special = 'snow', 'snow_qualification'
    elif re.fullmatch('[A-Z]', body):
        family = 'unsupported'
    else:
        raise m.Invalid('INVALID_SYMBOL')

    colors = [part for part in components if part in m.COLORS]
    alternatives = []
    if number is not None:
        alternatives.append(dict(kind='generic', quantity=number))
    alternatives.extend(dict(kind='colored', color=c) for c in colors)
    if special == 'life_alternative':
        alternatives.append(dict(kind='life'))
    elif family == 'colorless':
        alternatives.append(dict(kind='colorless'))
    elif family == 'snow':
        alternatives.append(dict(kind='snow_qualified'))
    elif variable:
        alternatives.append(dict(kind='variable', variable=variable))
    return dict(token=token, family=family, components=components, colors=colors,
                number=number, variable=variable, special=special,
                payment_alternatives=alternatives)


def inventory(state):
    """Index supplied costs in a normalized state. Missing costs have no entry."""
    result = {}
    for obj in state['objects']:
        cost = obj.get('mana_cost')
        if type(cost) is not list:
            continue
        rows = result[obj['id']] = []
        for i, token in enumerate(cost):
            origin = dict(object_id=obj['id'], position=i, token=token)
            occurrence = contract.identity('mana-symbol-occurrence-v1', origin, 'occurrence_id')
            rows.append(dict(parse(token), object_id=obj['id'], position=i, occurrence_id=occurrence))
    return result


def normalize_policy(policy, choices):
    """Validate and canonicalize an owned policy. Return referenced choice names."""
    m.fields(policy, ('version', 'families', 'colors', 'match', 'exclude', 'measure'))
    m.require(policy['version'] == VERSION, 'UNSUPPORTED_CONTRIBUTION_VERSION')
    m.require(policy['measure'] in _MEASURES, 'UNSUPPORTED_MEASURE')
    m.require(policy['match'] in ('any', 'all', 'none'), 'UNSUPPORTED_MATCH')
    references = set()
    for key in ('families', 'exclude', 'colors'):
        values = policy[key]
        limit = m.MAX_SET if key == 'colors' else len(FAMILIES)
        m.require(type(values) is list and len(values) <= limit, 'POLICY_LIMIT')
        for value in values:
            m.require(type(value) is str, 'INVALID_POLICY_VALUE')
            if key != 'colors':
                m.require(value in FAMILIES, 'UNSUPPORTED_FAMILY')
            elif value.startswith('$'):
                name = value[1:]
                m.require(name and name in choices, 'UNKNOWN_COLOR_CHOICE')
                references.add(name)
            else:
                m.require(value in m.COLORS, 'INVALID_COLOR')
        m.require(len(values) == len(set(values)), 'DUPLICATE_POLICY_VALUE')
        values.sort()
    return references


def project(occurrence, policy, bindings, variables):
    """Apply a normalized policy to a parsed occurrence without mutating either."""
    family = occurrence['family']
    if family == 'unsupported':
        return dict(value=None, reason='UNSUPPORTED_SYMBOL', qualifies=None, matched_colors=None)
    if family in policy['exclude']:
        return dict(value=0, reason='EXCLUDED_FAMILY', qualifies=False, matched_colors=[])
    if policy['families'] and family not in policy['families']:
        return dict(value=0, reason='OUTSIDE_FAMILIES', qualifies=False, matched_colors=[])

    # Multiple references may resolve to the same color in this alternative.
    wanted = set()
    for key in policy['colors']:
        color = bindings.get(key[1:]) if key.startswith('$') else key
        m.require(color in m.COLORS, 'INVALID_COLOR_BINDING')
        wanted.add(color)
    matched = [c for c in occurrence['colors'] if not wanted or c in wanted]
    if wanted and not {'any': bool(matched), 'all': len(matched) == len(wanted),
                       'none': not matched}[policy['match']]:
        return dict(value=0, reason='COLOR_FILTER', qualifies=False, matched_colors=matched)

    measure = policy['measure']
    if measure == 'once':
        value, reason = 1, 'ONE_OCCURRENCE'
    elif measure == 'matching_colors':
        value, reason = len(matched), 'MATCHING_COLORS'
    elif measure == 'number':
        component = occurrence['number']
        value = 0 if component is None else component
        reason = 'NO_NUMBER_COMPONENT' if component is None else 'NUMBER_COMPONENT'
    elif measure == 'variable':
        name = occurrence['variable']
        if name is None:
            value, reason = 0, 'NO_VARIABLE_COMPONENT'
        elif name not in variables:
            value, reason = None, 'MISSING_VARIABLE'
        else:
            value, reason = variables[name], 'VARIABLE_BINDING'
            m.require(type(value) is int and 0 <= value <= m.MAX_QUANTITY, 'INVALID_VARIABLE')
    else:
        raise m.Invalid('UNSUPPORTED_MEASURE')
    return dict(value=value, reason=reason, qualifies=True, matched_colors=matched)
