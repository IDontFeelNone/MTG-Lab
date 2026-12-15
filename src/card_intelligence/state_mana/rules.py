"""Scope the arithmetic separately from retained conditional timing evidence."""
from pathlib import Path
import re

from card_rules_pilot.contract import PilotError
from card_intelligence import rules_reasoning as timing


_REVIEW = Path(__file__).resolve().parents[3] / 'reference-reviews'

# Gaps are relative to this consumer's admitted evidence. None is a citation
# to an unreviewed source, or an assertion that a rule does not exist.
_PREMISES = {
    'objects': 'The supplied population describes a hypothetical selection domain.',
    'id': 'Distinct supplied identities distinguish objects in this state only.',
    'zone': 'A supplied zone is a label at evaluation time.',
    'controller': 'Control is declared independently of ownership.',
    'owner': 'Ownership is declared independently of control.',
    'types': 'Type membership uses the supplied characteristics.',
    'subtypes': 'Subtype membership uses the supplied characteristics.',
    'colors': 'Object colors come from declarations independent of symbols and output.',
    'color_identity': 'Color identity is an independent declaration.',
    'mana_value': 'Mana value is an independent declaration.',
    'tapped': 'The supplied tap state does not determine tap eligibility.',
    'quantity': 'Arithmetic describes gross potential output under the supplied definition.',
    'color': 'Output kinds use the hypothetical vocabulary.',
    'choice': 'Alternatives and selections are hypothetical.',
    'activation_cost': 'Proposed costs are separate from output and remain unpaid.',
    'symbols': 'Occurrences in the supplied mana cost contribute by the specified counting policy.',
}

_GAPS = {
    'objects': 'Object identity and qualifying population under applicable game rules.',
    'id': 'Continuity of an object across changes to actual game state.',
    'zone': 'Actual zone membership and applicable zone restrictions.',
    'controller': 'Determination and changes of control.',
    'owner': 'Determination of ownership.',
    'types': 'Effective types and type-changing effects.',
    'subtypes': 'Effective subtypes and subtype-changing effects.',
    'colors': 'Object color determination and applicable changes.',
    'color_identity': 'Applicable color identity determination.',
    'mana_value': 'Mana value determination and exceptions.',
    'tapped': 'Effective status and tap restrictions.',
    'quantity': 'Legally applicable quantities, restrictions and replacement effects.',
    'color': 'General color definitions and legal mana output kinds.',
    'choice': 'Applicable choice procedure, timing, chooser and legal alternatives.',
    'activation_cost': 'Activation procedure, tap eligibility, payable cost and payment feasibility.',
    'symbols': 'Applicable mana-cost characteristics and ordinary symbol-counting rules.',
    'devotion': 'Devotion definition, eligible objects and symbol contributions.',
}


def dependencies(*, review_root, features, definition_id, premises=None):
    """Describe only features derived by the enclosing mechanical consumer.

    The optional timing question uses independent declarations. Neither a
    calculated zero nor a positive total supplies any native input fact.
    """
    if Path(review_root).absolute() != _REVIEW:
        raise PilotError('installed rules metadata required')
    if type(definition_id) is not str or not re.fullmatch(r'sha256:[0-9a-f]{64}', definition_id):
        raise PilotError('exact mechanical definition identity required')
    if (type(features) not in (frozenset, set) or not features
            or len(features) > len(_PREMISES) or not features <= _PREMISES.keys()):
        raise PilotError('unsupported mechanical dependency')
    if premises is not None and (type(premises) is not dict or set(premises) != {'characteristics', 'state'}):
        raise PilotError('only independent timing declarations may be supplied')

    # Re-admit the original six packages using the owning 24-unit reader.
    # Only the timing reasoner's seven selected units can inform its answer.
    reasoner = timing.load_rules_reasoner(review_root=_REVIEW, expected_context_id=timing.CONTEXT_ID)
    conditional = None
    if premises is not None:
        conditional = reasoner.assess(dict(
            schema_version=timing.INPUT_VERSION, question=timing.QUESTION,
            scenario_id=definition_id, evidence_context_id=timing.CONTEXT_ID,
            characteristics=premises['characteristics'], state=premises['state'],
        )).to_dict()
    gaps = set(features)
    if 'symbols' in features:
        gaps.add('devotion')
    return dict(
        context_id=timing.CONTEXT_ID, features=sorted(features),
        assumptions={key: _PREMISES[key] for key in sorted(features)},
        missing_evidence={key: _GAPS[key] for key in sorted(gaps)},
        conditional=conditional,
        authority=dict(
            timing_scope='INDEPENDENT_DECLARATIONS_ONLY',
            arithmetic='HYPOTHETICAL', devotion='NOT_ESTABLISHED',
            legal_choice='NOT_ESTABLISHED', legal_activation='NOT_ESTABLISHED',
            actual_output='UNKNOWN', payment_feasibility='UNKNOWN',
            execution_authority='BLOCKED', semantic_acceptance=False,
            canonical_admission=False, new_rules_admitted=False,
        ),
    )
