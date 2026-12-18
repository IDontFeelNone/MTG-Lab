"""Evidence-bound planning, independent witness checks and exact replay."""
import hashlib
from itertools import combinations
from pathlib import Path

from card_rules_pilot import contract
from ..planning import reports as predecessor
from ..state_mana import model as m
from ..state_mana.reports import _AUTHORITY
from ..planning.counterfactual import _apply
from . import search

VERSION = 'mechanical-transitions-report-v1'
CHANGES = 'mechanical-transitions-changes-v1'
DETAIL = 'mechanical-transitions-detail-v1'
_MODULES = ('__init__', '__main__', 'engine', 'payment', 'reports', 'schema', 'search', 'state')
_ROOT = Path(__file__).resolve().parents[2]


def dependency_inventory():
    files = predecessor.dependency_inventory()
    for module in _MODULES:
        name = 'card_intelligence/transitions/' + module + '.py'
        path = _ROOT / name
        m.require(path.resolve() == path and path.is_file() and name not in files,
                  'IMPLEMENTATION_MISMATCH')
        with path.open('rb') as stream:
            content = stream.read(524289)
        m.require(len(content) == path.stat().st_size <= 524288, 'IMPLEMENTATION_LIMIT')
        files[name] = hashlib.sha256(content).hexdigest()
    m.require(len(files) == 393 + len(_MODULES)
              and sum((_ROOT / k).stat().st_size for k in files) <= 8 * 1024**2,
              'IMPLEMENTATION_LIMIT')
    return files


def implementation_identity():
    return contract.identity('mechanical-transitions-implementation-v1',
                             dict(files=dependency_inventory()), 'implementation_id')


_IMPORTED = implementation_identity()


def _report(version, build):
    m.require(implementation_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    try:
        result = build()
        result.update(version=version, implementation_id=_IMPORTED,
                      predecessor_id=predecessor.implementation_identity(),
                      authority=dict(_AUTHORITY, legal_cast='NOT_ESTABLISHED',
                                     feasibility='CONDITIONAL_ON_DECLARATIONS'),
                      assumptions=['SUPPLIED_CHARACTERISTICS', 'ONE_USE_PER_TAP',
                                   'RETAINED_PRIORITY', 'DECLARED_PASS_POLICY',
                                   'NO_UNDECLARED_INTERFERENCE', 'ORDERED_COSTS',
                                   'DEFERRED_LISTENERS', 'PERSISTENT_LOTS'],
                      outside_model=['EFFECTIVE_CHARACTERISTICS', 'COST_LEGALITY',
                                     'REPLACEMENTS', 'CONTINUOUS_EFFECTS', 'REAL_EXECUTION'])
        record = contract.seal(version, m.own(result, m.REPORT_BYTES), 'report_id')
    except (TypeError, KeyError, IndexError, AttributeError) as exc:
        raise m.Invalid('INVALID_DECLARATION') from exc
    except contract.PilotError as exc:
        raise m.Invalid('INVALID_OR_EXCESSIVE_REPORT') from exc
    m.require(implementation_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    return m.own(record, m.REPORT_BYTES)


def evaluate(request, *, prune=True):
    request = m.own(request)
    return _report(VERSION, lambda: dict(search.compute(request, prune=prune), request=request))


def detail(request, plan):
    request = m.own(request)
    return _report(DETAIL, lambda: dict(search.verify(request, plan), request=request))


def _compare(base, changes):
    m.require(type(changes) is list and 1 <= len(changes) <= 4, 'EDIT_LIMIT')
    domain = search.domain(base)
    m.require(domain.obj['budget'] * 2**len(changes) <= 1024, 'SCENARIO_BUDGET')
    def apply(q, change):
        if type(change) is dict and change.get('subject') in ('variables', 'window'):
            key = change['subject']
            if key not in q:
                q[key] = domain.q[key].copy()
        _apply(q, change)

    paths, rows = set(), []
    for change in changes:
        apply(m.own(base), change)
        paths.add((change['subject'], change['field']))
    m.require(len(paths) == len(changes), 'DUPLICATE_EDIT')
    for size in range(len(changes) + 1):
        for indices in combinations(range(len(changes)), size):
            q = m.own(base)
            for i in indices:
                apply(q, changes[i])
            result = search.compute(q)
            plans = result['plans']
            rows.append(dict(edits=list(indices), input_id=result['input_id'], status=result['status'],
                             complete=result['complete'], stop=result['stop'],
                             witness=plans[0]['id'] if plans else None,
                             obstacles=sorted(result['obstacles'])[:8]))
    successes = [r['edits'] for r in rows if r['witness']]
    minimum = min(map(len, successes), default=None)
    if any(not r['complete'] and not r['witness'] and len(r['edits']) < (minimum or 0) for r in rows):
        minimum = None
    return dict(request=base, edits=changes, scenarios=rows, sufficient=successes,
                minimum_edits=minimum, scope='ONLY_THE_DECLARED_EDIT_SUBSETS')


def changes(request, edits):
    return _report(CHANGES, lambda: _compare(m.own(request), m.own(edits)))


def replay(request, report, *, expected_id, edits=None, prune=True):
    report = m.own(report, m.REPORT_BYTES)
    m.require(type(expected_id) is str and type(report) is dict and
              report.get('report_id') == expected_id, 'EXPECTED_REPORT_MISMATCH')
    current = evaluate(request, prune=prune) if edits is None else changes(request, edits)
    m.require(current['report_id'] == expected_id, 'STALE_REPORT')
    contract.exact(report, current, limit=m.REPORT_BYTES)
    return current


def coverage_panel():
    """Keep predecessor denominators intact. Compare separately sealed questions."""
    from ..procedures import coverage
    panel = coverage._read('tests/fixtures/mechanical_transitions_v1/panel.json',
                           '0c2580f50672b65a5c33f72276504469cfb13b676f5d8409b2a75330a246d045')
    rows = {}
    for group, section in panel.items():
        cases = rows[group] = {}
        for name, q in section['requests'].items():
            result = search.compute(q)
            plans = result['plans']
            if plans:
                search.verify(q, plans[0])
            cases[name] = dict(status=result['status'], complete=result['complete'],
                               first=plans[0]['id'] if plans else None,
                               stop=result['stop'], obstacles=sorted(result['obstacles']),
                               input_id=result['input_id'])
    return dict(predecessor=predecessor.coverage_panel(), implementation_id=_IMPORTED,
                computational_questions=rows, new_source_units=0, new_rule_representations=0,
                new_semantic_admissions=0, new_execution_profiles=0,
                verification=['test_transition_reference', 'test_transition_fictional',
                              'test_transitions', 'test_transition_unseen'],
                global_cr_denominator=None)
