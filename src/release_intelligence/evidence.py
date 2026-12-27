"""Read only pinned public functional observations. No mixed acquisition reader."""
from collections import Counter
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path
import re

from card_intelligence.procedures import allocation, costs
from card_intelligence.state_mana import model as m
from card_rules_pilot import contract
from query.engine import CanonicalQueryEngine, normalize_name

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = {
    'data/knowledge/facts/magic/0895c9b7-ae7d-4bb3-af17-3b75deb50a25/phase132-command-tower-mechanical-mana_fixing.json':
        '3693bbcb8f628b2a0170ed87a61270b3a71f33797cbcaff66d68883f73e77c24',
    'data/knowledge/facts/magic/36cd2364-d113-47d1-b2c4-b088d9eb88dd/phase132-brainstorm-mechanical-card_selection.json':
        '124d5f6b7c9bb2f7aea67293925a1c48a0cd7d73458b2bdcdac2272c8fc254f3',
    'data/knowledge/facts/magic/4b515bb0-f275-4400-8032-3173b799ab40/phase132-walking-ballista-mechanical-direct_damage.json':
        '83a3a822c2f709594a881094c3a498a0f23ab0e5621cee262d6ec81301f4d728',
    'data/knowledge/facts/magic/5b6bdf5a-2742-4851-92cd-a857a3852836/phase132-treasure-cruise-mechanical-draw_three.json':
        'b1a1eb684dadf8db8f8ac442ebd2134422a2436846347fff4c66ab4e5b99eceb',
    'data/knowledge/facts/magic/6ad8011d-3471-4369-9d68-b264cc027487/phase132-sol-ring-mechanical-mana_acceleration.json':
        'dd4d60c78185982404bd20dbc87363294645e088e77934b305a7a29af0e9eef7',
    'data/knowledge/facts/magic/81c70ae7-3c18-4c9b-8505-e4db9e0e6518/phase132-wishclaw-talisman-mechanical-unrestricted_tutor.json':
        '8ea72226eee9c94df18bc64038ec7ce9eade3bff088124a70a449a377fdf2cfa',
    'data/knowledge/facts/magic/b1544f21-7e98-461b-aed5-e748b0168c52/phase132-swords-to-plowshares-mechanical-creature_removal.json':
        '26b3a1086b0a90ceee08eb2ed9c11347cff67ea290de2a40abc4f15bc030469a',
    'data/knowledge/facts/magic/c9b1557b-70b1-44f2-9fc2-7aa0b035b187/phase132-goblin-charbelcher-mechanical-damage_source.json':
        '55290441842f470b55ac02c6d314767257776f5f1d568adb9e5f704dcefc7a62',
    'data/knowledge/facts/magic/cc187110-1148-4090-bbb8-e205694a39f5/phase132-counterspell-mechanical-stack_interaction.json':
        '8a267a1d5e0ee265f6a1075f585b4f1ef849e9b3dbe1b129c60236600cec48d4',
}


def observations():
    """Separate provenance from fragment recognition and from face adjudication."""
    result = {}
    for relative, digest in PUBLIC.items():
        p = ROOT / relative
        m.require(p.resolve() == p and p.is_file() and p.stat().st_size <= 32768, 'OBSERVATION_PATH')
        raw = p.read_bytes()
        m.require(sha256(raw).hexdigest() == digest, 'OBSERVATION_CHANGED')
        data = json.loads(raw)
        subject = data['subject']['card_id']
        m.require(subject not in result and data['subject']['game_id'] == 'magic', 'AMBIGUOUS')
        result[subject] = dict(fact=data['fact_id'], effective=data['effective_at'],
                               sources=[e['source_id'] for e in data['evidence']],
                               pin=digest, fragment=parse(data['value']['data']['claim']))
    return result


def parse(summary):
    """Only complete matches of the retained project summary language."""
    numbers = {'one': 1, 'two': 2, 'three': 3}
    draw = re.fullmatch(r'Draws (two|three) cards(?:, then returns (two|three) cards from hand to the library)?\.', summary)
    if draw:
        return dict(op='draw', quantity=numbers[draw[1]], put_back=numbers.get(draw[2], 0))
    mana = re.fullmatch(r'Produces (one|two|three) colorless mana when tapped\.', summary)
    if mana:
        return dict(op='produce', kind='C', quantity=numbers[mana[1]], requires='tap')
    if summary == "Produces a color in the commander's color identity.":
        return dict(op='produce', requires='palette')
    target = re.fullmatch(r'(Exiles|Counters) a target (spell|creature)\.', summary)
    if target:
        return dict(op=target[1].lower(), target=target[2])
    if summary == 'Can remove a +1/+1 counter to deal one damage to any target.':
        return dict(op='damage', payment='positive_counter', quantity=1)
    if summary == 'Searches the library for a card and puts it into hand.':
        return dict(op='find', destination='hand')
    return dict(op='unsupported')


def evaluate(fragment, *, library=None, hand=None, counters=None, palette=None,
             target=None, tap_available=None):
    """Bound only the recognized effect under supplied premises. No legality claim."""
    for n in library, hand, counters:
        m.require(n is None or type(n) is int and 0 <= n <= m.MAX_QUANTITY, 'QUANTITY')
    op = fragment['op']
    if op == 'draw' and library is not None and hand is not None:
        total = fragment['quantity']
        drawn = min(library, total)
        returned = min(hand + drawn, fragment['put_back'])
        return dict(drawn=drawn, hand=hand+drawn-returned, library=library-drawn+returned,
                    failed_draw=total>library, put_back=returned)
    if op == 'damage' and counters is not None:
        return dict(available=counters>0, left=max(0, counters-1),
                    damage_pending=int(counters>0))
    if op == 'find' and library is not None:
        return dict(available=library>0)
    if op in ('exiles','counters') and target in ('spell','creature','land'):
        return dict(target_matches=target==fragment['target'])
    if op == 'produce':
        if fragment['requires']=='palette' and palette is not None:
            m.require(type(palette) is list and all(k in m.COLORS for k in palette), 'PALETTE')
            return dict(choices=sorted(set(palette)))
        if fragment['requires']=='tap' and type(tap_available) is bool:
            return dict(amount=fragment['quantity'] if tap_available else 0, kind=fragment['kind'])
    return dict(gap='MISSING_PREMISE' if op!='unsupported' else 'INSUFFICIENT_OBSERVATION')


def _prices(text):
    if not isinstance(text,str) or not re.fullmatch(r'(?:\{[A-Z0-9/]{1,5}\}){1,32}', text):
        return []
    try:
        choices = costs.options(re.findall(r'\{[^}]+\}', text), {}, {}, {'value':0})
    except m.Invalid:
        return []
    return [] if any(row['unsupported'] or row['pending'] for row in choices) else [
        row['known'] for row in choices]


def fund(lots, *alternatives):
    """Two different claims on the same stock. No independent pool reset."""
    for prices in product(*alternatives):
        proof = allocation.allocate(lots, [dict(id=f'claim{i}', cost=p)
                                          for i,p in enumerate(prices)])
        if proof['feasible']:
            return proof
    return None


def research(kinds=('W','U','B','R','G')):
    """Which individually affordable pairs compete even after one incremental tap?"""
    m.require(len(kinds)<=8 and all(k in m.KINDS for k in kinds), 'POOL')
    rows = observations()
    db = CanonicalQueryEngine('magic', data_root=ROOT/'data', games_root=ROOT/'data/canonical/games')
    subjects = db.entities(entity_type='card')
    counts = Counter(normalize_name(c.canonical_values['name']) for c in subjects)
    candidates = {}
    for card in subjects:
        item, uid = card.canonical_values, card.canonical_identity
        if uid in rows:
            rows[uid]['name'] = item['name']
        if item.get('layout') == 'normal' and counts[normalize_name(item['name'])] == 1:
            prices = _prices(item.get('mana_cost'))
            if prices:
                candidates[uid] = prices
    m.require(all('name' in r for r in rows.values()), 'UNMATCHED_FACT')
    producers = [(uid,r) for uid,r in rows.items() if r['fragment'].get('requires')=='tap']
    (source, observation), = producers
    extra = evaluate(observation['fragment'],tap_available=True)
    candidates.pop(source,None)
    start = [dict(id=f'unit{i}',kind=k,amount=1,after=-1,uses=[]) for i,k in enumerate(kinds)]
    after = start+[dict(id='added',kind=extra['kind'],amount=extra['amount'],after=-1,uses=[])]
    eligible = {k:v for k,v in candidates.items() if fund(after,v)}
    ledger, tally, example = {}, Counter(), {}
    m.require(len(eligible)<=400, 'PAIR_LIMIT')
    for a,b in combinations(sorted(eligible),2):
        args = eligible[a],eligible[b]
        payment = fund(after,*args)
        status = 'compete' if not payment else 'retained' if fund(start,*args) else 'enabled'
        tally[status] += 1
        ledger[a+'/'+b] = status
        example.setdefault(status,dict(first=a,second=b,prices=list(args),proof=payment))
    return dict(snapshot=db.snapshot().snapshot_id, cards=len(subjects),
                printings=len(db.entities(entity_type='printing')), observations=rows,
                stock=list(kinds), source=source, considered=len(candidates), individual=len(eligible),
                outcomes=dict(tally), examples=example, pairs=len(ledger),
                pin=sha256(contract.canonical(ledger)).hexdigest(),
                authority='RETAINED_FRAGMENTS_AND_PRINTED_COSTS_ONLY')
