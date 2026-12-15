"""A fixed proposed order, explicit tap transitions and mutually exclusive plans."""
from itertools import product
from math import prod
from pathlib import Path

from .. import rules_reasoning as timing
from ..candidate_mana_costs import _prefix
from ..mana_qualification import evaluation as math_ops, model, symbols
from ..state_mana import model as m
from . import allocation, costs, population

VERSION = 'mechanical-procedure-v1'
_REVIEW = Path(__file__).resolve().parents[3] / 'reference-reviews'


def _routes(request):
    """Only forward spending edges are representable, even on a zero lot."""
    labels = []
    for item in [*request['sources'], request['proposal']]:
        model.name(item['id'])
        m.check_value('id', item['object'])
        labels.append(item['id'])
    m.require(len(set(labels)) == len(labels), 'DUPLICATE_ACTION')
    for index, item in enumerate(request['pool'] + request['sources']):
        start = max(0, index - len(request['pool']) + 1)
        uses = item['uses']
        m.require(type(uses) is list and len(uses) <= len(labels)
                  and all(k in labels[start:] for k in uses) and len(set(uses)) == len(uses),
                  'INVALID_SPENDING_ROUTE')


def _validate(q):
    m.fields(q, ('version', 'actor', 'state', 'variables', 'window', 'proposal', 'sources', 'pool'))
    m.require(q['version'] == VERSION, 'UNSUPPORTED_PROCEDURE')
    m.check_value('id', q['actor'])
    model.context(q['state'], {}, q['variables'])
    symbols.inventory(q['state'])
    m.fields(q['window'], ('priority', 'active', 'main', 'empty_stack'))
    m.require(all(v in timing.TRUTH for v in q['window'].values()), 'INVALID_WINDOW')
    p = q['proposal']
    m.fields(p, ('id', 'object', 'kind', 'speed'), ('cost', 'modes', 'condition', 'surcharge',
                                                      'policies', 'targets'))
    m.require(p['kind'] in ('cast', 'activate') and p['speed'] in ('main', 'priority'),
              'UNSUPPORTED_PROPOSAL')
    m.require(('cost' in p) == (p['kind'] == 'activate') and type(p.get('cost', [])) is list,
              'INVALID_COST')
    m.require(type(q['sources']) is list and len(q['sources']) <= 6
              and type(q['pool']) is list and len(q['pool']) <= 24, 'PROCEDURE_LIMIT')
    for lot in q['pool']:
        m.fields(lot, ('id', 'kind', 'amount', 'uses'))
        model.name(lot['id'])
    for item in q['sources']:
        m.fields(item, ('id', 'object', 'definition', 'bindings', 'uses', 'timing'))
    _routes(q)
    initial = [dict(lot, after=-1) for lot in q['pool']]
    allocation.allocate(initial, [])
    return initial


def _timing(item, kind):
    """Admit only the existing payment-window question against the retained context."""
    route = item['timing']
    m.fields(route, ('characteristics', 'state'))
    report = timing.load_rules_reasoner(
        review_root=_REVIEW, expected_context_id=timing.CONTEXT_ID).assess(dict(
            schema_version=timing.INPUT_VERSION, question=timing.QUESTION,
            scenario_id=item['id'], evidence_context_id=timing.CONTEXT_ID, **route)).to_dict()
    required = ('SPELL_CASTING' if kind == 'cast' else 'ABILITY_ACTIVATION') + '_MANA_PAYMENT'
    m.require(route['state']['mana_payment_request'] == required, 'PAYMENT_CONTEXT_MISMATCH')
    return report


def _facts(checks, label, obj, expected):
    for field, value in expected.items():
        fact = obj.get(field)
        gap = fact.get('status') if type(fact) is dict else None
        status = 'UNKNOWN' if fact is None or gap else 'YES' if fact == value else 'NO'
        checks.append(dict(action=label, object=obj['id'], field=field, expected=value,
                           actual=fact, status=status))


def _tap(checks, item, objects, actor):
    obj = objects[item['object']]
    _facts(checks, item['id'], obj, dict(zone='battlefield', controller=actor, tapped=False))
    obj['tapped'] = True


def _targets(proposal, objects, checks):
    """Pin declared distinct target references to zones and supplied predicates."""
    targets = proposal.get('targets', [])
    m.require(type(targets) is list and len(targets) <= 8, 'TARGET_LIMIT')
    seen = set()
    for target in targets:
        m.fields(target, ('object', 'zone', 'where'))
        identifier = target['object']
        m.check_value('id', identifier)
        m.check_value('zone', target['zone'])
        m.require(identifier in objects and identifier not in seen, 'INVALID_TARGET_REFERENCE')
        seen.add(identifier)
        obj = objects[identifier]
        _facts(checks, proposal['id'], obj, dict(zone=target['zone']))
        where = target['where']
        features = set()
        m._selector(where, features)
        m.require('choice' not in features, 'NAMED_CHOICE_REQUIRED')
        count = dict(op='objects', where=where)
        definition = _query([('match', count)], {})
        result = population.evaluate(definition, dict(objects=[obj]), {}, {})
        component = result['alternatives'][0]['components'][0]
        checks.append(dict(action=proposal['id'], object=identifier, field='target_filter',
                           evidence=component['trace'], status={1: 'YES', 0: 'NO',
                                                               None: 'UNKNOWN'}[component['quantity']]))


def _query(expressions, policies):
    # Distinct projection channels keep the independent quantities separate.
    return dict(version=population.VERSION, choices={}, policies=policies, cost='{T}',
                outputs=[dict(id=k, kind=m.KINDS[i], quantity=v)
                         for i, (k, v) in enumerate(expressions)])


def _terms(p, state, variables, checks):
    gate = dict(op='if', condition=p['condition'], then=dict(op='constant', value=1),
                otherwise=dict(op='constant', value=0)) if 'condition' in p else dict(op='constant', value=1)
    extra = p.get('surcharge', dict(op='constant', value=0))
    result = population.evaluate(_query([('gate', gate), ('extra', extra)], p.get('policies', {})),
                                 state, {}, variables)
    gate, extra = result['alternatives'][0]['components']
    checks.append(dict(action=p['id'], field='condition',
                       status={1: 'YES', 0: 'NO', None: 'UNKNOWN'}[gate['quantity']]))
    return dict(condition=gate['trace'], surcharge=extra['trace'], policy_ids=result['policy_ids'],
                projections=result['alternatives'][0]['projections'])


def _scenario(q, initial, checks, steps, selected, mode):
    lots, demands, choices = list(initial), [], {}
    pending = list(mode['pending'])
    lower_lots = list(initial)
    for i, (step, row) in enumerate(zip(steps, selected)):
        action = step['id']
        choices[action] = row['bindings']
        demands.append(dict(id=action, cost=step['cost']))
        if not row['resolved']:
            pending.append('PRODUCTION_' + action)
        if step['timing'] is not None:
            current = step['timing']['input']['state']['current_mana_output']
            positive = any(math_ops._lower(part['trace']) for part in row['components'])
            if current != 'UNKNOWN' and (positive or row['resolved']):
                m.require(positive == (current == 'NONZERO'), 'OUTPUT_DECLARATION_MISMATCH')
        for part in row['components']:
            lot = dict(id=action + ':' + part['id'], kind=part['kind'],
                       after=i, uses=step['uses'], amount=math_ops._lower(part['trace']))
            lower_lots.append(lot)
            if part['quantity'] is not None:
                lots.append(lot)
        allocation._check_subtotals(lower_lots, demands)
    p = q['proposal']
    demands.append(dict(id=p['id'], cost=mode['known']))
    failed = any(check['status'] == 'NO' for check in checks)
    uncertain = any(check['status'] == 'UNKNOWN' for check in checks)
    plan = consequence = None
    witness = []
    if mode['unsupported']:
        status = 'UNSUPPORTED'
    elif pending:
        status = 'INFEASIBLE' if failed else 'UNRESOLVED'
    else:
        plan = allocation.allocate(lots, demands)
        if not plan['feasible'] or failed:
            status = 'INFEASIBLE'
        elif uncertain:
            status = 'UNRESOLVED'
        else:
            status = 'FEASIBLE'
            witness = costs.witness(lots, demands, plan)
            taps = [s['object'] for s in steps]
            if p['kind'] == 'activate':
                taps.append(p['object'])
            consequence = dict(tapped=taps, remaining=plan['remaining'],
                               proposed_stack_entry=dict(kind=p['kind'], origin=p['object']),
                               resolution='OUT_OF_SCOPE')
    return dict(status=status, bindings=choices, modes=mode['modes'], pending=pending,
                unsupported=mode['unsupported'], known_lots=lots, known_demands=demands,
                allocation=plan, steps=witness, conditional_consequence=consequence)


def compute(q):
    """Consume a private working copy. Changes exist only along the assumed prefix."""
    initial = _validate(q)
    objects = {obj['id']: obj for obj in q['state']['objects']}
    p = q['proposal']
    m.require(all(a['object'] in objects for a in [*q['sources'], p]), 'MISSING_OBJECT')
    checks = [dict(action=p['id'], field=k, status=v) for k, v in q['window'].items()
              if k == 'priority' or p['speed'] == 'main']
    steps, domains = [], []
    terms = None
    for item in q['sources']:
        label = item['id']
        route = None
        if item['timing'] is not None:
            if terms is None:
                # Fix targets and demands before tapping any payment-window source.
                _targets(p, objects, checks)
                terms = _terms(p, q['state'], q['variables'], checks)
            route = _timing(item, p['kind'])
            status = {'PAYMENT_TIMING_EXCEPTION_APPLIES': 'YES',
                      'NEEDS_FACTS': 'UNKNOWN'}.get(route['decision'], 'NO')
            checks.append(dict(action=label, field='payment_exception', status=status))
        else:
            m.require(terms is None, 'PROCEDURE_ORDER')
            checks.append(dict(action=label, field='priority', status=q['window']['priority']))
        result = population.evaluate(item['definition'], q['state'], item['bindings'], q['variables'])
        prefix = _prefix(item['definition']['cost'])
        steps.append(dict(id=label, object=item['object'], timing=route, uses=item['uses'],
                          cost=dict(generic=int(prefix['digits']) if prefix else 0),
                          production=result))
        domains.append(result['alternatives'])
        _tap(checks, item, objects, q['actor'])
    if terms is None:
        _targets(p, objects, checks)
        terms = _terms(p, q['state'], q['variables'], checks)
    if p['kind'] == 'cast':
        card = objects[p['object']]
        _facts(checks, p['id'], card, dict(zone='hand', owner=q['actor']))
        tokens = card.get('mana_cost')
    else:
        _tap(checks, p, objects, q['actor'])
        tokens = p['cost']
    modes = costs.options(tokens, p.get('modes', {}), q['variables'], terms['surcharge'])
    m.require(prod(map(len, domains)) * len(modes) <= model.MAX_ALTERNATIVES, 'ALTERNATIVE_LIMIT')
    plans = [_scenario(q, initial, checks, steps, rows, mode)
             for rows in product(*domains) for mode in modes]
    pending = any(s['production']['pending'] for s in steps) or len(modes) > 1
    return dict(checks=checks, sources=steps, terms=terms, alternatives=plans,
                status='CHOICE_REQUIRED' if pending else plans[0]['status'])
