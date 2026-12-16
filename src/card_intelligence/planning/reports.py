"""Evidence-bound planning, independent witness checks and exact replay."""
import hashlib
from pathlib import Path

from card_rules_pilot import contract
from ..procedures import reports as predecessor
from ..state_mana import model as m
from ..state_mana.reports import _AUTHORITY
from . import counterfactual, search

VERSION = 'mechanical-planning-report-v1'
CHANGES = 'mechanical-planning-changes-v1'
DETAIL = 'mechanical-planning-detail-v1'
_MODULES = ('__init__', '__main__', 'counterfactual', 'domain', 'fictional',
            'funding', 'projection', 'reports', 'search')
_ROOT = Path(__file__).resolve().parents[2]
_DECISIONS = ('order', 'bindings', 'goals', 'modes', 'targets')


def dependency_inventory():
    files = predecessor.dependency_inventory()
    for module in _MODULES:
        name = 'card_intelligence/planning/' + module + '.py'
        path = _ROOT / name
        m.require(path.resolve() == path and path.is_file() and name not in files,
                  'IMPLEMENTATION_MISMATCH')
        with path.open('rb') as stream:
            content = stream.read(524289)
        m.require(len(content) == path.stat().st_size <= 524288, 'IMPLEMENTATION_LIMIT')
        files[name] = hashlib.sha256(content).hexdigest()
    m.require(len(files) == 384 + len(_MODULES)
              and sum((_ROOT / k).stat().st_size for k in files) <= 8 * 1024**2,
              'IMPLEMENTATION_LIMIT')
    return files


def implementation_identity():
    return contract.identity('mechanical-planning-implementation-v1',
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
                                   'IMMEDIATE_SOURCE_RELEASE', 'RETAINED_PRIORITY',
                                   'NO_INTERVENING_ACTIONS', 'CAST_ORIGIN_LEAVES_PROJECTION',
                                   'NO_RESOLUTION', 'ONE_PAYMENT_WITNESS_PER_DECISION'],
                      outside_model=['EFFECTIVE_CHARACTERISTICS', 'COST_LEGALITY',
                                     'TRIGGERS', 'REPLACEMENTS', 'CONTINUOUS_EFFECTS',
                                     'REAL_EXECUTION'])
        record = contract.seal(version, m.own(result, m.REPORT_BYTES), 'report_id')
    except (TypeError, KeyError, IndexError) as exc:
        raise m.Invalid('INVALID_DECLARATION') from exc
    except contract.PilotError as exc:
        raise m.Invalid('INVALID_OR_EXCESSIVE_REPORT') from exc
    m.require(implementation_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    return m.own(record, m.REPORT_BYTES)


def evaluate(request):
    request = m.own(request)
    return _report(VERSION, lambda: dict(search.compute(request), request=request))


def changes(request, edits):
    return _report(CHANGES, lambda: counterfactual.compare(request, edits))


def detail(request, selection, *, verify=False):
    """Inspect an exact decision, or check a supplied positive witness without optimizing."""
    request = m.own(request)
    m.require(type(verify) is bool, "INVALID_CHECK_MODE")
    selected = m.own(selection, m.REPORT_BYTES)
    m.require(type(selected) is dict and set(_DECISIONS) <= selected.keys(), 'INVALID_DECISION')
    choice = {k: selected[k] for k in _DECISIONS}
    return _report(DETAIL, lambda: dict(search.inspect(request, choice, selected if verify else None),
                                        request=request, payment_checked=verify))


def replay(request, report, *, expected_id, edits=None):
    report = m.own(report, m.REPORT_BYTES)
    m.require(type(expected_id) is str and type(report) is dict and
              report.get('report_id') == expected_id, 'EXPECTED_REPORT_MISMATCH')
    current = evaluate(request) if edits is None else changes(request, edits)
    m.require(current['report_id'] == expected_id, 'STALE_REPORT')
    contract.exact(report, current, limit=m.REPORT_BYTES)
    return current


def coverage_panel():
    """Recompute fixed questions and reference controls against both native interfaces."""
    from ..procedures import coverage
    panel = {}
    for name, digest in (
            ('reverse', 'f212e562aa5531738416917a74c43a1e890020b29f0ad5ea0017964db1b642b1'),
            ('transfer', '283bbeba264c6f669091551a24436855193936083bccfdcf95e713f0af646886'),
            ('joint', '1b521ad5471bf0dee47e0e80a39c531ca70f199078e85550ffcfd422bd8482ba'),
            ('blocked', '4f02840dcd75df787d6cb23a80edbe9c46b61dfa1615d7c935dba9583d5feb51')):
        q = coverage._read('tests/fixtures/mechanical_planning_v1/' + name + '.json', digest)
        try:
            predecessor.evaluate(q)
        except m.Invalid as err:
            m.require(err.code == 'UNEXPECTED_OR_MISSING_FIELDS', 'PREDECESSOR_MISMATCH')
        else:
            raise m.Invalid('PREDECESSOR_MISMATCH')
        result = evaluate(q)
        panel[name] = dict(input_id=result['input_id'], planning_report_id=result['report_id'],
                           prior_interface='NO_DISCOVERY_REQUEST',
                           status=result['status'], complete=result['complete'],
                           decisions=result['evaluated'], solutions=len(result['plans']))
        if name in ('reverse', 'transfer'):
            # Manually provide the order that the earlier consumer requires.
            fixed = dict(q, version='mechanical-procedure-v1', proposal=q['goals'][0],
                         sources=q['sources'][::-1])
            del fixed['objective'], fixed['goals']
            control = predecessor.evaluate(fixed)
            panel[name]['manual_control'] = dict(report_id=control['report_id'],
                                                 status=control['status'])
    return dict(implementation_id=_IMPORTED, predecessor_id=predecessor.implementation_identity(),
                historical_dimensions=coverage.report(), questions=panel,
                verification=['tests/test_planning.py', 'tests/test_planning_reference.py'],
                scope='BOUNDED_HYPOTHETICAL_PLANNING_ONLY',
                new_source_units=0, new_rules_admissions=0, new_execution_profiles=0)
