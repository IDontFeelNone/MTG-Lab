"""Closed recognizer for authored observations, independent of any roster.

A successful parse describes only the supplied slice. All material must be
consumed. One unsupported observation withholds the whole descriptor.
"""
from copy import deepcopy
import re

from card_intelligence.state_mana import model as m
from .dynamics_schema import check_ability, validate

VERSION = 'observation-grammar-1'
_TYPES = frozenset('land artifact creature enchantment'.split())
_LABELS = _TYPES | frozenset('elf swamp mountain plains forest island food treasure clue'.split())
_EVENTS = {
    'this enters': 'self_enter', 'a creature enters': 'enter',
    'another creature enters': 'another_enter', 'your creature enters': 'own_enter',
    'another creature you control enters': 'another_own_enter',
    'this dies': 'self_death', 'a creature dies': 'death',
    'your creature dies': 'own_death', 'another creature you control dies': 'another_death',
    'your nontoken creature dies': 'own_nontoken_death',
    'another nontoken creature you control dies': 'another_nontoken_death',
    'an opposing creature dies': 'opponent_death', 'your creature token dies': 'own_token_death',
    'this taps': 'tap', 'this untaps': 'untap', 'this gets positive counters': 'counter',
    'you sacrifice a permanent': 'sacrifice', 'a player sacrifices a permanent': 'any_sacrifice',
    'you sacrifice an artifact': 'artifact_sacrifice', 'you sacrifice a creature': 'creature_sacrifice',
    'you sacrifice a food': 'food_sacrifice', 'you sacrifice a token': 'token_sacrifice',
    'you sacrifice a clue': 'clue_sacrifice',
    'your artifact enters': 'artifact_enter', 'your artifact goes to graveyard': 'artifact_death',
    'your land enters': 'land_enter', 'your token enters': 'token_enter',
    'you gain life': 'gain', 'you lose life': 'loss',
    'an opponent gains life': 'opponent_gain', 'an opponent loses life': 'opponent_loss',
    'you draw': 'draw', 'an opponent draws': 'opponent_draw',
}
_STATIC = {
    'enters tapped': 'enter_tapped',
    'your creatures have haste': 'haste', 'double your tokens': 'double_tokens',
    'double your life gain': 'double_life', 'double your positive counters': 'double_counters',
    'one extra positive counter on your creatures': 'extra_counter',
    'one extra life per gain': 'extra_life',
}
_TARGETS = {
    'land': 'land', 'creature': 'creature', 'artifact': 'artifact', 'permanent': 'permanent',
    'other creature': 'other_creature', 'player': 'player', 'opponent': 'opponent',
    'any': 'any', 'creature or artifact': 'creature_or_artifact',
    'creature or artifact or land': 'creature_artifact_land',
}
_SACRIFICE = {
    'another creature': 'another', 'creature': 'creature', 'artifact': 'artifact', 'self': 'self',
    'token': 'token', 'land': 'land', 'treasure': 'treasure', 'food': 'food', 'clue': 'clue',
    'permanent': 'permanent',
}
_NUMBER = r'[1-9][0-9]{0,2}'
_SYMBOL = r'(?:[WUBRGC]|[WUBRG]/[WUBRG]|2/[WUBRG])'
_PRICE = rf'(?:{_NUMBER}(?: {_SYMBOL})*|{_SYMBOL}(?: {_SYMBOL})*)'


class _Abstain(Exception):
    def __init__(self, reason, status='unsupported'):
        self.status = status
        self.reason = reason


def _context(text):
    if text.startswith('when '):
        event = _EVENTS.get(text[5:])
        if not event:
            raise _Abstain('unknown-event')
        return dict(on=event)
    parts = {}
    for atom in text.split(', '):
        if atom in ('tap', 'untap'):
            key, value = atom, True
        elif atom.startswith('sacrifice ') and atom[10:] in _SACRIFICE:
            key, value = 'sacrifice', _SACRIFICE[atom[10:]]
        elif match := re.fullmatch(rf'pay ({_NUMBER}) life', atom):
            key, value = 'life', int(match[1])
        elif match := re.fullmatch(rf'pay ({_PRICE})', atom):
            key, value = 'cost', match[1].split()
        else:
            raise _Abstain('unknown-cost-or-timing')
        if key in parts or (key in ('tap', 'untap') and parts.keys() & {'tap', 'untap'}):
            raise _Abstain('conflicting-cost', 'conflict')
        parts[key] = value
    return parts


def _count(op, quantity, **extra):
    n = 'event' if quantity == 'that much' else int(quantity)
    return dict(op=op, **({'amount': n} if n != 1 else {}), **extra)


def _target(label):
    if label not in _TARGETS:
        raise _Abstain('unknown-target')
    return _TARGETS[label]


def _effect(text):
    production = (rf'produce ({_NUMBER}|creatures|artifacts|swamps|elves) of '
                  rf'(any color|palette|[WUBRGC](?:/[WUBRGC]){{0,5}})(?: and lose ({_NUMBER}) life)?')
    if match := re.fullmatch(production, text):
        kinds = {'any color': 'WUBRG', 'palette': 'palette'}.get(match[2], match[2].replace('/', ''))
        if kinds != 'palette' and len(set(kinds)) != len(kinds):
            raise _Abstain('duplicate-choice', 'conflict')
        amount = int(match[1]) if match[1].isdigit() else match[1]
        return dict(op='mana', kinds=kinds, amount=amount, **({'loss': int(match[3])} if match[3] else {}))
    if match := re.fullmatch(rf'lose ({_NUMBER}) life then draw ({_NUMBER})', text):
        return _count('draw', match[2], loss=int(match[1]))
    if text == 'draw that many':
        return dict(op='draw', amount='event')
    if match := re.fullmatch(rf'(draw|scry|mill|opponent mills) ({_NUMBER})', text):
        if match[1] == 'opponent mills':
            return _count('mill', match[2], self=False)
        return _count(match[1], match[2])
    if match := re.fullmatch(rf'(gain|lose|opponent loses) ({_NUMBER}|that much) life', text):
        op = 'gain' if match[1] == 'gain' else 'lose'
        return _count(op, match[2], **({'self': True} if match[1] == 'lose' else {}))
    if text == 'gain sacrificed toughness life':
        return dict(op='gain', amount='toughness')
    if match := re.fullmatch(rf'drain ({_NUMBER}) from (opponent|target opponent|target player)', text):
        target = {} if match[2] == 'opponent' else dict(target=_target(match[2][7:]))
        return _count('drain', match[1], **target)
    if match := re.fullmatch(rf'create ({_NUMBER}) (creature|treasure|food|clue)( tapped)?', text):
        op = 'token' if match[2] == 'creature' else match[2]
        return _count(op, match[1], **({'tapped': True} if match[3] else {}))
    if match := re.fullmatch(rf'deal ({_NUMBER}) to target (.+)', text):
        return _count('damage', match[1], target=_target(match[2]))
    if match := re.fullmatch(rf'put ({_NUMBER}) positive counters on (self|target .+)', text):
        target = {} if match[2] == 'self' else dict(target=_target(match[2][7:]))
        return _count('counter', match[1], **target)
    if text in ('persist', 'undying'):
        return dict(op=text)
    if text == 'untap your creatures':
        return dict(op='untap_all')
    if text in ('untap self', 'tap self'):
        return dict(op=text.split()[0])
    if match := re.fullmatch(r'(tap|untap|destroy|bounce) target (.+)', text):
        return dict(op=match[1], target=_target(match[2]))
    if match := re.fullmatch(r'regrow target (creature|artifact)', text):
        return dict(op='regrow', target=match[1])
    if match := re.fullmatch(r'blink target (.+?)( tapped)?', text):
        return dict(op='blink', target=_target(match[1]), **({'tapped': True} if match[2] else {}))
    if match := re.fullmatch(r'return (self|target creature) from your graveyard( tapped)?', text):
        result = dict(op='return') if match[1] == 'self' else dict(op='return_target', target='creature')
        if match[2]:
            result['tapped'] = True
        return result
    raise _Abstain('unknown-or-qualified-effect')


def _parse(statement, types):
    if statement in _STATIC:
        return dict(op=_STATIC[statement])
    if statement.count(': ') != 1:
        raise _Abstain('unframed-observation')
    timing, effect = statement.split(': ')
    a = {**_context(timing), **_effect(effect)}
    if a.get('on') == 'self_death' and 'creature' not in types:
        raise _Abstain('death-requires-creature', 'conflict')
    if a.get('amount') == 'event' and a.get('on') not in ('gain', 'loss', 'opponent_gain', 'opponent_loss'):
        raise _Abstain('unbound-event-amount', 'conflict')
    if a.get('on') and a['op'] in ('mana', 'return'):
        raise _Abstain('unsupported-trigger-context')
    if a['op'] in ('persist', 'undying') and a.get('on') != 'self_death':
        raise _Abstain('wrong-recursion-event', 'conflict')
    return a


def _shape(row):
    m.fields(row, ('types', 'abilities'), ('name', 'toughness', 'exclusions'))
    types = row['types']
    if type(types) is not list or not types or not all(type(t) is str and t in _LABELS for t in types):
        raise _Abstain('unsupported-types')
    if not _TYPES.intersection(types):
        raise _Abstain('missing-permanent-type')
    if len(set(types)) != len(types):
        raise _Abstain('duplicate-type', 'conflict')
    for parent, subtypes in (
            ('creature', {'elf'}), ('artifact', {'clue', 'food', 'treasure'}),
            ('land', {'swamp', 'mountain', 'plains', 'forest', 'island'})):
        if parent not in types and subtypes.intersection(types):
            raise _Abstain('incompatible-subtype', 'conflict')
    if row.get('toughness') is not None:
        if 'creature' not in types:
            raise _Abstain('noncreature-toughness', 'conflict')
        m.require(type(row['toughness']) is int and 1 <= row['toughness'] <= 999, 'TOUGHNESS')
    if 'name' in row and row['name'] is not None:
        m.require(type(row['name']) is str and len(row['name']) <= 128, 'LABEL')
    exclusions = row.get('exclusions', [])
    m.require(type(exclusions) is list and len(exclusions) <= 12 and all(
        type(tag) is str and re.fullmatch('[a-z][a-z0-9-]{0,63}', tag) for tag in exclusions), 'SCOPE')
    abilities = row['abilities']
    m.require(type(abilities) is list and len(abilities) <= 8 and all(
        type(s) is str and len(s) <= 200 for s in abilities), 'OBSERVATIONS')
    if not abilities:
        raise _Abstain('no-observations')


def _comparison(ability):
    """Choice and price order cannot make duplicate evidence independent."""
    key = ability.copy()
    if 'kinds' in key and key['kinds'] != 'palette':
        key['kinds'] = sorted(key['kinds'])
    if 'cost' in key:
        key['cost'] = sorted(key['cost'])
    return key


def recognize(row):
    """Copy and bound input first. No card lookup, fuzzy match or prefix fallback."""
    result = dict(status='unsupported', descriptor=None, gaps=[], observations=[], exclusions=[])
    try:
        row = m.own(row, limit=8192)
        _shape(row)
    except m.Invalid:
        result['gaps'].append('invalid-row')
        return result
    except _Abstain as exc:
        result.update(status=exc.status, gaps=[exc.reason])
        return result

    result['exclusions'] = row.get('exclusions', [])
    compiled, seen = [], []
    conflict = False
    for index, statement in enumerate(row['abilities']):
        observation = dict(index=index, status='recognized', gap=None, ability=None)
        try:
            ability = _parse(statement, row['types'])
            check_ability(ability)
            key = _comparison(ability)
            if key in seen:
                raise _Abstain('duplicate-ability', 'conflict')
            seen.append(key)
            compiled.append(ability)
            observation['ability'] = deepcopy(ability)
        except _Abstain as exc:
            observation.update(status=exc.status, gap=exc.reason)
            conflict |= exc.status == 'conflict'
        except m.Invalid:
            observation.update(status='unsupported', gap='unsupported-combination')
        if observation['gap']:
            result['gaps'].append(f"{index}/{observation['gap']}")
        result['observations'].append(observation)
    if result['gaps']:
        result['status'] = 'conflict' if conflict else ('partial' if compiled else 'unsupported')
        return result

    descriptor = dict(types=row['types'], abilities=compiled)
    if row.get('toughness') is not None:
        descriptor['toughness'] = row['toughness']
    try:
        validate({'subject': descriptor})
    except m.Invalid:
        result['gaps'].append('invalid-composition')
        return result
    result.update(status='recognized', descriptor=descriptor)
    return result
