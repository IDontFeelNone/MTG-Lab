"""Private analytical state. Only the caller's declared slice is modeled."""
from card_intelligence.state_mana import model as m
from card_intelligence.procedures import costs

PLAYERS = ('A', 'B')
STATIC = ('haste', 'pump', 'double_tokens')
OP = ('mana', 'tap', 'draw', 'return', 'counter', 'token', 'scry', 'damage',
      'gain', 'untap', 'drain', 'treasure', 'undying', 'persist', 'lose', 'shrink_draw', 'blink', 'return_target')
ON = ('tap', 'death', 'own_death', 'another_death', 'self_death',
      'own_nontoken_death', 'another_nontoken_death', 'sacrifice',
      'enter', 'own_enter', 'another_enter', 'self_enter', 'another_own_enter')
TARGET = ('land', 'creature', 'other_creature', 'opponent', 'permanent', 'artifact', 'player', 'any',
          'creature_or_artifact', 'creature_artifact_land')
COUNT = ('swamps', 'creatures', 'artifacts', 'elves')
TOKENS = {
    '#creature': dict(types=['creature'], toughness=1, abilities=[]),
    '#treasure': dict(types=['artifact', 'treasure'], abilities=[
        dict(op='mana', kinds='WUBRG', tap=True, sacrifice='self')]),
}
MAX_BOARD = 32
MAX_STACK = 16


def num(n, low=0, high=m.MAX_QUANTITY):
    m.require(type(n) is int and low <= n <= high, 'QUANTITY_LIMIT')


def valid(condition):
    m.require(condition, 'INVALID_ANALYTICAL_INPUT')


def unique(items, domain):
    valid(type(items) is list and all(type(x) is str and x in domain for x in items))
    valid(len(set(items)) == len(items))


def prices(ability):
    tokens = ability.get('cost', [])
    valid(type(tokens) is list and all(type(x) is str for x in tokens))
    return costs.options(['{' + token + '}' for token in tokens], {}, {}, {'value': 0})


def check_uses(uses):
    unique(uses, (*OP, 'spend'))
    valid(len(uses) <= 10)


def check_ability(a):
    m.fields(a, ('op',), ('kinds', 'amount', 'target', 'cost', 'life', 'loss', 'uses', 'tap',
                          'untap', 'sacrifice', 'tapped', 'on', 'token_card', 'self'))
    op = a['op']
    valid(op in OP + STATIC)
    if op in STATIC:
        valid(a.keys() <= ({'op', 'amount'} if op == 'pump' else {'op'}))
    if 'self' in a:
        valid(op == 'lose' and type(a['self']) is bool)
    if 'on' in a:
        valid(a['on'] in ON and op not in ('return', 'mana', 'shrink_draw'))
        valid(not (a.keys() & {'cost', 'life', 'tap', 'untap', 'sacrifice'}))
    if op in ('undying', 'persist'):
        valid(a.get('on') == 'self_death')
    if 'kinds' in a or 'uses' in a:
        valid(op == 'mana')
    if op == 'mana':
        kinds = a.get('kinds')
        valid(type(kinds) is str and len(kinds) > 0)
        if kinds != 'palette':
            unique(list(kinds), m.KINDS)
        check_uses(a.get('uses', []))
    if 'target' in a:
        valid(a['target'] in TARGET and op in ('tap', 'damage', 'counter', 'untap', 'drain', 'blink', 'return_target'))
        if op == 'drain':
            valid(a['target'] in ('player', 'opponent'))
        elif op == 'damage':
            valid(a['target'] in ('player', 'opponent', 'creature', 'any', 'other_creature'))
        else:
            valid(a['target'] not in ('player', 'opponent', 'any'))
    if op in ('damage', 'blink', 'return_target'):
        valid('target' in a)
    for field in ('tap', 'untap', 'tapped'):
        valid(type(a.get(field, False)) is bool)
    if 'tapped' in a:
        valid(op in ('return', 'token', 'treasure', 'blink', 'return_target'))
    valid(not (a.get('tap') and a.get('untap')))
    if 'sacrifice' in a:
        valid(a['sacrifice'] in ('creature', 'another', 'artifact', 'token', 'self'))
    if 'token_card' in a:
        valid(op == 'token' and type(a['token_card']) is str)
    if op == 'return':
        valid(not a.keys() & {'tap', 'untap', 'sacrifice'})
    for key in ('life', 'loss'):
        if key in a:
            num(a[key], 1)
    if op == 'gain' and a.get('amount') == 'toughness':
        valid(a.get('sacrifice') in ('creature', 'another'))
    elif 'amount' in a and not (op == 'mana' and a['amount'] in COUNT):
        valid(op not in ('tap', 'untap', 'persist', 'undying', 'return', 'shrink_draw', 'blink', 'return_target'))
        num(a['amount'], 1)
    prices(a)


def definition(cards, name):
    if name in TOKENS:
        return TOKENS[name]
    valid(name in cards)
    return cards[name]


def card(cards, obj):
    return definition(cards, obj['card'])


def battlefield(state):
    return [o for o in state['objects'] if o['zone'] == 'battlefield']


def get(state, key):
    return next(o for o in state['objects'] if o['id'] == key)


def static_bonus(state, cards, subject, op):
    return sum(a.get('amount', 1) for obj in battlefield(state)
               if obj['controller'] == subject['controller']
               and (op != 'pump' or subject['id'] != obj['id'])
               for a in card(cards, obj)['abilities'] if a['op'] == op)


def toughness(state, cards, obj):
    spec = card(cards, obj)
    if 'creature' not in spec['types']:
        return None
    if 'toughness' in spec:
        return spec['toughness'] + obj['counters'] + static_bonus(state, cards, obj, 'pump')
    # No assertion of lethality for an absent base characteristic.
    return None


def lethal(state, cards, obj):
    if 'creature' not in card(cards, obj)['types']:
        return False
    total = toughness(state, cards, obj)
    if total is None:
        return None if obj['damage'] or obj['counters'] < 0 else False
    return total <= 0 or total <= obj['damage']


def check_pool(pool):
    m.require(len(pool) <= 40, 'LOT_LIMIT')
    for player in PLAYERS:
        for kind in m.KINDS:
            num(sum(x['amount'] for x in pool if x['kind'] == kind and x['player'] == player))


def check_catalog(cards, names):
    seen = set()
    while names:
        name = names.pop()
        if name in seen:
            continue
        seen.add(name)
        valid(len(seen) <= 64)
        spec = m.own(definition(cards, name), 8192)
        m.fields(spec, ('types', 'abilities'), ('toughness', 'haste'))
        types = spec.get('types')
        valid(type(types) is list and 1 <= len(types) <= 16)
        for atom in types:
            m.check_value('types', atom)
        valid(len(types) == len(set(types)))
        valid(type(spec.get('haste', False)) is bool)
        if 'toughness' in spec:
            num(spec['toughness'], 1)
        abilities = spec.get('abilities')
        valid(type(abilities) is list and len(abilities) <= 8)
        for ability in abilities:
            check_ability(ability)
            if 'token_card' in ability:
                names.append(ability['token_card'])


def initial(request, cards):
    """Author-declared settled position. Never deserialize an intermediate state."""
    s = m.own(request)
    m.fields(s, ('objects',), ('priority', 'active', 'pool', 'life', 'library',
                               'palette', 'sink', 'expire'))
    valid(type(cards) is dict)
    valid(s.setdefault('priority', 'A') in (*PLAYERS, None))
    valid(s.setdefault('active', 'A') in PLAYERS)
    valid(type(s.setdefault('expire', False)) is bool)
    num(s.setdefault('sink', 0), 0, 99)
    for key, default in [('life', 20), ('library', 40), ('palette', None)]:
        values = s.setdefault(key, {})
        valid(type(values) is dict and values.keys() <= set(PLAYERS))
        for player in PLAYERS:
            n = values.setdefault(player, default)
            if key == 'palette':
                if n is not None:
                    unique(n, m.COLORS)
                    n.sort()
            else:
                num(n, int(key == 'life'))
    objects = s['objects']
    valid(type(objects) is list and len(objects) <= MAX_BOARD)
    labels = set()
    for obj in objects:
        m.fields(obj, ('id', 'card'), ('owner', 'controller', 'zone', 'token', 'counters',
                                      'tapped', 'ready', 'damage', 'eligible', 'enabled'))
        m.check_value('id', obj['id'])
        valid(obj['id'] not in labels | set(PLAYERS))
        labels.add(obj['id'])
        valid(type(obj['card']) is str and len(obj['card']) <= 128)
        valid(obj.setdefault('controller', 'A') in PLAYERS)
        valid(obj.setdefault('owner', obj['controller']) in PLAYERS)
        valid(obj.setdefault('zone', 'battlefield') in ('battlefield', 'graveyard'))
        valid(type(obj.setdefault('token', obj['card'] in TOKENS)) is bool)
        valid(obj['token'] or obj['card'] not in TOKENS)
        num(obj.setdefault('counters', 0), -m.MAX_QUANTITY)
        num(obj.setdefault('damage', 0))
        for key in ('tapped', 'ready', 'eligible', 'enabled'):
            value = obj.setdefault(key, key != 'tapped')
            valid(value is None or type(value) is bool)
        if obj['zone'] == 'graveyard':
            valid(not (obj['token'] or obj['damage'] or obj['counters']) and obj['tapped'] is False)
            valid(obj['owner'] == obj['controller'])
        obj['generation'] = 0
    check_catalog(cards, [o['card'] for o in objects])
    for obj in battlefield(s):
        valid(lethal(s, cards, obj) is False)
    objects.sort(key=lambda o: o['id'])
    pool = s.setdefault('pool', [])
    valid(type(pool) is list and len(pool) <= 24)
    for lot in pool:
        m.fields(lot, ('id', 'kind', 'amount'), ('player', 'uses'))
        m.check_value('id', lot['id'])
        valid(lot['id'] not in labels)
        labels.add(lot['id'])
        valid(lot.setdefault('player', 'A') in PLAYERS)
        valid(lot['kind'] in m.KINDS)
        num(lot['amount'], 1)
        check_uses(lot.setdefault('uses', []))
        lot['uses'].sort()
    check_pool(pool)
    pool.sort(key=lambda x: x['id'])
    s.update(passes=0, stack=[], serial=0, terminal=None, drawn=dict(A=0, B=0),
             scry=dict(A=0, B=0))
    return s
