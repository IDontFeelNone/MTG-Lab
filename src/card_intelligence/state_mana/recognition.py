"""Pending written readings for original fixture evidence and synthetic text.

The immutable snapshot consumer retains admission, occurrence, face, permission
and source accounting. Recognition alone grants no evidence or game authority.
"""
import hashlib
import re

from providers.mtgjson.private_policy import PrivateResearchProfile
from .. import candidate_abilities as boundaries
from .. import candidate_mana as tap
from .. import candidate_mana_costs as costs
from .. import candidate_mana_families as families
from .. import candidate_snapshot_v3 as snapshot
from ..candidate_evidence_v2 import CandidateEvidenceError, identity, require
from .model import Invalid, normalize_definition, own

POLICY = 'pending-state-mana-reading-v1'
_TYPES = ('artifact', 'battle', 'creature', 'enchantment', 'land', 'planeswalker')
_SUBTYPES = ('Forest', 'Island', 'Mountain', 'Plains', 'Swamp')
_NOUNS = ('permanent', *_TYPES, *_SUBTYPES, 'artifact creature', 'enchantment creature')
_PLURALS = {term + ('' if term == 'Plains' else 's'): term for term in _NOUNS}
# One written quantity family with a projection onto objects or their symbols.
# Terms are from a closed project vocabulary, never supplied regular expressions.
_EFFECT = re.compile(
    r'(?:(?:Add (?P<fixed>(?:\{[WUBRGC]\}){1,8}))|'
    r'(?P<choice>Choose a color\. Add one mana of that color))'
    r' for each (?:(?P<symbol>\{[WUBRGC]\} symbol|symbol of that color) in mana costs of )?'
    r'(?P<noun>[A-Za-z]{1,16}(?: [a-z]{1,12})?) (?P<relation>you control|you own in exile)\.')


def _definition(cost, color, quantity):
    return dict(version='state-mana-v1', cost=cost, output=color, quantity=quantity,
                choices=list(families.COLORS) if color == 'chosen' else [])


def _scaled(expression, n):
    if n == 1:
        return expression
    return dict(op='product', terms=[dict(op='constant', value=n), expression])


def _effect(match, cost):
    noun = match['noun']
    if match['symbol']:
        noun = _PLURALS.get(noun)
    if noun not in _NOUNS:
        return None
    controlled = match['relation'] == 'you control'
    if not controlled and noun == 'permanent':
        return None
    where = [{'field': 'zone', 'is': 'battlefield' if controlled else 'exile'},
             {'field': 'controller' if controlled else 'owner', 'is': 'you'}]
    if noun != 'permanent':
        for term in noun.split(' '):
            field = 'subtypes' if term in _SUBTYPES else 'types'
            where.append({'field': field, 'is': term.capitalize()})
    expression = dict(op='objects', where=where)
    if match['symbol']:
        if match['symbol'] == 'symbol of that color':
            if not match['choice']:
                return None
            symbol = 'chosen'
        else:
            symbol = match['symbol'][1]
        expression.update(op='symbols', symbol=symbol)
    if match['choice']:
        return _definition(cost, 'chosen', expression)
    tokens = match['fixed']
    if tokens != tokens[:3] * (len(tokens) // 3):
        return None
    return _definition(cost, tokens[1], _scaled(expression, len(tokens) // 3))


def _passage(text, start):
    effect = families.witness_header(text, start)
    if effect is None:
        return None
    prefix = costs._prefix(text, start)
    tap_start = prefix.end() if prefix else start
    cost_end = tap_start + 3
    cost = text[start:cost_end]
    end = families.passage_end(text, start)
    if end is not None:
        # Recognize the exact passage using the unchanged fixed/choice policy.
        reading = families.recognize_passage(text[start:end])
        proposal = reading['proposal']
        written = proposal['written_characteristics']['effect']
        if reading['family_id'] == families.CHOICE:
            color, units = 'chosen', written['written_output_quantity']['quantity']
        elif len(written['symbols']) == 1:
            color, units = written['symbols'][0]['symbol'], written['symbols'][0]['quantity']
        else:
            # A heterogeneous output is a witnessed boundary but cannot be
            # compressed into one output color and one scalar quantity.
            return end, None, proposal['spans'], reading['policy_id']
        return end, _definition(cost, color, dict(op='constant', value=units)), proposal['spans'], reading['policy_id']
    match = _EFFECT.match(text, effect)
    if not match:
        return None
    end = match.end()
    literal = text[start:end]
    def span(a, b):
        return tap._span(literal, a - start, b - start)
    spans = dict(whole_passage=span(start, end), cost=span(start, cost_end),
                 tap_component=span(tap_start, cost_end), instruction=span(effect, end))
    if prefix:
        spans.update(generic_token=span(start, prefix.end()-2),
                     generic_digits=span(*prefix.span('digits')))
    for key in match.groupdict():
        if match[key]:
            spans[key] = span(*match.span(key))
    definition = _effect(match, cost)
    if definition is None:
        return None
    return end, definition, spans, POLICY


def _ranges(text, whole):
    """P (LF P)* [LF U]. No substring resumes after an opaque remainder."""
    _, diagnostics = boundaries._partition(text)
    if snapshot._FATAL.intersection(diagnostics):
        return [], diagnostics
    start, readings = 0, []
    while True:
        parsed = _passage(text, start)
        if parsed is None:
            if readings:
                return readings, ['OPAQUE_REMAINDER_NOT_SEGMENTED']
            return [], ['UNSUPPORTED_OR_UNCERTAIN_PREFIX']
        end = parsed[0]
        if end != len(text) and (whole or text[end] != '\n'
                                or families.witness_header(text, end+1) is None):
            return [], ['UNCERTAIN_CONTINUATION_OR_SEPARATOR']
        require(len(readings) < boundaries.MAX_SEGMENTS, 'too many subjects', 'RESOURCE_BUDGET')
        readings.append((start, *parsed))
        if end == len(text):
            return readings, []
        start = end + 1


def _selection(text, proof, implementation, index, scope, *, whole=False):
    require(type(index) is int and 0 <= index < boundaries.MAX_SEGMENTS,
            'bounded subject ordinal required', 'INVALID_INPUT')
    require(implementation is None or (type(implementation) is str and
            re.fullmatch(r'sha256:[a-f0-9]{64}', implementation)), 'invalid implementation', 'INVALID_INPUT')
    readings, diagnostics = _ranges(text, whole)
    field = dict(value=text, span=tap._span(text, 0, len(text)),
                 sha256=hashlib.sha256(text.encode()).hexdigest())
    field_id = identity('state-mana-field-v1', dict(source=proof, sha256=field['sha256']))
    regions, subjects = [], []
    cursor = 0
    def region(kind, end):
        nonlocal cursor
        literal = text[cursor:end]
        regions.append(dict(kind=kind, span=tap._span(text, cursor, end),
                            sha256=hashlib.sha256(literal.encode()).hexdigest()))
        cursor = end
    for start, end, definition, relative, policy in readings:
        require(cursor == start, 'noncontiguous field', 'ACCOUNTING_MISMATCH')
        region('PASSAGE', end)
        subject = dict(field_id=field_id, ordinal=len(subjects), implementation=implementation,
                       region=regions[-1], policy=policy, segmentation=POLICY)
        subjects.append(identity('state-mana-subject-v1', subject))
        if end < len(text):
            region('LF', end+1)
    if cursor < len(text) or not readings:
        region('UNRESOLVED', len(text))
    raw = text.encode()
    require(b''.join(raw[r['span']['start']:r['span']['end']] for r in regions) == raw,
            'source accounting mismatch', 'ACCOUNTING_MISMATCH')
    dependency = identity('state-mana-surroundings-v1', dict(field=field_id, subjects=subjects, regions=regions))
    result = dict(policy=POLICY, field=dict(field, field_id=field_id), regions=regions, source=proof,
                  index=index, subjects=subjects, scope_required=None, diagnostics=diagnostics, definition=None,
                  review_status='requires_review', semantic_authority='NOT_ESTABLISHED')
    if index >= len(readings):
        require(scope is None, 'unresolved selection cannot take a scope', 'SCOPE_ASSUMPTION_REQUIRED')
        diagnostics.append('NO_SUPPORTED_SUBJECT_AT_INDEX')
        return result
    start, end, definition, relative, policy = readings[index]
    offset = len(text[:start].encode())
    spans = {key: dict(span, start=span['start']+offset, end=span['end']+offset)
             for key, span in relative.items()}
    result.update(segment_id=subjects[index], interpretation_policy=policy, spans=spans,
                  transformation=dict(operation='REBASE_ORIGINAL_UTF8', relative_spans=relative,
                                      offset=offset))
    if len(readings) > 1 or diagnostics:
        result['scope_required'] = dict(field_id=field_id, segment_id=subjects[index],
            dependency_id=dependency, assumption=boundaries.SCOPE_HYPOTHESIS)
    if scope is None and result['scope_required']:
        diagnostics.append('SCOPE_ASSUMPTION_REQUIRED')
        return result
    require(scope == result['scope_required'], 'exact surrounding scope required', 'SCOPE_ASSUMPTION_REQUIRED')
    if definition is None:
        diagnostics.append('MULTIPLE_OUTPUT_COLORS_REQUIRE_VECTOR')
    else:
        normalize_definition(definition)
        result['definition'] = definition
        result['derivation'] = dict(operation='PENDING_WRITTEN_COMPONENTS', policy=policy,
            condition='HYPOTHETICAL_READING_ONLY', span_refs=sorted(spans))
    return result


def _owned(value):
    try:
        return own(value, limit=boundaries.REQUEST_BYTES)
    except Invalid:
        raise CandidateEvidenceError('INVALID_INPUT', 'bounded JSON request required') from None


def recognize_field(text, *, index=0, scope_assumption=None, implementation=None):
    """Pure synthetic helper. A text literal cannot establish source provenance."""
    require(type(text) is str and len(text) <= boundaries.TEXT_BYTES,
            'bounded synthetic field required', 'INVALID_INPUT')
    try:
        return _selection(text, dict(kind='UNVERIFIED_SYNTHETIC_TEXT'), implementation,
                          index, _owned(scope_assumption))
    except boundaries.CandidateSegmentationError as error:
        raise CandidateEvidenceError(error.code, 'synthetic field refused') from None


def inspect_candidate(query, *, review_root, request, implementation, **controls):
    """Only fresh, separately permissioned project fixtures can bind a reading."""
    req = _owned(request)
    require(type(req) is dict and set(req) == {'mode', 'card_id', 'printing_id', 'evidence_id',
            'reasoning', 'index', 'scope_assumption'} and req['reasoning'] is None,
            'one candidate selection required', 'INVALID_INPUT')
    index = req.pop('index')
    scope = req.pop('scope_assumption')
    require(type(index) is int and 0 <= index < boundaries.MAX_SEGMENTS
            and (req['mode'] != 'WHOLE_FIELD' or index == 0), 'invalid index', 'INVALID_INPUT')
    require(type(implementation) is str and re.fullmatch(r'sha256:[a-f0-9]{64}', implementation),
            'exact implementation required', 'INVALID_INPUT')
    authorization = controls.get('expected_authorization_scope')
    require(type(authorization) is str and authorization == 'isolated-test',
            'isolated fixture controls required', 'INVALID_INPUT')
    # Reject other material before opening even a factual attachment. The
    # native inspector independently validates profiles, pins and permissions.
    for key in ('factual_profile', 'candidate_profile'):
        profile = controls.get(key)
        require(type(profile) is PrivateResearchProfile and type(profile.material) is str
                and profile.material == 'ORIGINAL_PROJECT_FIXTURE',
                'project fixtures only', 'INVALID_INPUT')
    native = snapshot.load_candidate_snapshot_interpreter_v3(query, review_root=review_root, **controls)
    report = native.assess(req).to_dict()
    inspection = report['inspection']
    require(inspection['status'] == 'UNADMITTED_SOURCE_EVIDENCE' and report['field'] is not None
            and inspection['admission_scope'] == 'isolated-test',
            'unambiguous complete candidate field required', 'UNAVAILABLE_EVIDENCE')
    proof = dict(kind='ORIGINAL_PROJECT_FIXTURE', inspection=inspection,
                 predecessor_report_id=report['report_id'], predecessor_field_id=report['field']['field_id'])
    result = _selection(report['field']['value'], proof, implementation, index, scope,
                        whole=req['mode'] == 'WHOLE_FIELD')
    native._inspector._revalidate(inspection)
    snapshot._current(report['implementation_id'])
    return result
