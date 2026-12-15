"""Evaluate bounded procedure alternatives with fresh identity and input checks."""
import hashlib
from pathlib import Path

from card_rules_pilot import contract
from ..mana_qualification import reports as previous
from ..state_mana import model as m
from ..state_mana.reports import _AUTHORITY
from . import sequence

VERSION = 'mechanical-procedure-report-v1'
_ROOT = Path(__file__).resolve().parents[2]
_MODULES = {
    'card_intelligence/procedures': ('__init__', '__main__', 'reports', 'sequence', 'costs',
                                     'allocation', 'population', 'coverage', 'fictional'),
    'gameplay_rules': ('__init__', 'errors', 'models', 'session', 'engine', 'snapshots',
                       'capabilities', 'costs'),
    'probability': ('__init__', 'resource_assignment', 'draw_access'),
}


def dependency_inventory():
    pins = previous.dependency_inventory()
    for package, modules in _MODULES.items():
        for module in modules:
            key = f'{package}/{module}.py'
            path = _ROOT / key
            m.require(path.resolve() == path and path.is_file(), 'IMPLEMENTATION_MISMATCH')
            with path.open('rb') as stream:
                data = stream.read(524289)
            m.require(len(data) <= 524288 and len(data) == path.stat().st_size, 'IMPLEMENTATION_LIMIT')
            digest = hashlib.sha256(data).hexdigest()
            m.require(pins.get(key, digest) == digest, 'IMPLEMENTATION_MISMATCH')
            pins[key] = digest
    m.require(len(pins) == 384 and sum((_ROOT / k).stat().st_size for k in pins) <= 8 * 1024**2,
              'IMPLEMENTATION_LIMIT')
    return pins


def implementation_identity():
    return contract.identity('mechanical-procedure-implementation-v1',
                             dict(files=dependency_inventory()), 'implementation_id')


_IMPORTED = implementation_identity()


def _dependencies(result):
    gaps = {}
    for check in result['checks']:
        if check['status'] == 'UNKNOWN':
            gaps.setdefault('FACT_' + check['field'], []).append(check['action'])
    for index, row in enumerate(result['alternatives']):
        for key in set(row['pending'] + row['unsupported']):
            gaps.setdefault(key, []).append(index)
    return dict(assumptions=['SUPPLIED_CHARACTERISTICS', 'EXPLICIT_ORDER', 'IMMEDIATE_SOURCE_OUTPUT',
                             'ONE_USE_PER_TAP', 'DECLARED_SPENDING_ROUTES', 'FIXED_WINDOW'],
                unresolved=gaps, missing_authority=['EFFECTIVE_CHARACTERISTICS', 'LEGAL_COSTS',
                    'LEGAL_CHOICES', 'ACTIVATION_AND_CASTING_LEGALITY', 'REAL_EXECUTION'],
                outside_model=['CONTINUOUS_EFFECTS', 'REPLACEMENTS', 'TRIGGERS',
                               'STATE_BASED_ACTIONS', 'STACK_RESOLUTION'])


def evaluate(request):
    request = m.own(request)
    m.require(implementation_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    result = sequence.compute(m.own(request))
    record = dict(result, version=VERSION, implementation_id=_IMPORTED,
                  predecessor_id=previous.implementation_identity(),
                  input_id=contract.identity(sequence.VERSION, request, 'input_id'), request=request,
                  dependencies=_dependencies(result),
                  authority=dict(_AUTHORITY, legal_cast='NOT_ESTABLISHED',
                                 feasibility='CONDITIONAL_ON_DECLARATIONS'))
    m.require(implementation_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    return m.own(contract.seal(VERSION, m.own(record, m.REPORT_BYTES), 'report_id'), m.REPORT_BYTES)


def replay(request, report, *, expected_id):
    report = m.own(report, m.REPORT_BYTES)
    m.require(type(expected_id) is str and type(report) is dict and
              report.get('report_id') == expected_id, 'EXPECTED_REPORT_MISMATCH')
    current = evaluate(request)
    m.require(current['report_id'] == expected_id, 'STALE_REPORT')
    contract.exact(report, current, limit=m.REPORT_BYTES)
    return current
