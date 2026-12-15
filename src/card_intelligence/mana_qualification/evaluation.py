"""Evaluate validated hypotheses with per-alternative projection evidence."""
from itertools import product
import operator

from card_rules_pilot import contract
from ..state_mana import evaluation as prior
from ..state_mana import model as m
from . import symbols

_COMPARE = dict(eq=operator.eq, ne=operator.ne, gt=operator.gt, lt=operator.lt,
                ge=operator.ge, le=operator.le)


def _total(values):
    # Every contribution is nonnegative. A known overflow cannot be
    # repaired by resolving a missing contribution.
    total = sum(v for v in values if v is not None)
    m.require(total <= m.MAX_QUANTITY, 'QUANTITY_LIMIT')
    return None if None in values else total


class _Evaluation(prior._Evaluation):
    """Use V1 arithmetic and work meter. No shared mutable state across requests."""

    def __init__(self, objects, inventory, policies, variables):
        super().__init__(objects)
        self.inventory = inventory
        self.policies = policies
        self.variables = variables

    def cost(self, obj, key):
        # Materialize a policy projection once per object and alternative. The
        # trace refers back to this table even for an excluded or uncertain row.
        target = self.projections.setdefault(key, {})
        oid = obj['id']
        if oid not in target:
            _, gap = prior._value(obj, 'mana_cost')
            if gap:
                target[oid] = dict(value=None, reason=gap)
            else:
                occurrences = self.inventory[oid]
                self.charge(len(occurrences))
                rows = [dict(symbols.project(item, self.policies[key], self.bindings,
                                             self.variables), position=item['position'])
                        for item in occurrences]
                target[oid] = dict(value=_total([r['value'] for r in rows]), contributions=rows)
        return dict(op='cost', policy=key, object_id=oid, value=target[oid]['value'])

    def condition(self, node, obj):
        self.charge(1)
        op = node.get('op')
        if 'field' in node:
            failed, gaps = prior._select(obj, [node], None)
            return dict(predicate=node, value=None if gaps else not failed, gaps=gaps)
        if op == 'compare':
            left = self.evaluate(node['left'], obj)
            right = self.evaluate(node['right'], obj)
            operands = (left['value'], right['value'])
            value = None if None in operands else _COMPARE[node['test']](*operands)
            return dict(op=op, test=node['test'], left=left, right=right, value=value)
        if op == 'selected':
            return dict(node, value=self.bindings[node['choice']] in node['in'])
        if op == 'not':
            term = self.condition(node['term'], obj)
            return dict(op=op, term=term, value=None if term['value'] is None else not term['value'])
        decisive = op == 'any'
        terms = []
        value = not decisive
        for child in node['terms']:
            trace = self.condition(child, obj)
            terms.append(trace)
            if trace['value'] is decisive:
                value = decisive
                break
            if trace['value'] is None:
                value = None
        return dict(op=op, terms=terms, unevaluated=len(node['terms'])-len(terms), value=value)

    def count(self, node, choice):
        matched, excluded, gaps, having, terms = [], {}, {}, {}, []
        for obj in self.objects:
            oid = obj['id']
            self.charge(1 + len(node['where']))
            failed, missing = prior._select(obj, node['where'], None)
            if failed:
                excluded[oid] = failed
                continue
            if 'having' in node:
                trace = having[oid] = self.condition(node['having'], obj)
                if trace['value'] is False:
                    excluded[oid] = 'having'
                    continue
                if trace['value'] is None:
                    missing['having'] = 'UNRESOLVED'
            if missing:
                gaps[oid] = missing
                continue
            matched.append(oid)
            if node['op'] == 'objects':
                terms.append(1)
            else:
                terms.append(self.cost(obj, node['policy'])['value'])
        total = _total(terms)
        trace = dict(op=node['op'], where=node['where'], qualifying=matched, excluded=excluded,
                     unresolved=gaps, having=having, value=None if gaps else total)
        if node['op'] == 'symbols':
            trace['policy'] = node['policy']
        return trace

    def evaluate(self, node, obj):
        # The inherited recursion passes its second argument through unchanged.
        # Named choices are resolved here, never by the V1 implicit choice node.
        op = node['op']
        if op in ('constant', 'objects', 'symbols', 'sum', 'product', 'minimum', 'maximum'):
            trace = super().evaluate(node, obj)
            if op == 'sum' and trace['value'] is None:
                _total([term['value'] for term in trace['terms']])
            return trace
        self.charge(1)
        if op == 'variable':
            value = self.variables.get(node['name'])
            return dict(node, value=value, reason='MISSING_VARIABLE' if value is None else 'SUPPLIED')
        if op == 'cost':
            return self.cost(obj, node['policy'])
        if op == 'mana_value':
            value, gap = prior._value(obj, op)
            return dict(op=op, value=value, reason=gap or 'SUPPLIED')
        if op == 'by_color':
            color = self.bindings[node['choice']]
            trace = self.evaluate(node['cases'][color], obj)
            return dict(op=op, choice=node['choice'], branch=color, result=trace, value=trace['value'])
        if op == 'if':
            test = self.condition(node['condition'], obj)
            if test['value'] is None:
                return dict(op=op, condition=test, branch=None, value=None)
            side = 'then' if test['value'] else 'otherwise'
            trace = self.evaluate(node[side], obj)
            return dict(op=op, condition=test, branch=side, result=trace, value=trace['value'])
        raise m.Invalid('UNSUPPORTED_OPERATION')

    def alternative(self, outputs, bindings):
        self.bindings, self.projections = bindings, {}
        components, groups = [], {}
        for item in outputs:
            kind = item['kind']
            if kind.startswith('$'):
                kind = bindings[kind[1:]]
            trace = self.evaluate(item['quantity'], None)
            components.append(dict(id=item['id'], kind=kind, quantity=trace['value'], trace=trace))
            groups.setdefault(kind, []).append(trace['value'])
        totals = {kind: _total(values) for kind, values in groups.items()}
        return dict(bindings=bindings, components=components, totals=totals,
                    projections=self.projections, resolved=None not in totals.values())


def compute(definition, state, inventory, bindings, variables):
    """Internal evaluator after complete structural and branch validation."""
    choices = definition['choices']
    keys = sorted(choices)
    domains = [[bindings[k]] if k in bindings else choices[k] for k in keys]
    engine = _Evaluation(state['objects'], inventory, definition['policies'], variables)
    alternatives = []
    remaining = prior.MAX_TRACE_BYTES
    for values in product(*domains):
        row = engine.alternative(definition['outputs'], dict(zip(keys, values)))
        remaining -= len(contract.owned(row, limit=prior.MAX_TRACE_BYTES))
        m.require(remaining >= 0, 'TRACE_LIMIT')
        alternatives.append(row)
    pending = sorted(choices.keys() - bindings.keys())
    status = 'EVALUATED' if alternatives[0]['resolved'] else 'UNRESOLVED'
    return m.own(dict(status='CHOICE_REQUIRED' if pending else status, pending=pending,
                       alternatives=alternatives, scope='GROSS_POTENTIAL_ONLY', work=engine.work),
                 prior.MAX_TRACE_BYTES)
