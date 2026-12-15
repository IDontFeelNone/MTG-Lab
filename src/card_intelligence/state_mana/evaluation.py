"""Pure bounded selection, occurrence counting and gross-output arithmetic."""
import math
import re
from . import model as m

MAX_WORK = 32768
MAX_TRACE_BYTES = 262144


def _value(obj, field):
    """Only concrete declarations are facts in this hypothetical population."""
    if field not in obj:
        return None, 'MISSING'
    value = obj[field]
    if type(value) is dict:
        return None, value['status']
    return value, None


def _resolve(value, choice):
    return choice if value == m.CHOSEN else value


def _select(obj, where, choice):
    failed, gaps = [], {}
    for index, predicate in enumerate(where):
        field = predicate['field']
        actual, gap = _value(obj, field)
        if gap:
            gaps[field] = gap
            continue
        test, = predicate.keys() - {'field'}
        target = predicate[test]
        candidates = target if type(target) is list else [target]
        values = actual if field in m.SETS else [actual]
        if field in ('colors', 'color_identity'):
            candidates = [_resolve(item, choice) for item in candidates]
        hit = any(item in values for item in candidates)
        if hit == (test in ('not', 'not_in')):
            failed.append(index)
    # A witnessed false conjunct excludes even if other fields are missing.
    return failed, gaps


def _ordinary(token):
    body = token[1:-1]
    if body in m.KINDS:
        return body
    if re.fullmatch('0|[1-9][0-9]?', body):
        return 'generic'
    return None


class _Evaluation:
    def __init__(self, objects):
        self.objects = objects
        self.work = 0

    def charge(self, units):
        self.work += units
        m.require(self.work <= MAX_WORK, 'WORK_LIMIT')

    def count(self, node, choice):
        symbol = _resolve(node.get('symbol'), choice)
        matched, excluded, gaps, contributions = [], {}, {}, {}
        total = 0
        for obj in self.objects:
            key = obj['id']
            self.charge(1 + len(node['where']))
            failed, missing = _select(obj, node['where'], choice)
            if failed:
                excluded[key] = failed
                continue
            if missing:
                gaps[key] = missing
                continue
            matched.append(key)
            if symbol is None:
                total += 1
                continue
            cost, gap = _value(obj, 'mana_cost')
            if gap:
                gaps[key] = {'mana_cost': gap}
                continue
            self.charge(len(cost))
            kinds = [_ordinary(token) for token in cost]
            if None in kinds:
                gaps[key] = {'mana_cost': 'UNSUPPORTED_SYMBOL_CLASS',
                             'positions': [i for i, kind in enumerate(kinds) if kind is None]}
                continue
            # A generic numeral denotes one occurrence, never that many symbols.
            indices = [i for i, kind in enumerate(kinds) if kind == symbol]
            contributions[key] = indices
            total += len(indices)
        trace = dict(op=node['op'], where=node['where'], qualifying=matched,
                     excluded_by_predicate=excluded, unresolved=gaps,
                     value=None if gaps else total)
        if symbol is not None:
            trace.update(symbol=symbol, contributing_positions=contributions)
        return trace

    def evaluate(self, node, choice):
        self.charge(1)
        op = node['op']
        if op == 'constant':
            return dict(node)
        if op in ('objects', 'symbols'):
            return self.count(node, choice)
        if op == 'by_color':
            branch = self.evaluate(node['cases'][choice], choice)
            return dict(op=op, branch=choice, evaluation=branch, value=branch['value'])
        terms = [self.evaluate(term, choice) for term in node['terms']]
        values = [term['value'] for term in terms]
        if None in values:
            value = None
        elif op == 'product':
            # At most five bounded integers. Check the exact node result so
            # reordering factors (including zero) cannot change acceptance.
            value = math.prod(values)
        elif op == 'sum':
            value = sum(values)
        elif op == 'minimum':
            value = min(values)
        elif op == 'maximum':
            value = max(values)
        else:
            raise m.Invalid('UNSUPPORTED_OPERATION')
        m.require(value is None or value <= m.MAX_QUANTITY, 'QUANTITY_LIMIT')
        return dict(op=op, terms=terms, value=value)


def compute(definition, state, choice=None):
    """Evaluate the explicit domain only. No source, choice or payment authority."""
    definition, state, choice = m.own([definition, state, choice])
    features = m.normalize_definition(definition)
    m.normalize_state(state)
    choices = definition['choices']
    m.require(choice is None or choice in choices, 'INVALID_CHOICE')
    pending = bool(choices) and choice is None
    evaluator = _Evaluation(state['objects'])
    alternatives = []
    for color in choices if pending else [choice]:
        trace = evaluator.evaluate(definition['quantity'], color)
        alternatives.append(dict(choice=color, output=_resolve(definition['output'], color),
                                 quantity=trace['value'], trace=trace))
    status = 'UNRESOLVED' if alternatives[0]['quantity'] is None else 'EVALUATED'
    if pending:
        status = 'CHOICE_REQUIRED'
    return m.own(dict(status=status, alternatives=alternatives, features=sorted(features),
                       work=evaluator.work, scope='GROSS_POTENTIAL_ONLY'), MAX_TRACE_BYTES)
