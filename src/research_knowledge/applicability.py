"""Apply computed inventory to recorded costs without obtaining any Oracle text."""
from collections import Counter
from pathlib import Path
import re

from card_intelligence.procedures import allocation, costs
from card_intelligence.state_mana import model as m
from card_rules_pilot import contract
from query.engine import CanonicalQueryEngine, normalize_name
from .cards import families


def evaluate(cost, lots):
    """One fresh question per cost, alternative vectors never charged together."""
    if not isinstance(cost, str) or not cost:
        return 'missing', None
    if len(cost) > 224 or not re.fullmatch(r'(?:\{[A-Z0-9/]{1,5}\}){1,32}', cost):
        return 'unsupported', None
    try:
        options = costs.options(re.findall(r'\{[^}]+\}', cost), {}, {}, {'value': 0})
    except m.Invalid:
        return 'unsupported', None
    if any(o['unsupported'] for o in options):
        return 'unsupported', None
    if any(o['pending'] for o in options):
        return 'context', None
    for price in options:
        answer = allocation.allocate(lots, [{'id': 'proposal', 'cost': price['known']}])
        if answer['feasible']:
            return 'funded', {'modes': price['modes'], 'payment': answer['assignments']}
    return 'short', None


def survey(pool):
    """Fixed public query path. Each test is independent of other proposals.

    The supplied pool consists of already available lots. This is a cost
    screen only, never a card-specific binding or an assertion of castability.
    """
    pool = m.own(pool)
    m.require(type(pool) is list and len(pool) <= 40, 'POOL_LIMIT')
    for row in pool:
        m.fields(row, ('kind', 'amount', 'id', 'uses', 'player'))
        m.require(type(row['id']) is str, 'LOT_ID')
        m.require(row['player'] in ('A', 'B'), 'PLAYER')
    m.require(len({row['id'] for row in pool}) == len(pool), 'LOT_ID')
    lots = [dict(id=row['id'], after=-1, kind=row['kind'], amount=row['amount'],
                 uses=row['uses']) for row in pool if row['player']=='A']
    allocation.allocate([dict(id=row['id'], after=-1, kind=row['kind'],
                              amount=row['amount'], uses=row['uses'])
                         for row in pool if row['player']=='B'],
                        [dict(id='proposal', cost={})])
    allocation.allocate(lots, [dict(id='proposal', cost={})])
    root = Path(__file__).resolve().parents[2] / 'data'
    q = CanonicalQueryEngine('magic', data_root=root, games_root=root/'canonical/games')
    cards = q.entities(entity_type='card')
    counts = Counter(normalize_name(x.canonical_values['name']) for x in cards)
    known = families()
    result, projected = Counter(), Counter()
    ledger = {}
    for card in cards:
        facts = card.canonical_values
        name = facts['name']
        if counts[normalize_name(name)] != 1:
            status, proof = 'ambiguous', None
        elif facts.get('layout') != 'normal':
            status, proof = 'layout', None
        else:
            status, proof = evaluate(facts.get('mana_cost'), lots)
            if name in known:
                projected.update(known[name])
        ledger[card.canonical_identity] = [status, proof]
        result[status] += 1
    return contract.seal('catalog-screen-v1', dict(
        snapshot=q.snapshot().snapshot_id, cards=len(cards), distinct_names=len(counts),
        printings=len(q.entities(entity_type='printing')), outcomes=dict(result),
        screened=result['funded']+result['short'], pool=pool, family_leads=dict(projected),
        census_id=contract.identity('catalog-answers-v1', dict(rows=ledger), 'id'),
        authority='COST_ONLY_NO_CASTING_OR_SEMANTIC_JOIN'), 'report_id')


def after(request, report, expected_id, label):
    """Compare deployable cost coverage before and after a verified opportunity."""
    from . import discovery
    from .state import initial
    from .cards import descriptors
    checked = discovery.replay(request, report, expected_id=expected_id)
    m.require(checked['final'] and type(label) is str and label in checked['final'],
              'NO_VERIFIED_ROUTE')
    end = checked['final'][label]
    m.require(not end['terminal'], 'TERMINAL')
    def usable(position):
        # No new downstream permissions are assigned to restricted lots.
        return [{k: lot[k] for k in ('id','player','amount','kind','uses')}
                for lot in position['pool']]
    before = survey(usable(initial(request['state'], descriptors())))
    result = survey(usable(end))
    m.require(before['snapshot']==result['snapshot'], 'CATALOG_CHANGED')
    return dict(before=before, after=result, route=label, interaction=expected_id)
