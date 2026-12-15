"""Retained timing evidence and the separate limits of hypothetical qualification."""
from pathlib import Path

from card_rules_pilot.contract import PilotError
from ..state_mana import rules as predecessor

_REVIEW = Path(__file__).resolve().parents[3] / 'reference-reviews'

# Each pair states the local assumption and what would be needed to use it
# as an authoritative conclusion. These are gaps in this consumer's evidence.
_FEATURES = {
    'policy': (
        'Each projection uses its own inclusion and contribution policy.',
        'Which occurrences contribute and how overlapping qualifications combine.'),
    'qualification': (
        'Predicates use supplied facts and derived hypothetical quantities.',
        'Effective characteristics, eligible objects and the relevant game state.'),
    'comparison': (
        'Comparisons use the specified operands in the supplied scenario.',
        'Legally applicable operands, thresholds and evaluation point.'),
    'conditional': (
        'Branch selection describes only the stated hypothetical condition.',
        'Applicable conditions, evaluation timing and intervening effects.'),
    'variable': (
        'A variable requires an explicit binding when its value is needed.',
        'How the variable is determined in the relevant context.'),
    'mixed': (
        'Concurrent components describe gross potential output.',
        'Actual production events, restrictions and replacement effects.'),
    'independent_choices': (
        'Different choice identifiers permit separate hypothetical selections.',
        'Whether choices are independent and who may make each choice when.'),
}

_FAMILIES = {
    'colored': ('Declared color component.', 'Ordinary colored symbol interpretation.'),
    'generic': ('One occurrence with a numeric component.', 'Applicable generic requirement.'),
    'colorless': ('Explicit colorless component.', 'Specific colorless requirement.'),
    'hybrid': ('One occurrence with two colors.', 'Hybrid qualifications and alternatives.'),
    'numeric_hybrid': ('One occurrence with numeric and colored components.',
                       'Numeric hybrid contributions and alternatives.'),
    'phyrexian': ('Color and a distinct life alternative.',
                  'Phyrexian contributions and life-payment conditions.'),
    'hybrid_phyrexian': ('One occurrence with two colors and a life alternative.',
                         'Hybrid Phyrexian contributions and payment conditions.'),
    'variable': ('A named variable can be projected separately from its occurrence.',
                 'Variable symbol interpretation in the applicable zone and context.'),
    'snow': ('A special qualification distinct from color.',
             'Snow requirement and qualifying resource provenance.'),
    'unsupported': ('No contribution semantics supplied.',
                    'A supported symbol definition and applicable contribution rules.'),
}


def dependencies(*, definition_id, features, families, premises=None):
    """Describe the definition and inventory without turning them into timing facts.

    Features may include inactive branches. Inventory families can belong to
    excluded objects. Neither list determines which gaps block a calculation.
    """
    for values, limit in ((features, 16 + len(_FEATURES)), (families, len(_FAMILIES))):
        if (type(values) not in (set, frozenset) or len(values) > limit
                or any(type(k) is not str or len(k) > 32 for k in values)):
            raise PilotError('bounded dependency vocabulary required')
    if not families <= _FAMILIES.keys():
        raise PilotError('unrecognized symbol family dependency')

    base = features - _FEATURES.keys()
    if 'policy' in features:
        base.add('symbols')
    if 'independent_choices' in features:
        base.add('choice')
    report = predecessor.dependencies(review_root=_REVIEW, features=base,
                                      definition_id=definition_id, premises=premises)
    report['features'] = sorted(base | features)
    for key in sorted(features & _FEATURES.keys()):
        assumption, gap = _FEATURES[key]
        report['assumptions'][key] = assumption
        report['missing_evidence'][key] = gap
    report['symbol_families'] = {
        key: dict(assumption=_FAMILIES[key][0], missing_evidence=_FAMILIES[key][1],
                  status='MISSING_SYMBOL_DEFINITION' if key == 'unsupported' else 'HYPOTHETICAL')
        for key in sorted(families)
    }
    report['authority'].update(qualified_contributions='HYPOTHETICAL',
                               effective_characteristics='NOT_ESTABLISHED',
                               payment_performed=False, choices_performed=False)
    return report
