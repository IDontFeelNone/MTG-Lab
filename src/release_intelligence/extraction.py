"""Name-independent extraction from a single eligible, provider-shaped row.

The caller owns provenance, identity, eligibility and sibling agreement. This
module returns only a conditional premise, or a closed diagnostic. No row data
or parsed prefix is returned on failure.
"""
import re

from . import extraction_text, recognition

VERSION = 'provider-premises-1'

# Deliberately closed. Neither a Title Case word nor a familiar suffix proves
# that an unreviewed subtype is safe to project away. Order within each base
# spelling matters, as does the side of the em dash.
_BASES = frozenset((
    'Artifact', 'Creature', 'Land', 'Enchantment', 'Artifact Creature',
    'Artifact Land', 'Artifact Enchantment', 'Enchantment Creature',
    'Enchantment Land', 'Land Creature',
))
_SUPERTYPES = frozenset(('Basic', 'Legendary', 'Ongoing', 'Snow', 'World'))
_TYPES = frozenset(('Artifact', 'Creature', 'Land', 'Enchantment'))
_IMPLICIT = frozenset(('Plains', 'Island', 'Swamp', 'Mountain', 'Forest'))
_PROJECTED = frozenset(('Elf', 'Food', 'Clue', 'Treasure'))
_KEYWORDS = frozenset(('haste', 'persist', 'undying', 'scry', 'mill'))
_SUBTYPES = {
    'Artifact': frozenset('Blood Clue Equipment Food Gold Map Powerstone Treasure'.split()),
    'Land': frozenset("Cave Desert Gate Locus Mine Power-Plant Sphere Tower Town Urza's".split()),
    'Enchantment': frozenset(('Curse', 'Shrine')),
    'Creature': frozenset((
        'Advisor Angel Archer Artificer Assassin Beast Bird Cat Citizen Cleric Construct '
        'Demon Dog Dragon Druid Dwarf Eldrazi Elemental Elf Faerie Fish Giant Goblin Golem '
        'Human Insect Knight Merfolk Monk Myr Phyrexian Pirate Plant Rat Rogue Scout Shaman '
        'Skeleton Sliver Soldier Spirit Squirrel Treefolk Vampire Warrior Wizard Wolf Zombie'
    ).split()),
}


class _Withhold(Exception):
    def __init__(self, reason, status='unsupported'):
        self.reason, self.status = reason, status


def _characteristics(row):
    line = row.get('type_line')
    if type(line) is not str or not 0 < len(line) <= 200:
        raise _Withhold('type-line')
    head, sep, tail = line.partition(' — ')
    base = head.split(' ')
    subs = tail.split(' ') if sep else []
    words = base + subs
    if any(not re.fullmatch(r"[A-Z][a-z]+(?:-[A-Z][a-z]+|'s)?", word) for word in words):
        raise _Withhold('type-spelling')
    if len(set(words)) != len(words):
        raise _Withhold('duplicate-label', 'conflict')
    if (_TYPES | _SUPERTYPES).intersection(subs):
        raise _Withhold('type-placement', 'conflict')
    if _IMPLICIT.intersection(subs):
        raise _Withhold('implicit-land-ability')

    supers = []
    while base and base[0] in _SUPERTYPES:
        supers.append(base.pop(0))
    if ' '.join(base) not in _BASES:
        raise _Withhold('unsupported-base')
    if supers not in ([], ['Snow'], ['Basic'], ['Basic', 'Snow']):
        raise _Withhold('unsupported-supertype')
    if 'Basic' in supers and base != ['Land']:
        raise _Withhold('supertype-parent', 'conflict')
    for subtype in subs:
        parents = {key for key, labels in _SUBTYPES.items() if subtype in labels}
        if not parents:
            raise _Withhold('unsupported-subtype')
        if not parents.intersection(base):
            raise _Withhold('subtype-parent', 'conflict')

    if row.get('defense') is not None or row.get('loyalty') is not None:
        raise _Withhold('unsupported-characteristic')
    tags = [word.lower() for word in base + [s for s in subs if s in _PROJECTED]]
    premise = dict(types=tags)
    toughness, power = row.get('toughness'), row.get('power')
    if 'Creature' in base:
        if type(toughness) is not str or not re.fullmatch('[1-9][0-9]{0,2}', toughness):
            raise _Withhold('unknown-toughness')
        if power is not None and (type(power) is not str or
                                  not re.fullmatch('0|-?[1-9][0-9]{0,2}', power)):
            raise _Withhold('unknown-power')
        premise['toughness'] = int(toughness)
    elif toughness is not None or power is not None:
        raise _Withhold('noncreature-stats', 'conflict')
    return premise


def _corroborate(row, descriptor):
    """Secondary fields can veto a projection. They never add abilities."""
    abilities = descriptor['abilities']
    keywords = {a['op'].capitalize() for a in abilities if a['op'] in _KEYWORDS}
    outputs = {kind for a in abilities if a['op'] == 'mana'
               for kind in ('WUBRG' if a['kinds'] == 'palette' else a['kinds'])}
    for field, expected in (('keywords', keywords), ('produced_mana', outputs)):
        if field not in row:
            continue
        actual = row[field]
        if (type(actual) is not list or len(actual) != len(expected) or
                any(type(s) is not str or len(s) > 16 for s in actual) or set(actual) != expected):
            raise _Withhold('contradictory-' + field.replace('_', '-'), 'conflict')


def extract(row):
    """Normalize complete evidence before asking the downstream recognizer."""
    try:
        if (type(row) is not dict or row.get('object', 'card') != 'card' or
                type(row.get('layout')) is not str):
            raise _Withhold('invalid-row')
        if row['layout'] != 'normal' or 'card_faces' in row:
            raise _Withhold('unsupported-layout')
        premise = _characteristics(row)
        text = row.get('oracle_text')
        if type(text) is not str or not 0 < len(text) <= 2048 or text.count('\n') >= 8:
            raise _Withhold('text-envelope')
        statements = [extraction_text.statement(line, premise['types']) for line in text.split('\n')]
        if not any(statements):
            raise _Withhold('unsupported-text')
        # Report conflicts even alongside unknown material. Empty observations
        # fail the downstream grammar and cannot supply any inferred behavior.
        premise['abilities'] = [s or '' for s in statements]
        result = recognition.recognize(premise)
        if result['status'] == 'conflict':
            raise _Withhold('conflicting-abilities', 'conflict')
        if None in statements:
            raise _Withhold('unsupported-text', result['status'])
        if result['status'] != 'recognized':
            raise _Withhold(result['gaps'][0].split('/')[-1], result['status'])
        _corroborate(row, result['descriptor'])
        return dict(status='recognized', descriptor=result['descriptor'], normalized=premise, reason='ok')
    except _Withhold as exc:
        return dict(status=exc.status, descriptor=None, normalized=None, reason=exc.reason)
