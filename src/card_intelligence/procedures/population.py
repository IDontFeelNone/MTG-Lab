"""Bounded population queries over explicit hypothetical state.

Each scan binds one object for its predicate and local projection. Objects
belong to the supplied snapshot throughout. No operation changes the state,
performs a choice or pays a cost.
"""
from collections import Counter
from contextlib import closing
from itertools import product

from card_rules_pilot import contract
from ..mana_qualification import evaluation as prior, model as schema, symbols
from ..state_mana import evaluation as base, model as m


VERSION = 'mechanical-output-v1'
MAX_DEPTH = 8
_SETS = ('distinct', 'groups', 'intersection')
_SCANS = (*_SETS, 'median', 'aggregate', 'objects', 'symbols')
_QUANTIFIERS = ('exists', 'forall')


def _compatible(field, other):
    m.require(field == other or {field, other} in (
        {'controller', 'owner'}, {'colors', 'color_identity'}), 'INCOMPATIBLE_FIELDS')


class _Check(schema._Check):
    """Validate the complete expression with lexical depth independent of JSON depth."""

    def __init__(self, definition):
        super().__init__(definition)
        self.extensions = set()

    def visit(self, node, depth, predicate=False):
        self.nodes += 1
        self.predicates += int(predicate)
        m.require(depth <= MAX_DEPTH and self.nodes <= schema.MAX_NODES, 'EXPRESSION_LIMIT')
        m.require(self.predicates <= schema.MAX_PREDICATES, 'PREDICATE_LIMIT')
        m.require(type(node) is dict, 'INVALID_EXPRESSION')

    def scan(self, node, depth, local):
        op = node['op']
        self.visit(node, depth, op in _QUANTIFIERS)
        self.features.add('objects')
        required = ['op', 'where']
        if op in _QUANTIFIERS:
            required.append('having')
            self.features.add('conditional')
        elif op in (*_SETS, 'median'):
            required.append('field')
            if op == 'groups':
                required.append('at_least')
        elif op == 'aggregate':
            required.extend(('reduce', 'term'))
        elif op == 'symbols':
            required.append('policy')
        m.fields(node, required, ('having',))
        if op not in ('objects', 'symbols'):
            self.extensions.add(op)
        if local:
            self.extensions.add('nested_scan')
        if op == 'symbols':
            self.policy(node['policy'])
        if 'field' in node:
            field = node['field']
            m.require(field in m.FIELDS and (op != 'median' or field == 'mana_value'),
                      'UNSUPPORTED_FIELD')
            self.features.add(field)
        if op == 'groups':
            n = node['at_least']
            m.require(type(n) is int and 1 <= n <= m.MAX_OBJECTS, 'INVALID_THRESHOLD')
        self.fields(node['where'])
        for predicate in node['where']:
            self.visit(predicate, depth + 1, True)
        if 'having' in node:
            self.features.add('qualification')
            self.condition(node['having'], depth + 1, local + 1)
        if op == 'aggregate':
            m.require(node['reduce'] in ('sum', 'minimum', 'maximum', 'median'),
                      'UNSUPPORTED_REDUCTION')
            self.quantity(node['term'], depth + 1, local + 1)

    def condition(self, node, depth, local):
        op = node.get('op') if type(node) is dict else None
        if op in _QUANTIFIERS:
            self.scan(node, depth, local)
        elif op == 'related':
            self.visit(node, depth, True)
            m.fields(node, ('op', 'field', 'test'), ('outer_field', 'up'))
            up = node.get('up', 1)
            m.require(type(up) is int and 1 <= up < local, 'INVALID_SCOPE')
            field = node['field']
            outer = node.get('outer_field', field)
            m.require(field in m.FIELDS and outer in m.FIELDS, 'UNSUPPORTED_FIELD')
            _compatible(field, outer)
            m.require(node['test'] in ('eq', 'ne') or field in m.SETS and
                      node['test'] in ('overlaps', 'disjoint', 'subset'), 'UNSUPPORTED_RELATION')
            self.features.update((field, outer, 'conditional', 'comparison'))
            self.extensions.add('related')
        else:
            super().condition(node, depth, local)

    def quantity(self, node, depth=1, local=0):
        op = node.get('op') if type(node) is dict else None
        if op in _SCANS:
            self.scan(node, depth, local)
            if op in _SETS:
                return node['field']
        elif op == 'set_size':
            self.visit(node, depth)
            m.fields(node, ('op', 'left', 'operation', 'right'))
            operation = node['operation']
            m.require(operation in ('union', 'intersection', 'difference'), 'UNSUPPORTED_OPERATION')
            self.extensions.update((op, operation))
            left = self.quantity(node['left'], depth + 1, local)
            right = self.quantity(node['right'], depth + 1, local)
            m.require(left and right, 'SET_PROJECTION_REQUIRED')
            _compatible(left, right)
            return left
        elif op in ('cost', 'mana_value') and 'up' in node:
            up = node['up']
            m.require(type(up) is int and 0 <= up < local, 'INVALID_SCOPE')
            self.extensions.add('up')
            super().quantity({k: v for k, v in node.items() if k != 'up'}, depth, local)
        else:
            super().quantity(node, depth, local)


def _normalize(definition, bindings):
    """Check the versioned envelope before calculating any quantity."""
    m.fields(definition, ('version', 'cost', 'choices', 'policies', 'outputs'))
    m.require(definition['version'] == VERSION, 'UNSUPPORTED_VERSION')
    m.normalize_definition(dict(version=m.VERSION, cost=definition['cost'], choices=[],
                                output='C', quantity=dict(op='constant', value=0)))
    check = _Check(definition)
    choices, policies = check.choices, check.policies
    m.require(type(choices) is dict and len(choices) <= schema.MAX_CHOICES, 'CHOICE_LIMIT')
    m.require(type(policies) is dict and len(policies) <= schema.MAX_POLICIES, 'POLICY_LIMIT')
    m.require(type(bindings) is dict, 'INVALID_BINDINGS')
    m.require(bindings.keys() <= choices.keys(), 'UNKNOWN_COLOR_CHOICE')
    combinations = 1
    for key, colors in choices.items():
        schema.name(key)
        m.require(type(colors) is list and 1 <= len(colors) <= len(m.COLORS)
                  and all(c in m.COLORS for c in colors) and len(set(colors)) == len(colors),
                  'INVALID_ALTERNATIVES')
        colors.sort(key=m.COLORS.index)
        if key in bindings:
            m.require(bindings[key] in colors, 'INVALID_CHOICE')
        else:
            combinations *= len(colors)
    m.require(combinations <= schema.MAX_ALTERNATIVES, 'ALTERNATIVE_LIMIT')
    if choices:
        check.features.add('choice')
    if len(choices) > 1:
        check.features.add('independent_choices')
    for key, policy in policies.items():
        schema.name(key)
        if type(policy) is dict and policy.get('measure') == 'position':
            check.extensions.add('position')
            # All filters have the original semantics. Normalize the lists in place.
            policy = dict(policy, measure='once')
        check.used_choices.update(symbols.normalize_policy(policy, choices))
    outputs = definition['outputs']
    m.require(type(outputs) is list and 1 <= len(outputs) <= schema.MAX_OUTPUTS, 'OUTPUT_LIMIT')
    if len(outputs) > 1:
        check.features.add('mixed')
    seen = set()
    for component in outputs:
        m.fields(component, ('id', 'kind', 'quantity'))
        schema.name(component['id'])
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
    return check


def validate(definition, bindings):
    """Normalize an owned definition and validate every branch without state facts."""
    definition, bindings = m.own([definition, bindings])
    _normalize(definition, bindings)
    return definition


def _reduction(op, terms, gaps):
    """Bound an order statistic by replacing missing values with their minima.

    An indeterminate membership may add a zero. For extrema and the lower
    median, inserting every such zero gives a safe lower bound. The unresolved
    result remains null even when a bound is available.
    """
    if op == 'sum':
        return prior._total(terms, gaps=bool(gaps))
    bounds = sorted([prior._lower(t) for t in terms] + [0] * gaps)
    if not bounds:
        return dict(value=None, reason='EMPTY_POPULATION')
    index = {'minimum': 0, 'maximum': -1, 'median': (len(bounds) - 1) // 2}[op]
    lower = bounds[index]
    unknown = gaps or any(t['value'] is None for t in terms)
    return prior._quantity(None if unknown else lower, lower)


class _Evaluation(prior._Evaluation):
    def __init__(self, objects, inventory, policies, variables):
        self.stack = []
        self.positional = {k for k, p in policies.items() if p['measure'] == 'position'}
        filtered = {k: dict(p, measure='once') if k in self.positional else p
                    for k, p in policies.items()}
        super().__init__(objects, inventory, filtered, variables)

    def cost(self, obj, key):
        fresh = key in self.positional and obj['id'] not in self.projections.get(key, {})
        result = super().cost(obj, key)
        if fresh:
            projection = self.projections[key][obj['id']]
            if 'contributions' in projection:
                rows = projection['contributions']
                for row in rows:
                    if row['qualifies']:
                        row.update(value=row['position'] + 1, reason='ONE_BASED_POSITION')
                projection.update(prior._total(rows))
                result.update(prior._forward(projection))
        return result

    def related(self, node, obj):
        self.charge(1)
        outer = self.stack[-1 - node.get('up', 1)]
        left, gap = base._value(obj, node['field'])
        right, other = base._value(outer, node.get('outer_field', node['field']))
        test = node['test']
        if gap or other:
            value = None
        elif test in ('eq', 'ne'):
            value = (left == right) == (test == 'eq')
        elif test == 'subset':
            value = set(left) <= set(right)
        else:
            value = set(left).isdisjoint(right) == (test == 'disjoint')
        return dict(node, object_id=obj['id'], outer_id=outer['id'], value=value,
                    left=left, right=right, left_gap=gap, right_gap=other)

    def select(self, node, trace):
        """Visit the bounded domain once. A universal quantifier seeks a violation."""
        excluded_value = node['op'] == 'forall'
        for obj in self.objects:
            oid = obj['id']
            self.charge(1 + len(node['where']))
            failed, missing = base._select(obj, node['where'], None)
            if failed:
                trace['excluded'][oid] = failed
                continue
            self.stack.append(obj)
            try:
                if 'having' in node:
                    test = trace['having'][oid] = self.condition(node['having'], obj)
                    # Seek a true predicate for exists and a false one for forall.
                    if test['value'] is excluded_value:
                        trace['excluded'][oid] = 'having'
                        continue
                    if test['value'] is None:
                        missing['having'] = 'UNRESOLVED'
                if missing:
                    trace['unresolved'][oid] = missing
                    continue
                trace['qualifying'].append(oid)
                yield obj
            finally:
                self.stack.pop()

    @staticmethod
    def trace(node):
        return dict(op=node['op'], where=node['where'], qualifying=[], excluded={},
                    unresolved={}, having={})

    def condition(self, node, obj):
        op = node.get('op')
        if op == 'related':
            return self.related(node, obj)
        if op in _QUANTIFIERS:
            self.charge(1)
            trace = self.trace(node)
            decisive = op == 'exists'
            # Close the generator at the first witness to restore the parent scope.
            with closing(self.select(node, trace)) as rows:
                witness = next(rows, None)
            if witness is None:
                trace.update(value=None if trace['unresolved'] else not decisive)
            else:
                trace['value'] = decisive
                trace['witness' if decisive else 'counterexample'] = witness['id']
            trace['unevaluated'] = (len(self.objects) - len(trace['excluded'])
                                    - len(trace['unresolved']) - len(trace['qualifying']))
            return trace
        return super().condition(node, obj)

    def sets(self, node, trace):
        field = node['field']
        counts = Counter()
        projected = trace['projected'] = {}
        gaps = trace['projection_gaps'] = {}
        for obj in self.select(node, trace):
            value, gap = base._value(obj, field)
            if gap:
                gaps[obj['id']] = gap
            else:
                values = value if field in m.SETS else [value]
                self.charge(len(values))
                projected[obj['id']] = values
                counts.update(values)
        partial = bool(trace['unresolved'] or gaps)
        threshold = (len(trace['qualifying']) if node['op'] == 'intersection'
                     else node.get('at_least', 1))
        members = sorted(key for key, n in counts.items() if n >= threshold)
        if partial and node['op'] == 'intersection':
            members = []
        trace.update(field=field, members=members, **prior._quantity(
            None if partial else len(members), len(members)))
        if 'at_least' in node:
            trace['at_least'] = threshold
            trace['groups'] = [dict(member=k, confirmed=counts[k]) for k in sorted(counts)]
        return trace

    def count(self, node, obj):
        op = node['op']
        trace = self.trace(node)
        if op in _SETS:
            return self.sets(node, trace)
        if op in ('aggregate', 'median'):
            reduce = node.get('reduce', 'median')
            term = node.get('term', dict(op='mana_value'))
            projected = {o['id']: self.evaluate(term, o) for o in self.select(node, trace)}
            trace.update(reduce=reduce, projected=projected,
                         **_reduction(reduce, projected.values(), len(trace['unresolved'])))
            return trace
        terms = []
        for selected in self.select(node, trace):
            terms.append(dict(value=1) if op == 'objects' else self.cost(selected, node['policy']))
        trace.update(prior._total(terms, gaps=bool(trace['unresolved'])))
        if op == 'symbols':
            trace['policy'] = node['policy']
        return trace

    def set_size(self, node, obj):
        left = self.evaluate(node['left'], obj)
        right = self.evaluate(node['right'], obj)
        self.charge(1 + len(left['members']) + len(right['members']))
        a, b = set(left['members']), set(right['members'])
        operation = node['operation']
        if operation == 'union':
            members = a | b
        elif operation == 'intersection':
            members = a & b
        else:
            # A gap on the right could remove any known member on the left.
            members = a - b if right['value'] is not None else set()
        partial = left['value'] is None or right['value'] is None
        return dict(op='set_size', operation=operation, left=left, right=right,
                    members=sorted(members), **prior._quantity(
                        None if partial else len(members), len(members)))

    def evaluate(self, node, obj):
        op = node['op']
        if op == 'set_size':
            return self.set_size(node, obj)
        if op in (*_SETS, 'aggregate', 'median'):
            self.charge(1)
            return self.count(node, obj)
        if op in ('mana_value', 'cost') and 'up' in node:
            target = self.stack[-1 - node['up']]
            return dict(super().evaluate(node, target), up=node['up'], object_id=target['id'])
        return super().evaluate(node, obj)


def evaluate(definition, state, bindings, variables):
    """Return bounded gross alternatives and their mechanical evidence."""
    definition, state, bindings, variables = m.own([definition, state, bindings, variables])
    schema.context(state, bindings, variables)
    check = _normalize(definition, bindings)
    inventory = symbols.inventory(state)
    engine = _Evaluation(state['objects'], inventory, check.policies, variables)
    keys = sorted(check.choices)
    domains = [[bindings[k]] if k in bindings else check.choices[k] for k in keys]
    alternatives = []
    remaining = base.MAX_TRACE_BYTES
    for values in product(*domains):
        row = engine.alternative(definition['outputs'], dict(zip(keys, values)))
        try:
            remaining -= len(contract.owned(row, limit=remaining))
        except contract.PilotError as exc:
            raise m.Invalid('TRACE_LIMIT') from exc
        alternatives.append(row)
    pending = sorted(check.choices.keys() - bindings.keys())
    status = 'EVALUATED' if alternatives[0]['resolved'] else 'UNRESOLVED'
    result = m.own(dict(status='CHOICE_REQUIRED' if pending else status, pending=pending,
                        alternatives=alternatives, scope='GROSS_POTENTIAL_ONLY', work=engine.work),
                   base.MAX_TRACE_BYTES)
    result.update(
        definition_id=contract.identity(VERSION, definition, 'definition_id'),
        policy_ids={k: contract.identity('mechanical-contribution-v1', p, 'policy_id')
                    for k, p in check.policies.items()},
        features=sorted(check.features), extensions=sorted(check.extensions),
        inventory=inventory,
        families=sorted({item['family'] for items in inventory.values() for item in items}))
    return m.own(result, m.REPORT_BYTES)
