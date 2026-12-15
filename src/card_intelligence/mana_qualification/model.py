"""Structural validation independent of the eventual branch and state facts."""
import re

from ..state_mana import model as m
from . import symbols

VERSION = 'mana-qualification-v1'
MAX_OUTPUTS = 8
MAX_POLICIES = 8
MAX_CHOICES = 3
MAX_ALTERNATIVES = 25
MAX_OCCURRENCES = 256
MAX_NODES = 64
MAX_DEPTH = 6
MAX_PREDICATES = 32
COMPARISONS = ('eq', 'ne', 'lt', 'le', 'gt', 'ge')


def name(key):
    m.require(type(key) is str and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,23}', key),
              'INVALID_NAME')


def context(state, bindings, variables):
    m.normalize_state(state)
    m.require(sum(len(o['mana_cost']) for o in state['objects']
                  if type(o.get('mana_cost')) is list) <= MAX_OCCURRENCES, 'INVENTORY_LIMIT')
    m.require(type(variables) is dict and type(bindings) is dict, 'INVALID_BINDINGS')
    for key, value in variables.items():
        m.require(key in symbols.VARIABLES and type(value) is int and 0 <= value <= m.MAX_QUANTITY,
                  'INVALID_VARIABLE')


class _Check:
    def __init__(self, definition):
        self.choices = definition['choices']
        self.policies = definition['policies']
        self.features = {'activation_cost', 'quantity', 'color'}
        self.used_choices = set()
        self.used_policies = set()
        self.nodes = self.predicates = 0

    def choice(self, key):
        name(key)
        m.require(key in self.choices, 'UNKNOWN_COLOR_CHOICE')
        self.used_choices.add(key)

    def policy(self, key):
        name(key)
        m.require(key in self.policies, 'UNKNOWN_POLICY')
        self.used_policies.add(key)
        self.features.update(('symbols', 'policy'))
        if self.policies[key]['measure'] == 'variable':
            self.features.add('variable')

    def visit(self, node, depth, predicate=False):
        self.nodes += 1
        self.predicates += int(predicate)
        m.require(depth <= MAX_DEPTH and self.nodes <= MAX_NODES, 'EXPRESSION_LIMIT')
        m.require(self.predicates <= MAX_PREDICATES, 'PREDICATE_LIMIT')
        m.require(type(node) is dict, 'INVALID_EXPRESSION')

    def fields(self, predicates):
        # Preserve the original field semantics. Explicit named color references
        # belong to policies, output kinds and selected conditions.
        features = set()
        m._selector(predicates, features)
        m.require('choice' not in features, 'NAMED_CHOICE_REQUIRED')
        self.features.update(features)

    def condition(self, node, depth, local):
        self.visit(node, depth, True)
        op = node.get('op')
        self.features.add('conditional')
        if 'field' in node and local:
            self.fields([node])
        elif op == 'compare':
            m.fields(node, ('op', 'left', 'test', 'right'))
            m.require(node['test'] in COMPARISONS, 'UNSUPPORTED_COMPARISON')
            self.features.add('comparison')
            for side in ('left', 'right'):
                self.quantity(node[side], depth+1, local)
        elif op in ('all', 'any'):
            for child in self.terms(node):
                self.condition(child, depth+1, local)
        elif op == 'not':
            m.fields(node, ('op', 'term'))
            self.condition(node['term'], depth+1, local)
        elif op == 'selected':
            m.fields(node, ('op', 'choice', 'in'))
            self.choice(node['choice'])
            values = node['in']
            m.require(type(values) is list and 1 <= len(values) <= len(m.COLORS)
                      and all(v in self.choices[node['choice']] for v in values)
                      and len(set(values)) == len(values), 'INVALID_MEMBERSHIP')
            values.sort(key=m.COLORS.index)
        else:
            raise m.Invalid('UNSUPPORTED_CONDITION')

    @staticmethod
    def terms(node):
        m.fields(node, ('op', 'terms'))
        terms = node['terms']
        m.require(type(terms) is list and 2 <= len(terms) <= m.MAX_TERMS, 'INVALID_ARITY')
        return terms

    def quantity(self, node, depth=1, local=False):
        self.visit(node, depth)
        op = node.get('op')
        if op == 'constant':
            m.fields(node, ('op', 'value'))
            m.require(type(node['value']) is int and 0 <= node['value'] <= m.MAX_QUANTITY,
                      'QUANTITY_LIMIT')
        elif op == 'variable':
            m.fields(node, ('op', 'name'))
            m.require(node['name'] in symbols.VARIABLES, 'INVALID_VARIABLE')
            self.features.add('variable')
        elif op in ('sum', 'product', 'minimum', 'maximum'):
            for term in self.terms(node):
                self.quantity(term, depth+1, local)
        elif op == 'if':
            m.fields(node, ('op', 'condition', 'then', 'otherwise'))
            self.condition(node['condition'], depth+1, local)
            for side in ('then', 'otherwise'):
                self.quantity(node[side], depth+1, local)
        elif op == 'by_color':
            m.fields(node, ('op', 'choice', 'cases'))
            self.choice(node['choice'])
            cases = node['cases']
            m.require(type(cases) is dict and set(cases) == set(self.choices[node['choice']]),
                      'CHOICE_DOMAIN_MISMATCH')
            for term in cases.values():
                self.quantity(term, depth+1, local)
        elif op in ('objects', 'symbols') and not local:
            required = ('op', 'where', 'policy') if op == 'symbols' else ('op', 'where')
            m.fields(node, required, ('having',))
            self.features.add('objects')
            self.fields(node['where'])
            for predicate in node['where']:
                self.visit(predicate, depth+1, True)
            if op == 'symbols':
                self.policy(node['policy'])
            if 'having' in node:
                self.features.add('qualification')
                self.condition(node['having'], depth+1, True)
        elif local and op == 'cost':
            m.fields(node, ('op', 'policy'))
            self.policy(node['policy'])
        elif local and op == 'mana_value':
            m.fields(node, ('op',))
            self.features.add('mana_value')
        else:
            raise m.Invalid('UNSUPPORTED_OPERATION')


def normalize(definition, bindings):
    m.fields(definition, ('version', 'cost', 'choices', 'policies', 'outputs'))
    m.require(definition['version'] == VERSION, 'UNSUPPORTED_VERSION')
    # Delegate the exact activation-cost grammar to the unchanged V1 contract.
    m.normalize_definition(dict(version=m.VERSION, cost=definition['cost'], choices=[],
                                output='C', quantity=dict(op='constant', value=0)))
    check = _Check(definition)
    choices, policies = check.choices, check.policies
    m.require(type(choices) is dict and len(choices) <= MAX_CHOICES, 'CHOICE_LIMIT')
    m.require(type(policies) is dict and len(policies) <= MAX_POLICIES, 'POLICY_LIMIT')
    m.require(bindings.keys() <= choices.keys(), 'UNKNOWN_COLOR_CHOICE')
    combinations = 1
    for key, colors in choices.items():
        name(key)
        m.require(type(colors) is list and 1 <= len(colors) <= len(m.COLORS)
                  and all(c in m.COLORS for c in colors) and len(set(colors)) == len(colors),
                  'INVALID_ALTERNATIVES')
        colors.sort(key=m.COLORS.index)
        if key in bindings:
            m.require(bindings[key] in colors, 'INVALID_CHOICE')
        else:
            combinations *= len(colors)
    m.require(combinations <= MAX_ALTERNATIVES, 'ALTERNATIVE_LIMIT')
    if choices:
        check.features.add('choice')
    if len(choices) > 1:
        check.features.add('independent_choices')
    for key, policy in policies.items():
        name(key)
        check.used_choices.update(symbols.normalize_policy(policy, choices))
    outputs = definition['outputs']
    m.require(type(outputs) is list and 1 <= len(outputs) <= MAX_OUTPUTS, 'OUTPUT_LIMIT')
    if len(outputs) > 1:
        check.features.add('mixed')
    seen = set()
    for component in outputs:
        m.fields(component, ('id', 'kind', 'quantity'))
        name(component['id'])
        m.require(component['id'] not in seen, 'DUPLICATE_COMPONENT')
        seen.add(component['id'])
        kind = component['kind']
        if type(kind) is str and kind.startswith('$'):
            check.choice(kind[1:])
        else:
            m.require(kind in m.KINDS, 'UNSUPPORTED_OUTPUT')
        check.quantity(component['quantity'])
    m.require(check.used_policies == set(policies), 'UNUSED_POLICY')
    m.require(check.used_choices == set(choices), 'UNUSED_CHOICE')
    return check.features
