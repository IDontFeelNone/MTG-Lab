"""Read-only projection of a caller-selected Fictional Duel procedure.

The native session owns validation. A procedure contains selected hypothetical
facts only. It is neither a session replay nor an instruction to submit actions.
"""
from gameplay_rules.session import GameplaySession

from ..state_mana import model as m

# Pin the reviewed v1 rules, including rule coverage, source and payment policy.
# Matching only a profile label would accept different rules with the same name.
_RULES = 'sha256:21c4d3a5a061882ff7454e34bd2ab1fc1c878a3a3c0db6b10c5bde2e4308e358'
_SYMBOLS = {'blue': 'U', 'red': 'R'}
_SPEEDS = {'instant': 'priority', 'sorcery': 'main'}


def _amounts(amounts):
    m.require(amounts.keys() <= _SYMBOLS.keys(), 'UNSUPPORTED_FICTIONAL_SYMBOL')
    for symbol, value in sorted(amounts.items()):
        m.require(value <= m.MAX_QUANTITY, 'QUANTITY_LIMIT')
        if value:
            yield _SYMBOLS[symbol], value


def _tokens(cost):
    m.require(cost['known'] and cost['kind'] == 'mana' and not cost['unsupported'],
              'UNSUPPORTED_FICTIONAL_COST')
    m.require(cost['generic'] <= 99
              and sum(cost['colored'].values()) + bool(cost['generic']) <= m.MAX_COST,
              'COST_DOMAIN')
    tokens = ['{' + kind + '}' for kind, value in _amounts(cost['colored']) for _ in range(value)]
    if cost['generic']:
        tokens.append('{' + str(cost['generic']) + '}')
    return tokens


def _source(index, obj, definition, ability_id):
    ability = next((a for a in definition['abilities'] if a['ability_id'] == ability_id), None)
    m.require(definition['object_kind'] == 'resource' and ability is not None
              and ability['tap_cost'] and not ability['uses_stack']
              and not _tokens(ability['mana_cost']) and ability['effect']['kind'] == 'add_mana',
              'UNSUPPORTED_FICTIONAL_ACTIVATION')
    outputs = [dict(id='add' + kind, kind=kind, quantity=dict(op='constant', value=value))
               for kind, value in _amounts(ability['effect']['amount'])]
    m.require(outputs, 'EMPTY_FICTIONAL_OUTPUT')
    return dict(id=f'tap{index}', object=obj['id'], timing=None, bindings={}, uses=[],
                definition=dict(version='mechanical-output-v1', choices={}, policies={},
                                cost='{T}', outputs=outputs))


def _yes(condition):
    return 'YES' if condition else 'NO'


def fictional_request(snapshot, semantics, state, *, actor, activations, spell):
    """Project up to six ordered (object_id, ability_id) pairs and one spell ID.

    Supply the three native GameplaySession constructor arguments, including
    the exact current state. Only the specified spell from the actor's hand,
    public resources and the actor's pool are projected. Evaluate the returned
    request separately. No cast, payment, pass or resolution is performed here.
    """
    before = GameplaySession(snapshot, semantics, state).state.to_dict()
    m.require(snapshot.execution_profile == 'fictional-two-player-v1'
              and before['rules_snapshot_id'] == _RULES, 'UNSUPPORTED_FICTIONAL_PROFILE')
    params = snapshot.parameters
    players = {p['player_id']: p for p in before['players']}
    m.check_value('id', actor)
    m.check_value('id', spell)
    m.require(actor in players, 'UNKNOWN_FICTIONAL_PLAYER')
    m.require(type(activations) in (tuple, list) and len(activations) <= 6,
              'FICTIONAL_ACTIVATION_LIMIT')
    m.require(before['status'] == 'in_progress' and not before['unknown_fields']
              and not before['active_effects']
              and all(p['life'] is not None and p['life'] > params['life_loss_threshold']
                      for p in players.values()), 'UNSUPPORTED_FICTIONAL_STATE')
    zones = {z['zone_id']: z for z in before['zones']}
    objects = {o['object_id']: o for o in before['objects']}
    definitions = {d.identity: d.to_dict() for d in semantics}
    # Unselected active objects can also block a native action.
    m.require(any(z['kind'] == 'stack' and z['owner'] is None for z in zones.values())
              and all(o['knowledge'] == 'known' for o in objects.values()
                      if zones[o['zone_id']]['kind'] in ('stack', 'battlefield')),
              'UNSUPPORTED_FICTIONAL_STATE')
    for d in definitions.values():
        m.require(d['semantics_version'] == 'fictional-card-semantics-v1'
                  and d['review_status'] == 'fictional_test_only' and d['completeness'] == 'complete'
                  and not (d['unsupported_text'] or d['restrictions'] or d['required_capabilities'])
                  and all(e['kind'] in ('adjust_life', 'no_op') for e in d['effects'])
                  and all(not a['uses_stack'] and a['effect']['kind'] == 'add_mana'
                          for a in d['abilities']), 'UNSUPPORTED_FICTIONAL_SEMANTICS')

    def selected(identifier, kind):
        native = objects.get(identifier)
        m.require(native is not None and native['knowledge'] == 'known', 'UNKNOWN_FICTIONAL_OBJECT')
        zone = zones[native['zone_id']]
        if kind == 'hand':
            m.require(zone['owner'] == native['owner'] == native['controller'] == actor,
                      'FICTIONAL_HAND_REQUIRED')
        else:
            m.require(zone['visibility'] == 'public', 'PUBLIC_RESOURCE_REQUIRED')
        m.require(zone['kind'] == kind, 'UNSUPPORTED_FICTIONAL_ZONE')
        obj = dict(id=identifier, owner=native['owner'], controller=native['controller'], zone=kind)
        if native['tapped'] is not None:
            obj['tapped'] = native['tapped']
        return obj, definitions[native['semantics_id']]

    card, definition = selected(spell, 'hand')
    m.require(definition['object_kind'] == 'spell' and definition['timing'] in _SPEEDS,
              'UNSUPPORTED_FICTIONAL_SPELL')
    card['mana_cost'] = _tokens(definition['mana_cost'])
    proposal = dict(id='cast', kind='cast', object=spell, speed=_SPEEDS[definition['timing']])
    projected = dict(objects=[card])
    sources = []
    for index, pair in enumerate(activations):
        m.require(type(pair) in (list, tuple) and len(pair) == 2, 'INVALID_FICTIONAL_SELECTION')
        identifier, ability = pair
        m.check_value('id', identifier)
        m.check_value('id', ability)
        obj, definition = selected(identifier, 'battlefield')
        projected['objects'].append(obj)
        sources.append(_source(index, obj, definition, ability))
    m.normalize_state(projected)
    pool = [dict(id='pool' + kind, kind=kind, amount=value, uses=[])
            for kind, value in _amounts(players[actor]['mana_pool'])]
    window = dict(priority=_yes(actor == before['priority_player']),
                  active=_yes(actor == before['active_player']),
                  main=_yes(before['phase'] == params['main_phase']
                            and before['step'] == params['main_step']),
                  empty_stack=_yes(not before['stack']))
    return dict(version='mechanical-procedure-v1', actor=actor, state=projected,
                window=window, variables={}, pool=pool, sources=sources, proposal=proposal)
