"""Private worker reducers. No raw material, subject labels or version identifiers exit."""
from collections import Counter
import re

from research_knowledge import population as source
from research_knowledge.policy import _require
from . import dynamics, recognition
from .population import Population, pin

# Deliberately narrow, anchored syntax. Do not strip reminders, conditions,
# punctuation or unparsed suffixes. Factual identity alone is never a match.
_MANA = r'\{[WUBRGC]\}'
_TAP = re.compile(r'\{T\}: Add ((?:' + _MANA + r'){1,6})\.')
_PICK = re.compile(r'\{T\}: Add (' + _MANA + r') or (' + _MANA + r')\.')
_DRAW = re.compile(r'(?:\{([1-9][0-9]?)\}, )?\{T\}: Draw a card\.')
_TYPES = {'Creature','Land','Artifact','Enchantment'}
_BASIC = {'Island','Mountain','Plains','Swamp','Forest'}


def _frame(line):
    if hit := _TAP.fullmatch(line):
        kinds = re.findall(r'\{([WUBRGC])\}',hit[1])
        if len(set(kinds))==1:
            return f'tap: produce {len(kinds)} of {kinds[0]}'
    if hit := _PICK.fullmatch(line):
        return f'tap: produce 1 of {hit[1][1]}/{hit[2][1]}'
    if hit := _DRAW.fullmatch(line):
        return (f'pay {hit[1]}, ' if hit[1] else '')+'tap: draw 1'
    return None


def _candidate(row):
    if row.get('layout')!='normal' or 'card_faces' in row:
        return None
    type_line, text = row.get('type_line'),row.get('oracle_text')
    if type(type_line) is not str or type(text) is not str or len(type_line)>200 or len(text)>2048:
        return None
    base, separator, subs = type_line.partition(' — ')
    if (base != ' '.join(base.split()) or
            separator and not re.fullmatch(r"[A-Za-z][A-Za-z'-]*(?: [A-Za-z][A-Za-z'-]*)*",subs)):
        return None
    if not base.split() or not set(base.split())<=_TYPES or set(subs.split()) & _BASIC:
        return None  # implicit basic-type abilities need a separate pass
    tags = base.lower().split()
    tags += [s.lower() for s in subs.split() if s in ('Elf','Clue','Food','Treasure')]
    value = None
    if 'creature' in tags:
        toughness = row.get('toughness')
        if type(toughness) is not str or not re.fullmatch(r'[1-9][0-9]?',toughness):
            return None
        value = int(toughness)
    statements = [_frame(line) for line in text.split('\n')]
    if any(item is None for item in statements):
        return None
    return recognition.recognize(dict(types=tags, toughness=value, abilities=statements))['descriptor']


def _trial(descriptor):
    """One neutral ready source, no target and no funding. Count actual successors."""
    defs = {'source':descriptor}
    start = dynamics.initial(dict(objects=[dict(id='x',card='source',ready=True)]),defs)
    outcomes,gaps = dynamics.edges(start,defs)
    return any(a['op']=='activate' for a,after in outcomes),bool(gaps)


def _reduce(stream, candidates):
    cohort, shapes = {}, {}
    for row in source._rows(stream):
        key = 'scryfall.oracle.'+(row.get('oracle_id') or '')
        if key not in candidates.cards:
            continue
        parent = candidates.cards[key]
        _require('scryfall.printing.'+row['id'] in parent.printings)
        # Every printing must agree on mechanically consumed fields including
        # siblings. Whole-group failed or ambiguous classifications stay out.
        d = _candidate(row)
        canonical = pin([d, row.get('type_line'),row.get('oracle_text'),
                         row.get('toughness'),row.get('mana_cost')]) if d else None
        if cohort.setdefault(key,canonical)!=canonical:
            cohort[key] = None
        if d:
            shapes[canonical] = d
    _require(cohort.keys()==candidates.cards.keys())
    counts = Counter(cohort.values())
    abstained = counts.pop(None,0)
    choices,unknown = 0,0
    for shape,n in counts.items():
        possible,gap = _trial(shapes[shape])
        choices += n*possible
        unknown += n*gap
    return _validate(dict(groups=len(cohort), classified=sum(counts.values()), abstained=abstained,
                          with_action=choices, with_gaps=unknown, quarantined=candidates.quarantined,
                          unlinked=candidates.unlinked),False)


def _impact(old,new):
    pop = Population()
    names = list(pop.descriptors())
    deps = {f's{i}':pop.record(n)['depends'] for i,n in enumerate(names)}
    rows = old.impact(new,deps)['subjects'].values()
    return _validate(dict(projections=len(names), changed=sum(bool(r['impacted']) for r in rows),
                          unresolved=sum(bool(r['unavailable']) for r in rows),
                          review=sum(bool(r['impacted'] or r['unavailable']) for r in rows)), True)


def _validate(result, rules, *, plan=False):
    _require(type(result) is dict and all(type(v) is int and 0<=v<=source.MAX_PRINTINGS
                                         for v in result.values()), 'OUTPUT_SCOPE')
    if rules:
        _require(set(result)=={'projections','changed','unresolved','review'} and
                 max(result['changed'],result['unresolved'])<=result['review']<=result['projections']
                 and result['review']<=result['changed']+result['unresolved'],'OUTPUT_SCOPE')
    else:
        required = {'whole_groups','oversize','batches','first_eight_groups',
                    'first_eight_printings','deferred_groups'} if plan else set()
        _require(set(result)==required | {'groups','classified','abstained','with_action','with_gaps',
                               'quarantined','unlinked'} and
                 result['groups']==result['classified']+result['abstained'] and
                 result['groups']+result['quarantined']<=source.MAX_GROUPS and
                 max(result['with_action'],result['with_gaps'])<=result['classified'],'OUTPUT_SCOPE')
        if plan:
            _require(result['whole_groups']+result['oversize']==result['groups']
                     and result['first_eight_groups']+result['deferred_groups']==result['whole_groups']
                     and result['first_eight_groups']<=result['first_eight_printings']<=200
                     and result['batches']<=result['whole_groups']<=25*result['batches']
                     and bool(result['deferred_groups'])==(result['batches']>8),'OUTPUT_SCOPE')
    return result
