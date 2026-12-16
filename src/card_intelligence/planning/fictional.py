"""Read-only discovery for one spell in the pinned Fictional Duel profile."""
from ..procedures.fictional import fictional_request as _project
from ..state_mana.model import require


def _candidates(semantics, state, actor):
    battlefield = {z['zone_id'] for z in state.zones if z['kind'] == 'battlefield'}
    abilities = {d.identity: d.abilities for d in semantics}
    pairs = []
    for obj in state.objects:
        if obj['controller'] != actor or obj['zone_id'] not in battlefield:
            continue
        # A known tap rules out a tap cost. Preserve unknown tap facts and
        # let the procedure adapter refuse any unsupported activation.
        options = [a['ability_id'] for a in abilities[obj['semantics_id']]
                   if not (a['tap_cost'] and obj['tapped'] is True)]
        require(len(options) <= 1, 'MULTIPLE_FICTIONAL_ABILITIES')
        if options:
            pairs.append((obj['object_id'], options[0]))
    return sorted(pairs)


def fictional_request(snapshot, semantics, state, *, actor, spell):
    """Discover optional sources without selecting an order or taking actions.

    Each candidate must project to a single supported ability on its public
    resource. Source IDs follow object ID order, independent of input order.
    The caller can inspect the returned request before evaluating it separately.
    """
    # Validate the exact native bindings, profile and active objects before
    # looking up abilities. Reuse this projection if the pool is the only lot.
    request = _project(snapshot, semantics, state, actor=actor, spell=spell, activations=[])
    pairs = _candidates(semantics, state, actor)
    if pairs:
        request = _project(snapshot, semantics, state, actor=actor, spell=spell, activations=pairs)
    request['version'] = 'mechanical-planning-v1'
    request['goals'] = [request.pop('proposal')]
    request['objective'] = dict(mandatory=[], preserve={}, rank=['activations', 'spent'], budget=256)
    return request
