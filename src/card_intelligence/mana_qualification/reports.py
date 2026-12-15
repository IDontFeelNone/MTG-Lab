"""Bound qualification, contribution and gross outputs with independent replay."""
import hashlib
from pathlib import Path

from card_rules_pilot import contract
from ..state_mana import model as m, reports as predecessor
from . import evaluation, model, recognition, rules, symbols

VERSION = 'mana-qualification-report-v1'
_MODULES = ('__init__', '__main__', 'model', 'evaluation', 'symbols', 'recognition', 'rules', 'reports')
_ROOT = Path(__file__).resolve().parents[2]


def dependency_inventory():
    pins = predecessor.dependency_inventory()
    size = sum((_ROOT / key).stat().st_size for key in pins)
    for module in _MODULES:
        path = Path(__file__).resolve().with_name(module + '.py')
        m.require(path.is_file() and not path.is_symlink(), 'IMPLEMENTATION_MISMATCH')
        with path.open('rb') as stream:
            data = stream.read(524289)
        m.require(len(data) <= 524288 and len(data) == path.stat().st_size, 'IMPLEMENTATION_LIMIT')
        size += len(data)
        pins[path.relative_to(_ROOT).as_posix()] = hashlib.sha256(data).hexdigest()
    m.require(len(pins) == 361 + len(_MODULES) and size <= 8 * 1024**2, 'IMPLEMENTATION_LIMIT')
    return pins


def implementation_identity():
    return contract.identity('mana-qualification-implementation-v1',
                             dict(files=dependency_inventory()), 'implementation_id')


_IMPORTED = implementation_identity()


def evaluate(request, *, query=None, controls=None):
    """Old requests remain owned by V1. Only the explicit new envelope opts in."""
    request = m.own(request)
    if type(request) is dict and 'choice' in request:
        return predecessor.evaluate(request, query=query, controls=controls)
    m.fields(request, ('state', 'variables', 'bindings', 'premises'),
             ('definition', 'synthetic', 'candidate'))
    m.require(len(request) == 5, 'ONE_SOURCE_REQUIRED')
    m.require(implementation_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    state = m.own(request['state'])
    bindings, variables = request['bindings'], request['variables']
    model.context(state, bindings, variables)
    inventory = symbols.inventory(state)
    if 'definition' in request:
        m.require(query is None and controls is None, 'UNEXPECTED_EVIDENCE_CONTROLS')
        reading = dict(predecessor=None, definition=m.own(request['definition']),
                       derivation=dict(operation='STRUCTURED_HYPOTHESIS'))
        m.require(type(reading['definition']) is dict, 'INVALID_DEFINITION')
    else:
        source = 'synthetic' if 'synthetic' in request else 'candidate'
        native = dict(state=state, choice=None, premises=None, **{source: request[source]})
        reading = recognition.read(native, query=query, controls=controls)
    definition = reading['definition']
    definition_id = result = dependencies = None
    policy_ids = {}
    if definition is None:
        m.require(not bindings and not variables and request['premises'] is None,
                  'NO_SELECTED_DEFINITION')
    else:
        features = model.normalize(definition, bindings)
        definition_id = contract.identity('mana-qualification-definition-v1', definition, 'definition_id')
        policy_ids = {key: contract.identity(symbols.VERSION, policy, 'policy_id')
                      for key, policy in definition['policies'].items()}
        result = evaluation.compute(definition, state, inventory, bindings, variables)
        families = {item['family'] for cost in inventory.values() for item in cost}
        dependencies = rules.dependencies(definition_id=definition_id, features=features,
                                          families=families, premises=request['premises'])
    if 'candidate' in request:
        # Revalidate mutable source evidence after evaluating the proposal.
        predecessor.replay(native, reading['predecessor'],
                           expected_id=reading['predecessor']['report_id'], query=query, controls=controls)
    m.require(implementation_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    record = dict(version=VERSION, implementation_id=_IMPORTED,
                  predecessor_id=predecessor.implementation_identity(), definition_id=definition_id,
                  input_id=contract.identity('mana-qualification-input-v1', request, 'input_id'),
                  request=request, inventory=inventory, policy_ids=policy_ids, reading=reading,
                  evaluation=result, dependencies=dependencies,
                  authority=dict(predecessor._AUTHORITY, legal_devotion='NOT_ESTABLISHED',
                                 actual_payment='NOT_PERFORMED', effective_state='UNKNOWN'),
                  status='NO_DEFINITION' if result is None else result['status'])
    return m.own(contract.seal(VERSION, record, 'report_id'), m.REPORT_BYTES)


def replay(request, report, *, expected_id, query=None, controls=None):
    """Fresh re-evaluation using independent inputs and a retained review identity."""
    request = m.own(request)
    if type(request) is dict and 'choice' in request:
        return predecessor.replay(request, report, expected_id=expected_id, query=query, controls=controls)
    report = m.own(report, m.REPORT_BYTES)
    m.require(type(expected_id) is str and type(report) is dict
              and report.get('report_id') == expected_id, 'EXPECTED_REPORT_MISMATCH')
    current = evaluate(request, query=query, controls=controls)
    m.require(current['report_id'] == expected_id, 'STALE_REPORT')
    contract.exact(report, current, limit=m.REPORT_BYTES)
    return current
