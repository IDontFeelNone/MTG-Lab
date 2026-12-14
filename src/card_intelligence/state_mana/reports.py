"""Source-aware state mana consumer and exact, independently anchored replay."""
import hashlib
from pathlib import Path
import re

from card_rules_pilot import contract
from .. import candidate_snapshot_v3 as predecessor
from ..candidate_evidence_v2 import identity
from . import model as m
from .evaluation import compute
from .recognition import inspect_candidate, recognize_field
from .rules import dependencies

VERSION = 'state-mana-report-v1'
_ROOT = Path(__file__).resolve().parents[2]
_REVIEW = _ROOT.parent / 'reference-reviews'
_MODULES = ('__init__', '__main__', 'model', 'evaluation', 'recognition', 'rules', 'reports')
_AUTHORITY = dict(interpretation='REQUIRES_REVIEW', state='HYPOTHETICAL',
                  canonical_admission=False, semantic_acceptance=False, gameplay=False,
                  payment=False, choice_executed=False, legal_activation='NOT_ESTABLISHED',
                  tap_eligibility='UNKNOWN', actual_output='UNKNOWN', net_resources='UNKNOWN',
                  use_output_to_pay_activation=False, replacements='NOT_EVALUATED')


def dependency_inventory():
    """Extend the existing finite closure without altering any historical file."""
    pins = predecessor.dependency_inventory()
    size = sum((_ROOT / name).stat().st_size for name in pins)
    package = Path(__file__).resolve().parent
    for module in _MODULES:
        path = package / (module + '.py')
        m.require(path.is_file() and not path.is_symlink(), 'IMPLEMENTATION_MISMATCH')
        with path.open('rb') as stream:
            data = stream.read(524289)
        m.require(len(data) <= 524288 and len(data) == path.stat().st_size, 'IMPLEMENTATION_MISMATCH')
        size += len(data)
        pins[path.relative_to(_ROOT).as_posix()] = hashlib.sha256(data).hexdigest()
    m.require(len(pins) == 354 + len(_MODULES) and size <= 8 * 1024**2, 'IMPLEMENTATION_LIMIT')
    return pins


def implementation_identity():
    return identity('state-mana-implementation-v1', dict(files=dependency_inventory()))


_IMPORTED = implementation_identity()


def _reading(request, query, controls):
    if 'candidate' in request:
        m.require(query is not None and type(controls) is dict, 'NATIVE_CONTROLS_REQUIRED')
        return inspect_candidate(query, review_root=_REVIEW, request=request['candidate'],
                                 implementation=_IMPORTED, **controls)
    m.require(query is None and controls is None, 'UNEXPECTED_EVIDENCE_CONTROLS')
    if 'synthetic' in request:
        synthetic = request['synthetic']
        m.fields(synthetic, ('text', 'index', 'scope_assumption'))
        return recognize_field(**synthetic, implementation=_IMPORTED)
    return dict(source=dict(kind='STRUCTURED_HYPOTHESIS'), definition=request['definition'],
                diagnostics=[], review_status='requires_review')


def evaluate(request, *, query=None, controls=None):
    """Recompute from explicit inputs. Native controls never come from JSON."""
    request = m.own(request)
    m.fields(request, ('state', 'choice', 'premises'), ('definition', 'synthetic', 'candidate'))
    m.require(len(request) == 4, 'ONE_SOURCE_REQUIRED')
    m.normalize_state(request['state'])
    if 'definition' in request:
        m.normalize_definition(request['definition'])
    m.require(implementation_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    reading = _reading(request, query, controls)
    definition = reading['definition']
    definition_id = result = rules = None
    if definition is None:
        m.require(request['choice'] is None and request['premises'] is None, 'NO_SELECTED_DEFINITION')
    else:
        definition_id = identity('state-mana-definition-v1', definition)
        result = compute(definition, request['state'], request['choice'])
        rules = dependencies(review_root=_REVIEW, features=frozenset(result['features']),
                             definition_id=definition_id, premises=request['premises'])
    record = dict(version=VERSION, implementation_id=_IMPORTED, definition_id=definition_id,
                  input_id=identity('state-mana-request-v1', request), request=request, reading=reading,
                  evaluation=result, dependencies=rules, authority=_AUTHORITY,
                  status='NO_DEFINITION' if result is None else result['status'])
    if 'candidate' in request:
        contract.exact(_reading(request, query, controls), reading)
    m.require(implementation_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    return m.own(contract.seal(VERSION, record, 'report_id'), m.REPORT_BYTES)


def replay(request, report, *, expected_id, query=None, controls=None):
    """Require an independently retained ID and inputs, then repeat live intake."""
    report = m.own(report, m.REPORT_BYTES)
    m.require(type(expected_id) is str and re.fullmatch('sha256:[a-f0-9]{64}', expected_id)
              and type(report) is dict and report.get('report_id') == expected_id,
              'EXPECTED_REPORT_MISMATCH')
    current = evaluate(request, query=query, controls=controls)
    m.require(current['report_id'] == expected_id, 'STALE_REPORT')
    contract.exact(report, current, limit=m.REPORT_BYTES)
    return current
