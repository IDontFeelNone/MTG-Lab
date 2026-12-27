"""Translate complete provider-style lines to the observation grammar.

Match costs, events and outcomes independently so a new combination does not
need a new row template. Nothing supplied by the caller is passed through as
an observation. Recognition still checks the combination and the whole card.
"""
import re


_N = r'[1-9][0-9]{0,2}'
_WORDS = dict(a='1', one='1', two='2', three='3', four='4', five='5', six='6')
_COUNT = '(?:' + '|'.join(_WORDS) + '|' + _N + ')'
_SELF = re.compile(r'\b[Tt]his (creature|land|artifact|enchantment|permanent|card)\b')
_TIMING = {
    'this enters': 'this enters',
    'a creature enters': 'a creature enters',
    'another creature enters': 'another creature enters',
    'a creature enters under your control': 'your creature enters',
    'another creature enters under your control': 'another creature you control enters',
    'an artifact enters under your control': 'your artifact enters',
    'a land enters under your control': 'your land enters',
    'a token enters under your control': 'your token enters',
    'this dies': 'this dies',
    'a creature dies': 'a creature dies',
    'a creature you control dies': 'your creature dies',
    'another creature you control dies': 'another creature you control dies',
    'a nontoken creature you control dies': 'your nontoken creature dies',
    'another nontoken creature you control dies': 'another nontoken creature you control dies',
    'a creature token you control dies': 'your creature token dies',
    'a creature an opponent controls dies': 'an opposing creature dies',
    'an artifact you control is put into a graveyard from the battlefield':
        'your artifact goes to graveyard',
    'this becomes tapped': 'this taps',
    'this becomes untapped': 'this untaps',
    'one or more +1/+1 counters are put on this': 'this gets positive counters',
    'you sacrifice a permanent': 'you sacrifice a permanent',
    'a player sacrifices a permanent': 'a player sacrifices a permanent',
    'you sacrifice a creature': 'you sacrifice a creature',
    'you sacrifice an artifact': 'you sacrifice an artifact',
    'you sacrifice a token': 'you sacrifice a token',
    'you sacrifice a Clue': 'you sacrifice a clue',
    'you sacrifice a Food': 'you sacrifice a food',
    'you draw a card': 'you draw',
    'an opponent draws a card': 'an opponent draws',
    'you gain life': 'you gain life',
    'you lose life': 'you lose life',
    'an opponent gains life': 'an opponent gains life',
    'an opponent loses life': 'an opponent loses life',
}
_STATICS = {
    'this enters tapped': 'enters tapped',
    'creatures you control have haste': 'your creatures have haste',
    'if you would gain life, you gain twice that much life instead': 'double your life gain',
    'if you would gain life, you gain that much life plus 1 instead': 'one extra life per gain',
    'if you would create one or more tokens, create twice that many instead': 'double your tokens',
    'if one or more +1/+1 counters would be put on a permanent you control, '
    'twice that many are put on it instead': 'double your positive counters',
    'if one or more +1/+1 counters would be put on a creature you control, '
    'that many plus one are put on it instead': 'one extra positive counter on your creatures',
}
_SACRIFICES = {
    'this': 'self', 'another creature': 'another creature', 'a creature': 'creature',
    'a permanent': 'permanent', 'a token': 'token', 'an artifact': 'artifact',
    'a land': 'land', 'a Clue': 'clue', 'a Food': 'food', 'a Treasure': 'treasure',
}
_MANA = r'(?:\{[WUBRGC]\}){1,6}'
_CHOICES = re.compile(rf'{_MANA}(?: or {_MANA}|(?:, {_MANA}){{1,4}}, or {_MANA})?')
_COUNTS = {
    'creature you control': 'creatures',
    'artifact you control': 'artifacts',
    'Swamp you control': 'swamps',
    'Elf on the battlefield': 'elves',
}
_PRICE = re.compile(r'(?:\{(?:[1-9][0-9]{0,2}|[WUBRGC]|[WUBRG2]/[WUBRG])\}){1,32}')
_OBJECT = r'(?:creature|artifact|land|permanent)'


def _cost(atom):
    if atom in ('{T}', '{Q}'):
        return 'tap' if atom == '{T}' else 'untap'
    if _PRICE.fullmatch(atom):
        return 'pay ' + atom[1:-1].replace('}{', ' ')
    if hit := re.fullmatch(rf'[Pp]ay ({_N}) life', atom):
        return f'pay {hit[1]} life'
    if hit := re.fullmatch(r'[Ss]acrifice (.+)', atom):
        if label := _SACRIFICES.get(hit[1]):
            return 'sacrifice ' + label
    return None


def _mana(output):
    if output == 'one mana of any color':
        return 'produce 1 of any color'
    if output == "one mana of any color in your commander's color identity":
        return 'produce 1 of palette'
    if hit := re.fullmatch(r'\{([WUBRGC])\} for each (.+)', output):
        if amount := _COUNTS.get(hit[2]):
            return f'produce {amount} of {hit[1]}'
    if _CHOICES.fullmatch(output):
        choices = re.split(r', or | or |, ', output)
        symbols = [choice[1::3] for choice in choices]
        # All options produce a single homogeneous lot of the same size.
        if len(set(map(len, symbols))) == 1 and all(len(set(lot)) == 1 for lot in symbols):
            return f'produce {len(symbols[0])} of ' + '/'.join(lot[0] for lot in symbols)
    return None


def _quantity(word, plural):
    n = _WORDS.get(word, word)
    return n if bool(plural) == (n != '1') else None


def _effect(text):
    if hit := re.fullmatch(rf'add (.+?)(?:\. You lose ({_N}) life)?', text):
        if output := _mana(hit[1]):
            return output + (f' and lose {hit[2]} life' if hit[2] else '')
    if text == 'draw that many cards':
        return 'draw that many'
    if hit := re.fullmatch(rf'(?:you lose ({_N}) life, then )?draw ({_COUNT}) card(s?)', text):
        if n := _quantity(hit[2], hit[3]):
            return (f'lose {hit[1]} life then ' if hit[1] else '') + f'draw {n}'
    if hit := re.fullmatch(rf'(scry|mill|each opponent mills) ({_N})', text):
        return f"{hit[1].removeprefix('each ')} {hit[2]}"
    if hit := re.fullmatch(rf'(you gain|you lose|each opponent loses) ({_N}|that much) life', text):
        return f"{hit[1].split(' ', 1)[1]} {hit[2]} life"
    if text == "you gain life equal to the sacrificed creature's toughness":
        return 'gain sacrificed toughness life'
    if hit := re.fullmatch(rf'(each opponent|target opponent|target player) loses ({_N}) life '
                           rf'and you gain \2 life', text):
        return f"drain {hit[2]} from {hit[1].removeprefix('each ')}"
    if hit := re.fullmatch(rf'(?:this deals|deal) ({_N}) damage to '
                           r'(any target|target (?:player|opponent|creature)|another target creature)', text):
        target = {'any target': 'any', 'another target creature': 'other creature'}.get(
            hit[2], hit[2].removeprefix('target '))
        return f'deal {hit[1]} to target {target}'
    if hit := re.fullmatch(rf'create ({_COUNT}) (tapped )?(Treasure|Clue|Food|1/1 creature) token(s?)', text):
        if n := _quantity(hit[1], hit[4]):
            kind = hit[3].removeprefix('1/1 ').lower()
            return f'create {n} {kind}' + (' tapped' if hit[2] else '')
    if hit := re.fullmatch(rf'put ({_COUNT}) \+1/\+1 counter(s?) on '
                           r'(this|target (?:creature|artifact|permanent))', text):
        if n := _quantity(hit[1], hit[2]):
            return f"put {n} positive counters on " + ('self' if hit[3] == 'this' else hit[3])
    if text == 'untap all creatures you control':
        return 'untap your creatures'
    if text in ('tap this', 'untap this'):
        return text.removesuffix('this') + 'self'
    if hit := re.fullmatch(rf'(destroy|tap|untap) (target {_OBJECT}|another target creature)', text):
        target = 'target other creature' if hit[2] == 'another target creature' else hit[2]
        return f'{hit[1]} {target}'
    if hit := re.fullmatch(r"exile (target creature|another target creature), then return it "
                           r"to the battlefield( tapped)? under its owner's control", text):
        target = 'other creature' if hit[1] == 'another target creature' else 'creature'
        return f"blink target {target}{hit[2] or ''}"
    if hit := re.fullmatch(r"return target (creature|artifact|land|permanent) to its owner's hand", text):
        return f'bounce target {hit[1]}'
    if hit := re.fullmatch(r'return target (artifact|creature) card from your graveyard to your hand', text):
        return f'regrow target {hit[1]}'
    if hit := re.fullmatch(r'return (this|target creature card) from your graveyard '
                           r'to the battlefield( tapped)?', text):
        target = 'self' if hit[1] == 'this' else 'target creature'
        return f"return {target} from your graveyard{hit[2] or ''}"
    return None


def _compact(line):
    """An alternate, lowercase authoring syntax with explicit targets."""
    when, sep, outcome = line.partition(': ')
    if not sep or not line.islower():
        return None
    if when.startswith('sacrifice '):
        item = when.removeprefix('sacrifice ')
        label = _SACRIFICES.get(item, item)
        if label not in _SACRIFICES.values():
            return None
        context = 'sacrifice ' + label
    elif when.startswith('when ') and when[5:] in _TIMING:
        context = 'when ' + _TIMING[when[5:]]
    elif when in ('tap', 'untap'):
        context = when
    else:
        return None
    if hit := re.fullmatch(rf'deal ({_N}) to (any target|target (?:any|opponent|player|creature))', outcome):
        target = 'target any' if hit[2] == 'any target' else hit[2]
        effect = f'deal {hit[1]} to {target}'
    elif hit := re.fullmatch(rf'draw ({_N})', outcome):
        effect = f'draw {hit[1]}'
    else:
        effect = _effect(outcome)
    return f'{context}: {effect}' if effect else None


def statement(line, types):
    """A newline is an ability boundary. Never strip unknown suffixes."""
    if len(line) > 256 or not line.isascii():
        return None
    if line in ('Persist', 'Undying'):
        return 'when this dies: ' + line.lower()
    if not line.endswith('.'):
        return _compact(line)
    for ref in _SELF.finditer(line):
        if ref[1] == 'card':
            if not line[ref.end():].startswith(' from your graveyard '):
                return None
        elif ref[1] != 'permanent' and ref[1] not in types:
            return None
    body = _SELF.sub('this', line[:-1])
    body = body[:1].lower() + body[1:]
    if body in _STATICS:
        return _STATICS[body]
    if hit := re.fullmatch(r'when(?:ever)? ([^,]+), (.+)', body):
        event = hit[1].replace(' enters the battlefield', ' enters')
        context = _TIMING.get(event)
        effect = _effect(hit[2])
        if context and effect:
            return f'when {context}: {effect}'
    elif body.count(': ') == 1:
        price, result = body.split(': ')
        costs = [_cost(atom) for atom in price.split(', ')]
        effect = _effect(result[:1].lower() + result[1:])
        if all(costs) and effect:
            return ', '.join(costs) + ': ' + effect
    return None
