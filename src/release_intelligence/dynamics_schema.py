"""Closed extensions to the analytical descriptor vocabulary."""
from card_intelligence.state_mana import model as m
from research_knowledge import state

EXTRA_STATIC = ('enter_tapped', 'double_life', 'extra_life', 'double_counters', 'extra_counter')
STATIC = state.STATIC + EXTRA_STATIC
OP = state.OP + ('food', 'clue', 'destroy', 'bounce', 'regrow', 'untap_all', 'mill')
LIFE = ('gain', 'loss', 'opponent_gain', 'opponent_loss')
ON = state.ON + LIFE + (
    'draw', 'opponent_draw', 'any_sacrifice', 'creature_sacrifice', 'artifact_sacrifice',
    'token_sacrifice', 'food_sacrifice', 'clue_sacrifice', 'opponent_death', 'own_token_death', 'artifact_death',
    'land_enter', 'artifact_enter', 'token_enter', 'untap', 'counter')
SACRIFICES = ('food', 'clue', 'treasure', 'land', 'permanent')
TOKENS = {
    **state.TOKENS,
    '#food': dict(types=['artifact', 'food'], abilities=[
        dict(op='gain', amount=3, cost=['2'], tap=True, sacrifice='self')]),
    '#clue': dict(types=['artifact', 'clue'], abilities=[
        dict(op='draw', cost=['2'], sacrifice='self')]),
}


def token_name(ability):
    op = ability['op']
    if op == 'token':
        return ability.get('token_card', '#creature')
    if op in ('treasure', 'clue', 'food'):
        return '#' + op
    return None


def _uses(uses):
    state.unique(uses, (*OP, 'spend'))
    state.valid(len(uses) <= 10)
    return [x for x in uses if x in state.OP or x == 'spend']


def _shape(a):
    """Validate extensions first, then delegate common syntax to the native checker.

    The temporary shape is used for structural checks only. Costs and effects
    at runtime always read the original descriptor.
    """
    state.valid(type(a) is dict and a.get('op') in OP + STATIC)
    op = a['op']
    if op in EXTRA_STATIC:
        m.fields(a, ('op',))
        return dict(op='haste')
    shape = a.copy()
    if 'on' in a:
        state.valid(a['on'] in ON)
        if a['on'] not in state.ON:
            shape['on'] = 'tap'
    if a.get('amount') == 'event':
        state.valid(a.get('on') in LIFE)
        shape['amount'] = 1
    if a.get('sacrifice') in SACRIFICES:
        state.valid(op != 'mana' and a.get('amount') != 'toughness')
        if op == 'return':
            # This cost consumes another, controlled battlefield object.
            del shape['sacrifice']
        else:
            shape['sacrifice'] = 'self'
    if 'uses' in a:
        shape['uses'] = _uses(a['uses'])
    if op in ('food', 'clue'):
        shape['op'] = 'treasure'
    if op in ('destroy', 'bounce', 'regrow'):
        state.valid('tapped' not in a)
        if op == 'regrow':
            state.valid(a.get('target') in ('creature', 'artifact', 'land', 'permanent'))
        shape['op'] = 'return_target' if op == 'regrow' else 'blink'
    if op == 'untap_all':
        state.valid('target' not in a)
        shape['op'] = 'untap'
    if op == 'mill':
        state.valid(type(shape.pop('self', True)) is bool)
        shape['op'] = 'draw'
    return shape


def check_ability(a):
    state.check_ability(_shape(m.own(a, 8192)))


def catalog(defs):
    state.valid(type(defs) is dict and len(defs) <= 4096)
    for key in TOKENS.keys() & defs.keys():
        state.valid(defs[key] == TOKENS[key])
    return {**defs, **TOKENS}


def _reachable(cards, names):
    """Bound each request by its transitive token closure."""
    shapes = {}
    while names:
        key = names.pop()
        state.valid(type(key) is str and key in cards)
        if key in shapes:
            continue
        state.valid(len(shapes) < 64)
        spec = m.own(cards[key], 8192)
        state.valid(type(spec) is dict and type(spec.get('abilities')) is list)
        shapes[key] = dict(spec, abilities=[_shape(a) for a in spec['abilities']])
        for a in spec['abilities']:
            if 'token_card' in a:
                state.valid(a['op'] == 'token' and type(a['token_card']) is str)
            name = token_name(a)
            if name is not None:
                names.append(name)
    return shapes


def validate(defs):
    """Check an entire authored catalog including every token reference."""
    cards = catalog(defs)
    for name in cards:
        state.valid(type(name) is str and 0 < len(name) <= 128)
        shapes = _reachable(cards, [name])
        state.check_catalog(shapes, list(shapes))


def initial(raw, defs):
    q = m.own(raw)
    state.valid(type(q) is dict and type(q.get('objects')) is list and
                len(q['objects']) <= state.MAX_BOARD and type(q.get('pool', [])) is list)
    for obj in q['objects']:
        state.valid(type(obj) is dict and type(obj.get('card')) is str)
        if obj['card'] in TOKENS:
            state.valid(obj.setdefault('token', True) is True)
    shapes = _reachable(catalog(defs), [o['card'] for o in q['objects']])
    routes = {}
    for lot in q.get('pool', []):
        state.valid(type(lot) is dict and type(lot.get('id')) is str)
        if 'uses' in lot:
            routes[lot['id']] = lot['uses']
            lot['uses'] = _uses(lot['uses'])
    result = state.initial(q, shapes)
    for lot in result['pool']:
        if lot['id'] in routes:
            lot['uses'] = sorted(routes[lot['id']])
    result['milled'] = dict(A=0, B=0)
    return result
