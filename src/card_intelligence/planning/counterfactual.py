"""Explicit changes only, with finite proofs of minimum edit cardinality."""
from itertools import combinations

from ..state_mana import model as m
from . import search


def _apply(q, change):
    m.fields(change, ('subject', 'field', 'value'))
    subject, field, value = change['subject'], change['field'], change['value']
    m.require(type(subject) is str and type(field) is str, 'INVALID_EDIT')
    if subject == 'window':
        m.require(field in q['window'], 'INVALID_EDIT')
        row = q['window']
    elif subject == 'variables':
        row = q['variables']
    elif subject.startswith('lot:') and field == 'amount':
        row = next((x for x in q['pool'] if x['id'] == subject[4:]), None)
    elif (subject.startswith('object:') and field != 'id'
          and field in (*m.FIELDS, 'mana_cost')):
        row = next((x for x in q['state']['objects'] if x['id'] == subject[7:]), None)
    else:
        raise m.Invalid('INVALID_EDIT')
    m.require(row is not None, 'INVALID_EDIT')
    row[field] = value


def compare(request, edits):
    base, changes = m.own([request, edits])
    m.require(type(changes) is list and 1 <= len(changes) <= 4, 'EDIT_LIMIT')
    # The empty set is an essential control. A witness already available
    # before intervention needs no changes.
    from .domain import Domain
    domain = Domain(base)
    m.require(domain.objective['budget'] * (2 ** len(changes)) <= 1024, 'SCENARIO_BUDGET')
    paths = set()
    for change in changes:
        _apply(m.own(base), change)
        key = change['subject'], change['field']
        m.require(key not in paths, 'DUPLICATE_EDIT')
        paths.add(key)
    rows = []
    for size in range(len(changes) + 1):
        for indices in combinations(range(len(changes)), size):
            q = m.own(base)
            for index in indices:
                _apply(q, changes[index])
            result = search.compute(q)
            plans = result['plans']
            rows.append(dict(edits=list(indices), input_id=result['input_id'], status=result['status'],
                             complete=result['complete'], stop=result['stop'],
                             witness=plans[0]['id'] if plans else None,
                             obstacles=sorted(result['obstacles'])[:8]))
    successes = [r['edits'] for r in rows if r['witness']]
    first = len(successes[0]) if successes else None
    proved = first is not None and all(
        r['status'] == 'INFEASIBLE' for r in rows if len(r['edits']) < first)
    # Excluding a change must have been conclusively impossible in every
    # subset that omits it. Never treat a missing value as a negative.
    necessary = [i for i in range(len(changes)) if successes and all(
        r['status'] == 'INFEASIBLE' for r in rows if i not in r['edits'])]
    return dict(request=base, edits=changes, scenarios=rows, sufficient=successes,
                minimum_edits=first if proved else None, necessary=necessary,
                scope='ONLY_THE_DECLARED_EDIT_SUBSETS')
