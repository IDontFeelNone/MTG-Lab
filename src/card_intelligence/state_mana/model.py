"""Closed JSON types for explicitly hypothetical objects and mechanical expressions."""
import json
import re

from card_rules_pilot import contract
from ..candidate_mana_families import COLORS
from ..candidate_mana_costs import _prefix

VERSION = 'state-mana-v1'
CHOSEN = 'chosen'
KINDS = (*COLORS, 'C')
ZONES = ('battlefield', 'graveyard', 'hand', 'exile', 'library')
SETS = ('types', 'subtypes', 'colors', 'color_identity')
FIELDS = (*SETS, 'id', 'owner', 'controller', 'zone', 'tapped', 'mana_value')
GAPS = ('UNKNOWN', 'UNAVAILABLE', 'CONTRADICTORY', 'UNSUPPORTED')
MAX_OBJECTS = 64
MAX_COST = 32
MAX_SET = 16
MAX_DEPTH = 5
MAX_NODES = 32
MAX_WHERE = 8
MAX_TERMS = 5
MAX_QUANTITY = 1_000_000
REQUEST_BYTES = 65536
REPORT_BYTES = 524288


class Invalid(ValueError):
    """Bounded refusal without echoing caller content."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(ok, code):
    if not ok:
        raise Invalid(code)


def own(data, limit=REQUEST_BYTES):
    """Reject aliases that expand beyond the budget before serialization."""
    remaining = limit

    def visit(value, depth):
        nonlocal remaining
        remaining -= 1
        require(depth <= 20 and remaining >= 0, 'STRUCTURE_LIMIT')
        if type(value) is dict:
            for key, item in value.items():
                require(type(key) is str and 0 < len(key) <= 128, 'INVALID_KEY')
                remaining -= len(key)
                visit(item, depth+1)
        elif type(value) is list:
            for item in value:
                visit(item, depth+1)
        elif type(value) is str:
            remaining -= len(value)
            require(remaining >= 0, 'BYTE_LIMIT')
        elif type(value) is int:
            require(-(2**63) <= value < 2**63, 'INTEGER_LIMIT')
        else:
            require(value is None or type(value) is bool, 'JSON_TYPES_ONLY')

    visit(data, 0)
    try:
        return json.loads(contract.owned(data, limit=limit))
    except (UnicodeError, contract.PilotError) as exc:
        raise Invalid('INVALID_OR_EXCESSIVE_JSON') from exc


def fields(value, required, optional=()):
    require(type(value) is dict and set(required) <= value.keys() <= set(required) | set(optional),
            'UNEXPECTED_OR_MISSING_FIELDS')


def check_value(field, value):
    if field in ('owner', 'controller', 'id'):
        require(type(value) is str and re.fullmatch('[a-zA-Z0-9_-]{1,32}', value), 'INVALID_ID')
    elif field in ('types', 'subtypes'):
        # Labels are supplied facts, not a claim that a subtype implies a type.
        require(type(value) is str and re.fullmatch('[A-Za-z][A-Za-z0-9-]{0,31}', value),
                'INVALID_CHARACTERISTIC')
    elif field in ('colors', 'color_identity'):
        require(value in COLORS, 'INVALID_COLOR')
    elif field == 'zone':
        require(value in ZONES, 'UNSUPPORTED_ZONE')
    elif field == 'mana_value':
        require(type(value) is int and 0 <= value <= MAX_QUANTITY, 'INVALID_MANA_VALUE')
    elif field == 'tapped':
        require(type(value) is bool, 'INVALID_TAP_STATUS')
    else:
        raise Invalid('UNSUPPORTED_FIELD')


def normalize_state(state):
    fields(state, ('objects',))
    objects = state['objects']
    require(type(objects) is list and len(objects) <= MAX_OBJECTS, 'OBJECT_DOMAIN')
    seen = set()
    for obj in objects:
        fields(obj, ('id',), (*FIELDS, 'mana_cost'))
        check_value('id', obj['id'])
        require(obj['id'] not in seen, 'DUPLICATE_OBJECT')
        seen.add(obj['id'])
        for field, value in obj.items():
            if type(value) is dict:
                fields(value, ('status',))
                require(value['status'] in GAPS, 'INVALID_INFORMATION_STATUS')
            elif field == 'mana_cost':
                require(type(value) is list and len(value) <= MAX_COST, 'COST_DOMAIN')
                for token in value:
                    require(type(token) is str and re.fullmatch(r'\{[A-Z0-9/]{1,12}\}', token),
                            'INVALID_SYMBOL')
            elif field in SETS:
                require(type(value) is list and len(value) <= MAX_SET, 'SET_DOMAIN')
                for member in value:
                    check_value(field, member)
                require(len(set(value)) == len(value), 'DUPLICATE_CHARACTERISTIC')
                value.sort()
            else:
                check_value(field, value)
    objects.sort(key=lambda obj: obj['id'])


def _selector(predicates, features):
    require(type(predicates) is list and len(predicates) <= MAX_WHERE, 'SELECTOR_LIMIT')
    seen = set()
    for predicate in predicates:
        fields(predicate, ('field',), ('is', 'not', 'in', 'not_in'))
        require(len(predicate) == 2, 'INVALID_PREDICATE')
        field = predicate['field']
        require(field in FIELDS, 'UNSUPPORTED_FIELD')
        test, = predicate.keys() - {'field'}
        many = test in ('in', 'not_in')
        values = predicate[test] if many else [predicate[test]]
        require(type(values) is list and 1 <= len(values) <= MAX_SET, 'PREDICATE_DOMAIN')
        for value in values:
            if value == CHOSEN and field in ('colors', 'color_identity'):
                features.add('choice')
            else:
                check_value(field, value)
        require(len(set(values)) == len(values), 'DUPLICATE_PREDICATE_VALUE')
        values.sort()
        features.add(field)
        key = contract.canonical(predicate)
        require(key not in seen, 'DUPLICATE_PREDICATE')
        seen.add(key)
    predicates.sort(key=contract.canonical)


def normalize_definition(definition):
    fields(definition, ('version', 'cost', 'choices', 'quantity', 'output'))
    require(definition['version'] == VERSION, 'UNSUPPORTED_VERSION')
    cost = definition['cost']
    require(type(cost) is str, 'INVALID_COST')
    prefix = _prefix(cost, 0)
    require(cost[prefix.end() if prefix else 0:] == '{T}', 'UNSUPPORTED_ACTIVATION_COST')
    choices = definition['choices']
    require(type(choices) is list and len(choices) <= len(COLORS)
            and all(c in COLORS for c in choices) and len(choices) == len(set(choices)),
            'INVALID_ALTERNATIVES')
    choices.sort(key=COLORS.index)
    features = {'activation_cost', 'quantity', 'color'}
    require(definition['output'] in (*KINDS, CHOSEN), 'UNSUPPORTED_OUTPUT')
    if definition['output'] == CHOSEN:
        features.add('choice')
    nodes = 0

    def check(node, depth):
        nonlocal nodes
        nodes += 1
        require(depth <= MAX_DEPTH and nodes <= MAX_NODES, 'EXPRESSION_LIMIT')
        require(type(node) is dict and type(node.get('op')) is str, 'INVALID_EXPRESSION')
        op = node['op']
        if op == 'constant':
            fields(node, ('op', 'value'))
            require(type(node['value']) is int and 0 <= node['value'] <= MAX_QUANTITY,
                    'QUANTITY_LIMIT')
        elif op in ('objects', 'symbols'):
            features.add('objects')
            if op == 'symbols':
                fields(node, ('op', 'where', 'symbol'))
                require(node['symbol'] in (*KINDS, CHOSEN, 'generic'), 'UNSUPPORTED_SYMBOL_CLASS')
                features.add('symbols')
                if node['symbol'] == CHOSEN:
                    features.add('choice')
            else:
                fields(node, ('op', 'where'))
            _selector(node['where'], features)
        elif op in ('sum', 'product', 'minimum', 'maximum'):
            fields(node, ('op', 'terms'))
            terms = node['terms']
            require(type(terms) is list and 2 <= len(terms) <= MAX_TERMS, 'INVALID_ARITY')
            for term in terms:
                check(term, depth+1)
        elif op == 'by_color':
            fields(node, ('op', 'cases'))
            require(choices and type(node['cases']) is dict and set(node['cases']) == set(choices),
                    'CHOICE_DOMAIN_MISMATCH')
            features.add('choice')
            for color in choices:
                check(node['cases'][color], depth+1)
        else:
            raise Invalid('UNSUPPORTED_OPERATION')

    check(definition['quantity'], 1)
    require(bool(choices) == ('choice' in features), 'UNBOUND_OR_UNUSED_CHOICE')
    return features
