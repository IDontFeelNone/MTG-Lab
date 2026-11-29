"""Closed pending written costs; the predecessor still owns tap/effect grammar.

These pure helpers have no evidence, semantic, payment or execution authority.
Only the separately verified successor consumer can bind them to source evidence.
"""
from copy import deepcopy
import re

from . import candidate_mana as tap
from . import candidate_abilities as boundaries

POLICY = 'single-written-positive-generic-tap-fixed-mana-v1'
MIN_GENERIC = 1
MAX_GENERIC = 99
MAX_PASSAGE_BYTES = 55
_PREFIX = re.compile(r'\{(?P<digits>[1-9][0-9]?)\}, ')


def _prefix(text, start=0):
    return _PREFIX.match(text, start)


def _header(text, start):
    """A witnessed cost header, not proof of a supported complete effect."""
    prefix = _prefix(text, start)
    return boundaries._tap_header(text, prefix.end() if prefix else start)


def _end(text, start):
    """Bounded predecessor prefix match; caller must establish passage end."""
    prefix = _prefix(text, start)
    match = tap._PATTERN.match(text, prefix.end() if prefix else start)
    return match.end() if match else None


def _recognize(text):
    """Full real passage, using its unmodified actual tap/effect suffix."""
    if type(text) is str:
        try: text.encode('utf-8')
        except UnicodeError:
            return dict(status='UNSUPPORTED',diagnostics=['INVALID_UTF8_FIELD'],proposal=None)
    if type(text) is not str or len(text.encode()) > tap.TEXT_BYTES:
        return tap._recognize(text)
    prefix = _prefix(text)
    offset = prefix.end() if prefix else 0
    original = tap._recognize(text[offset:])
    if original['status'] != 'SUPPORTED_COMPLETE':
        # Diagnose the whole original passage, never bless a familiar substring.
        result = original if prefix else tap._recognize(text)
        codes = set(result['diagnostics']) | set(original['diagnostics'])
        cost = text.split(':', 1)[0]
        if '{C}' in cost: codes.add('UNSUPPORTED_EXPLICIT_COLORLESS_COST')
        elif re.search(r'\{[WUBRG]\}', cost): codes.add('UNSUPPORTED_COLORED_COST')
        elif text.startswith('{') and not text.startswith('{T}') and not prefix:
            codes.add('UNSUPPORTED_GENERIC_SPELLING_OR_COST_COMPONENT')
        if 'Add ' in text and re.search(r'Add \{[^WUBRGC}]', text):
            codes.add('UNSUPPORTED_OUTPUT_SYMBOL')
        return dict(result, diagnostics=sorted(codes), proposal=None)
    proposal = deepcopy(original['proposal'])
    relative = deepcopy(proposal['spans'])
    for span in proposal['spans'].values():
        span['start'] += offset
        span['end'] += offset
    spans = proposal['spans']
    spans['tap_component'] = dict(spans['cost'])
    cost_end = offset + 3
    spans['cost'] = tap._span(text, 0, cost_end)
    spans['whole_passage'] = tap._span(text, 0, len(text))
    cost = proposal['written_characteristics']['cost']
    cost['literal'] = text[:cost_end]
    cost['components'] = []
    if prefix:
        digits = prefix['digits']
        spans['generic_token'] = tap._span(text, 0, len(digits)+2)
        spans['generic_digits'] = tap._span(text, *prefix.span('digits'))
        cost['components'].append(dict(kind='GENERIC_MANA_REQUIREMENT', literal='{'+digits+'}',
            quantity=int(digits), token_span_ref='generic_token', digit_span_ref='generic_digits',
            derivation=dict(operation='PARSE_BOUNDED_ASCII_DECIMAL', span_refs=['generic_digits'],
                minimum=MIN_GENERIC, maximum=MAX_GENERIC), review_status='requires_review'))
    cost['components'].append(dict(kind='TAP_SYMBOL', literal='{T}', written_tap_requirement=True,
        span_ref='tap_component', review_status='requires_review'))
    cost['component_order'] = list(range(len(cost['components'])))
    cost['interpretation_policy'] = POLICY
    cost['actual_payable_cost'] = 'UNKNOWN'
    effect = proposal['written_characteristics']['effect']
    effect['written_output_tokens'] = dict(quantity=sum(x['quantity'] for x in effect['symbols']),
        derivation=dict(operation='COUNT_LITERAL_SYMBOL_TOKENS', span_ref='mana'),
        review_status='requires_review')
    proposal['normalization'] = dict(original_text_unchanged=True,
        canonical_spelling=text[:offset]+original['proposal']['normalization']['canonical_spelling'],
        operation='PRESERVE_COST_PREFIX_AND_PREDECESSOR_COLON_SPACING_ONLY')
    proposal['suffix_transformation'] = dict(operation='ACTUAL_SOURCE_SUFFIX_UTF8_REBASE',
        suffix_start=offset, suffix_start_coordinates='PASSAGE_RELATIVE_UTF8',
        predecessor_relative_spans=relative, predecessor_span_coordinates='SUFFIX_RELATIVE_UTF8',
        cost_extension='FULL_ORIGINAL_WRITTEN_COST', policy=POLICY)
    if prefix:
        for trait in proposal['proposed_rules_characteristics'].values():
            trait['derivation']['predecessor_policy'] = tap.POLICY_VERSION
            trait['derivation']['policy'] = POLICY
    return dict(status='SUPPORTED_COMPLETE', diagnostics=[], proposal=proposal,
        written_family='GENERIC_PLUS_TAP' if prefix else 'TAP_ONLY')
