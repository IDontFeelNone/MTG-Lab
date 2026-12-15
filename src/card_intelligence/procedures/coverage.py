"""Bounded evidence at PR 275. No access to the source artifact or provider data."""
from collections import Counter
import hashlib
import json
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_BASE = '981bd44b3f84e8d4bc27c6891e0c92dff45cede4'
_REVIEWS = 'reference-reviews/gameplay-rules-'
_FIXTURES = 'tests/fixtures/'
_FULL = 'FULLY_SUPPORTED'
_PART = 'PARTIALLY_SUPPORTED'
_GAP = 'UNSUPPORTED'
_UNCHECKED = 'UNVERIFIED'
_HOLD = 'BLOCKED_BY_EVIDENCE_OR_AUTHORITY'

# Closed inventory of original report inputs. The historical composite provides
# an independent expectation for each projection ID and ordered reference list.
_PROJECTIONS = {
    'foundational-projection':
        '6d4062e69f497d84f514b17d6ce26610c2ffa57b0eec5752044764e0602d9005',
    'foundational-dependencies':
        '962f22de3041fdc0fe5f3a5c1ff5d6f562f5c9c5628ee8da5d3eb9008417f4f2',
    'object-control-exceptions':
        '38d32800cfa380f12331c73a55c4733bb98dd0f9fb7b5ee39f07b214aceb1359',
    'zone-change-exceptions':
        'f495fc217a287ac2f379350f3eef2f5b7bac9ca350baddb3e561599055d06a51',
    'zone-change-direct-dependencies':
        'd56cca77c87f9698a2e06d6252aa5b860d57ad62531f402190ea142889d52c26',
    'bounded-casting-projection':
        '3152401d4042a42a1d2dbc869e3997f48bebbb476b0a93392b32fcdb4c67cc6d',
    'bounded-mana-ability-projection':
        'e558ef74088ceb241c782c7fdde9836f0cde7b5d7949ac2280efa00608498fb1',
    'bounded-mana-classification-projection':
        'f4ca9c16d6f84f529382501c6199f4902a6e25c08e1dc94c4f8d1055024662b7',
    'bounded-mana-stack-exception-projection':
        '2ca1e99bfbbc789b2cd410953af992529484f937254418d07df9ab2a4c675d21',
    'bounded-activated-ability-procedure-projection':
        '92c5cfaf55f7b9bb5d1e7858b4b23615bd8742dcbfaf04fd8f9748102a9760f8',
    'bounded-shared-target-declaration':
        'bdfb73ec399a210cb46dd9141b2ce55a4cb804b3df5ea865086d45e4950cd19e',
    'bounded-shared-target-allocation':
        '5d5b7a0f70ec657d6ab2f6f0c521b2db931f6380235d78efc46c23997984607a',
    'bounded-shared-proposal-legality':
        'ae4685d4efb0cbd738341ea0c3ff009e33f392e69b992b5a616f021632baf11b',
    'casting-stage-family-completion':
        '1d0cfb629b109ef1706c32be2371e265e633ccb47aab7399494620d492dd906a',
    'casting-permission-family':
        '4d873442ff5007f4e1548a106fdbb8af385114dd8a18f3a1cd999217c4f97a24',
    'mana-classification-source-context':
        '915765fb7926b28b80c7a4d952b3f2a84ec28d8a5a6bfb574ff53f1fd6a0cdad',
}
_HISTORIES = {
    'gameplay_session_v0': '20d5a83c8b89b41035720d938789d30ad7231ecba31e6858711a8cdfec2ec242',
    'turn_lifecycle_v1': '21deb5dc0f264d2acc14a6c08194b8874f2cefe5b04c47eeae63bd50f012aa1d',
    'turn_structure_v2': '7965cec355332657a614e90daf38ffb85590271cf4aa0a50e3f9275724946275',
    'draw_failure_v1': 'd8e8e91b7f9546f7d5bb5b5e99865e46498d2bc5951361e3443238f004ae2d04',
    'stack_abilities_v1': '3649b4ca844306600930787a140814d7a0acd4fb3d6f74c8f64f1a7f331ddeb1',
}
_ARTIFACT = (_REVIEWS + 'artifact-verification/artifact-verification-result.json',
             '12de7f578735f76cd189f5df20e01f498aebf11e41f6550a5d7fdb7415b855d8')
_POLICY = (_REVIEWS + 'source-versioning/permission-matrix.json',
           'd22d2a0d1e4a32be84575edf96163735b6a506b8eeee309f5a2ccbfaa2447c0a')
_READINESS = (_REVIEWS + 'artifact-verification/readiness.json',
              '366a9903a2500ce44eac0c82ed86595ac78d2a8746d2a41c72db0b9306bf67bc')
_COMPOSITE = (_REVIEWS + 'mana-classification-source-context/composite-coverage.json',
              'e2c3ca05713957d3f4389458e260fd4b97e3be36fc5641ae673d44b224055536')
_STATE = ('tests/fixtures/state_mana_v1/held_out.json',
          '22769380530034cbab1651e55d8c91a7a97c5011eefc0df2011ac6810a15c841')
_QUALIFY = ('tests/fixtures/mana_qualification_v1/held_out.json',
            '34c81d045af26a8fb2196558f7f2e996d44a6b3df1c28c743fa528202160daf8')

# Consumer membership only. Checked against behavior_context.CONTEXT_REFERENCES.
_LAND_CONTEXT = (
    '605.1', '605.1a', '605.1b', '605.2', '605.3', '605.3a', '605.3b',
    '605.3c', '605.4', '605.4a', '605.5', '605.5a', '605.5b', '115.6',
    '606.1', '606.2', '405.6c', '106.12', '106.12a', '106.12b', '614.15',
    '602.2', '602.2a', '601.2a',
)


def _require(condition):
    if not condition:
        raise ValueError('COVERAGE_EVIDENCE_MISMATCH')


def _read(name, pin):
    path = _ROOT
    for part in Path(name).parts:
        path = path / part
        _require(not path.is_symlink())
    _require(path.is_file())
    with path.open('rb') as stream:
        raw = stream.read(524289)
    _require(len(raw) <= 524288 and hashlib.sha256(raw).hexdigest() == pin)
    return json.loads(raw)


def _measure(unit, statuses, **evidence):
    counts = Counter(statuses.values())
    return dict(unit=unit, denominator=len(statuses), members=statuses,
                counts={s: counts[s] for s in (_FULL, _PART, _GAP, _UNCHECKED, _HOLD)},
                **evidence)


def _source():
    receipt = _read(*_ARTIFACT)
    readiness = _read(*_READINESS)
    matrix = _read(*_POLICY)
    artifact, = [row for row in matrix['components']
                 if row['component_id'] == 'designated-comprehensive-rules-artifact']
    operations = {key: row['status'] for key, row in artifact['permission_status'].items()}
    _require(set(operations) == set(matrix['operations'])
             and set(operations.values()) == {'NOT_ESTABLISHED'}
             and receipt['artifact_verification_result_id'] == readiness['verification_result_id'])
    binding = {key: receipt[key] for key in ('artifact_hash', 'byte_length', 'effective_date')}
    binding['verification_result_id'] = readiness['verification_result_id']
    return _measure(
        'Selected CR release available for complete ingestion now',
        {receipt['release_candidate_id']: _HOLD},
        evidence=[_ARTIFACT[0], _READINESS[0], _POLICY[0]], binding=binding,
        historical_verification=receipt['status'], currentness_as_of=readiness['currentness_as_of'],
        content_retained=receipt['content_retained'], fresh_verification=False,
        source_policy_clearance=readiness['source_policy_clearance'], operations=operations,
        gap='No authorized full artifact processing. Historical verification was local.')


def _inventory(binding):
    expected = _read(*_COMPOSITE)['findings']
    projections, references, edges = {}, [], {}
    for name, pin in _PROJECTIONS.items():
        path = _REVIEWS + name + '/projection.json'
        data = _read(path, pin)
        _require(all(data['source_binding'][k] == v for k, v in binding.items()))
        keys = [row['rule_reference'] for row in data['rules']]
        _require(len(keys) == data['selected_rule_count'])
        projections[path] = dict(projection_id=data['projection_id'], references=keys)
        references.extend(keys)
        for rule in data['rules']:
            key, anchor = rule['rule_reference'], rule['source_anchor']
            _require(anchor['artifact_hash'] == binding['artifact_hash']
                     and anchor['rule_reference'] == key
                     and 0 <= anchor['byte_start'] < anchor['byte_end'] <= binding['byte_length'])
            # Only fields with explicit numbered references. A missing field
            # supplies no dependency conclusion. No inferred section expansion.
            if 'direct_dependency_references' in rule:
                edges[key] = rule['direct_dependency_references']
    ids = {p['projection_id']: p['references'] for p in projections.values()}
    _require(ids == {p['projection_id']: p['projected_references']
                     for p in expected['projection_components']}
             and len(ids) == len(projections) == expected['total_projection_count']
             and references == expected['projected_references']
             and len(references) == len(set(references)) == expected['total_projected_rule_count'])
    targets = {target for values in edges.values() for target in values}
    return _measure(
        'Distinct anchored reference in retained composite', dict.fromkeys(references, _FULL),
        evidence=_COMPOSITE[0], projection_count=len(ids), projections=projections,
        direct_dependency_references=edges,
        targets_without_exact_unit=sorted(targets.difference(references)),
        gap='Reference matching alone cannot resolve sections, ranges or semantic dependencies.')


def _semantics(references):
    context = set(_LAND_CONTEXT)
    _require(context <= references.keys())
    return _measure(
        'Retained reference in the historical land interpretation context',
        {ref: _PART if ref in context else _UNCHECKED for ref in references},
        evidence=['src/card_rules_pilot/behavior_context.py', 'docs/LAND_SEMANTIC_DECISION_RECORD.md'],
        context_id='sha256:59eb902055e8f597f9b0761ac176ad37406365c53a87098e3dcf621a1c5df478',
        gap='Consumer context only. No CR closure. Other uses outside this sample are unassessed.')


def _computation():
    data = _read(*_STATE)
    # Classify whole definitions, preserving gaps even when the refusal is correct.
    statuses = {}
    for name in data['definitions']:
        cases = [case for case in data['cases'] if case['definition'] == name]
        _require(cases)
        resolved = sum('gross' in case for case in cases)
        statuses[name] = _FULL if resolved == len(cases) else (_PART if resolved else _GAP)
    return _measure(
        'State mana definition with gross output across its entire sealed panel',
        statuses, evidence=_STATE[0], freeze=data['freeze'],
        blockers={name: sorted({c['blocked'] for c in data['cases']
                                if c['definition'] == name and 'blocked' in c})
                  for name in statuses},
        gap='Original state-mana-v1 requests only. No implicit upgrade, effective state or payment.')


def _gameplay():
    histories = {}
    for fixture, pin in _HISTORIES.items():
        path = _FIXTURES + fixture + '/history.json'
        data = _read(path, pin)
        profile = data['execution_profile']
        _require(profile not in histories and profile.startswith('fictional-two-player-'))
        histories[profile] = dict(evidence=path, session_id=data['session_id'],
                                  verdicts=dict(Counter(e['status'] for e in data['entries'])))
    return _measure(
        'Fictional profile with exact primary history replay', dict.fromkeys(histories, _FULL),
        histories=histories, real_execution=_HOLD,
        gap='One history per profile. Unsupported actions, including combat, earn no capability credit.')


def _interactions():
    data = _read(*_QUALIFY)
    statuses = {group['id']: _FULL for group in data['compositions']}
    statuses.update({case['id']: _GAP for case in data['unsupported']})
    _require(len(statuses) == len(data['compositions']) + len(data['unsupported']))
    return _measure(
        'Original qualification interaction hypothesis with all expected alternative outcomes',
        statuses, evidence=_QUALIFY[0], original_freeze=data['freeze'],
        tested_implementation='sha256:fb72419511da4a0e8d0cbed4661662fe4fd4cab5e8ccd263968d9cb28b55ab7b',
        expected_statuses={g['id']: dict(Counter(c['expected']['status'] for c in g['cases']))
                           for g in data['compositions']},
        gap='Hand-derived hypothetical outcomes only. No new blind trial or real-game validation.')


def report():
    """Reconcile pinned historical evidence. The companion tests run the evaluators and replay."""
    try:
        source = _source()
        structured = _inventory(source['binding'])
        dimensions = dict(
            source_ingestion_and_availability=source,
            structured_rules=structured,
            semantic_interpretation=_semantics(structured['members']),
            deterministic_evaluation=_computation(),
            integrated_gameplay=_gameplay(),
            independent_interactions=_interactions(),
        )
    except OSError:
        raise ValueError('COVERAGE_EVIDENCE_UNAVAILABLE') from None
    return dict(version='mechanical-coverage-v1', baseline_commit=_BASE,
                scope='BASELINE_ONLY', global_cr_denominator=None,
                global_status=_HOLD, new_source_units=0, real_execution_authorized=False,
                verification='tests/test_mechanical_coverage.py', dimensions=dimensions)


def comparison():
    """Measure the same questions under explicit successor syntax, without rewriting fixtures."""
    from . import population, reports

    baseline = report()
    panel = _read(*_QUALIFY)
    old = baseline['dimensions']['independent_interactions']
    records = {}
    for group in panel['compositions']:
        rows = []
        for case in group['cases']:
            result = population.evaluate(dict(group['definition'], version=population.VERSION),
                                         case['state'], case['bindings'], case['variables'])
            observed = dict(status=result['status'], alternatives=[
                dict(bindings=row['bindings'], amounts=[c['quantity'] for c in row['components']],
                     totals=row['totals'], resolved=row['resolved']) for row in result['alternatives']])
            _require(observed == case['expected'])
            rows.append(case['id'])
        records[group['id']] = dict(original_expectations=rows)
    for case in panel['unsupported']:
        result = population.evaluate(dict(case['definition'], version=population.VERSION),
                                     case['state'], case['bindings'], case['variables'])
        _require(result['status'] == 'EVALUATED' and len(result['alternatives']) == 1)
        records[case['id']] = dict(projections=result['extensions'],
                                   quantities=result['alternatives'][0]['totals'])
    _require(records.keys() == old['members'].keys())
    return dict(baseline=baseline, implementation_id=reports.implementation_identity(),
                successor_representation=population.VERSION, computational_panel=records,
                verification='test_mechanical_population.MechanicalPopulation.test_frozen_questions',
                scope='Explicit synthetic computation. New answers need independent checks. '
                      'No change to source, semantic or gameplay authority.')
