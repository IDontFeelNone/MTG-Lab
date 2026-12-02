"""Closed pending written families. Pure recognition never establishes authority.

Fixed output belongs to the unchanged predecessor. Choice output is an explicit
interpretation-policy proposal, not newly verified color rules or an executable
instruction. The consumer alone verifies source evidence and assembles subjects.
"""
from . import candidate_mana as tap
from . import candidate_mana_costs as costs
from card_rules_pilot import mana_scenario_policy as vocabulary
from .candidate_evidence_v2 import require

VERSION = 'closed-written-mana-families-v1'
POLICY = 'single-written-one-mana-any-color-v1'
FIXED = 'fixed-symbol-output-v1'
CHOICE = 'singular-unrestricted-color-choice-v1'
FAMILIES = (FIXED, CHOICE)
INSTRUCTION = 'Add one mana of any color.'
MAX_CHOICE_BYTES = 52
MAX_PASSAGE_BYTES = 55
COLORS = tuple(vocabulary.COLORS)


def witness_header(text, start):
    return costs._header(text, start)


def _choice_end(text, start):
    effect_start = witness_header(text, start)
    if effect_start is not None and text.startswith(INSTRUCTION, effect_start):
        return effect_start + len(INSTRUCTION)
    return None


def _unique(matches):
    require(len(matches) <= 1, 'ambiguous closed family recognition', 'AMBIGUOUS_FAMILY')
    return matches[0] if matches else None


def passage_end(text, start):
    """Bounded prefix recognition; callers must independently prove its boundary."""
    ends = [(FIXED, costs._end(text, start)), (CHOICE, _choice_end(text, start))]
    match = _unique([(family, end) for family, end in ends if end is not None])
    return match[1] if match else None


def _choice_proposal(text):
    prefix = costs._prefix(text)
    tap_start = prefix.end() if prefix else 0
    cost_end = tap_start + 3
    effect_start = witness_header(text, 0)
    spans = dict(cost=tap._span(text, 0, cost_end),
        tap_component=tap._span(text, tap_start, cost_end),
        effect=tap._span(text, effect_start, len(text)-1),
        instruction=tap._span(text, effect_start, len(text)),
        output_quantity=tap._span(text, effect_start+4, effect_start+7),
        color_choice=tap._span(text, effect_start+INSTRUCTION.index('any color'), len(text)-1),
        whole_passage=tap._span(text, 0, len(text)))
    components = []
    if prefix:
        digits = prefix['digits']
        spans['generic_token'] = tap._span(text, 0, len(digits)+2)
        spans['generic_digits'] = tap._span(text, *prefix.span('digits'))
        components.append(dict(kind='GENERIC_MANA_REQUIREMENT', literal='{'+digits+'}',
            quantity=int(digits), token_span_ref='generic_token', digit_span_ref='generic_digits',
            derivation=dict(operation='PARSE_BOUNDED_ASCII_DECIMAL', span_refs=['generic_digits'],
                minimum=costs.MIN_GENERIC, maximum=costs.MAX_GENERIC), review_status='requires_review'))
    components.append(dict(kind='TAP_SYMBOL', literal='{T}', written_tap_requirement=True,
        span_ref='tap_component', review_status='requires_review'))
    cost = dict(literal=text[:cost_end], tap_symbol=True, span_ref='cost', components=components,
        component_order=list(range(len(components))), interpretation_policy=POLICY,
        actual_payable_cost='UNKNOWN')
    effect = dict(literal=text[effect_start:-1], instruction_literal=INSTRUCTION,
        proposed_kind='mana_color_choice', span_ref='effect', instruction_span_ref='instruction',
        written_output_quantity=dict(quantity=1, literal='one', span_ref='output_quantity',
            derivation=dict(operation='INTERPRET_LITERAL_ONE', policy=POLICY, span_refs=['output_quantity']),
            review_status='requires_review'),
        written_alternatives=list(COLORS), alternative_count=len(COLORS),
        alternative_count_derivation=dict(operation='COUNT_PENDING_ALTERNATIVES',
            input_ref='written_alternatives', policy=POLICY, span_refs=['color_choice']),
        alternatives_derivation=dict(operation='PENDING_POLICY_EXPANSION_OF_ANY_COLOR', policy=POLICY,
            vocabulary_policy_id=vocabulary.POLICY_ID, span_refs=['color_choice'],
            newly_verified_rules_coverage=False, semantic_acceptance=False),
        choice=dict(selections=1, output_units=1, shared_color_vs_independent_units='INAPPLICABLE_SINGLE_UNIT',
            derivation=dict(operation='SINGULAR_WRITTEN_CHOICE', policy=POLICY,
                span_refs=['output_quantity','color_choice'])),
        actual_selected_color='UNKNOWN', effective_game_state_alternatives='UNKNOWN',
        actual_mana_output='UNKNOWN', review_status='requires_review')
    traits = dict(ability_kind='ACTIVATED', target_requirement='NONE', potential_mana='YES',
        loyalty_symbol_in_cost='NO', cost_library_movement='NO', effect_library_movement='NO')
    refs = dict(ability_kind=['whole_passage'], target_requirement=['whole_passage'],
        potential_mana=['effect'], loyalty_symbol_in_cost=['cost'], cost_library_movement=['cost'],
        effect_library_movement=['effect'])
    return dict(proposed_kind='proposed_activated_ability',
        review=dict(status='requires_review', human_attestation=None, canonical_admission=False),
        written_characteristics=dict(cost=cost, effect=effect, expressed_conditionality=dict(
            value='NONE_IN_COMPLETE_SUPPORTED_PASSAGE', span_ref='whole_passage')),
        proposed_rules_characteristics={k:dict(value=v, review_status='requires_review',
            derivation=dict(policy=POLICY, span_refs=refs[k])) for k,v in traits.items()},
        spans=spans, normalization=dict(original_text_unchanged=True, operation='NONE'),
        scope='PROPOSED_READING_OF_COMPLETE_WRITTEN_PASSAGE_NOT_ACCEPTED_CARD_SEMANTICS')


def recognize_passage(text):
    """One immutable dispatch set; no family/callback/authority selection input."""
    fixed = costs._recognize(text)
    valid = type(text) is str
    if valid:
        try: valid = len(text.encode()) <= tap.TEXT_BYTES
        except UnicodeError: valid = False
    choice = valid and _choice_end(text, 0) == len(text)
    match = _unique(([FIXED] if fixed['status']=='SUPPORTED_COMPLETE' else []) + ([CHOICE] if choice else []))
    result = dict(fixed)
    if match == CHOICE:
        require(COLORS == ('W','U','B','R','G'), 'incompatible color vocabulary', 'IMPLEMENTATION_MISMATCH')
        result = dict(status='SUPPORTED_COMPLETE', diagnostics=[], proposal=_choice_proposal(text),
            written_family='GENERIC_PLUS_TAP' if costs._prefix(text) else 'TAP_ONLY')
    result.update(contract_version=VERSION, family_id=match,
        policy_id=POLICY if match==CHOICE else costs.POLICY if match==FIXED else None,
        passage_span=tap._span(text,0,len(text)) if valid else None)
    return result
