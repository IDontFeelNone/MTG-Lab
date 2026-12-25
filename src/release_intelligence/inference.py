"""Private worker reducers. No raw material, subject labels or version identifiers exit."""
from dataclasses import asdict

from research_knowledge import population as source
from research_knowledge.policy import _require
from . import dynamics, extraction, search
from .population import Population, pin


def _candidate(row):
    return extraction.extract(row)['descriptor']


def _trial(descriptor):
    """One neutral ready source, no target and no funding. Count actual successors."""
    defs = {'source':descriptor}
    start = dynamics.initial(dict(objects=[dict(id='x',card='source',ready=True)]),defs)
    outcomes,gaps = dynamics.edges(start,defs)
    return any(a['op']=='activate' for a,after in outcomes),bool(gaps)


def _inventory(stream, candidates):
    """Join the third pass by exact membership. Preserve disagreement across blocks.

    Identity conflicts already withheld at the crosswalk stay withheld. Never
    elect a representative printing from discordant siblings. Do not retain
    the source text, even on the diagnosis path.
    """
    groups, seen, forms = {}, set(), {}
    count = 0
    for count, row in enumerate(source._rows(stream), 1):
        _require(count <= candidates.rows and row.get('object')=='card'
                 and source._uuid(row.get('id')) and
                 (row.get('oracle_id') is None or source._uuid(row['oracle_id'])))
        key = 'scryfall.oracle.' + (row.get('oracle_id') or '')
        if key not in candidates.cards:
            continue
        parent = candidates.cards[key]
        printing = 'scryfall.printing.' + row['id']
        _require(printing in parent.printings and printing not in seen)
        seen.add(printing)
        slot = parent.printings[printing]
        _require((parent.name, parent.layout, slot.set_code, slot.collector_number, slot.language)
                 == tuple(row.get(k) for k in ('name','layout','set','collector_number','lang')))
        facts = {k:row[k] for k in ('type_line','oracle_text','power','toughness','loyalty',
                                     'defense','mana_cost','card_faces','keywords','produced_mana')
                 if k in row}
        for field in ('keywords','produced_mana'):
            values = facts.get(field)
            if type(values) is list and all(type(x) is str for x in values):
                facts[field] = sorted(values)
        fingerprint = pin([row.get('object'),row.get('layout'),facts])
        if key in groups:
            if fingerprint != groups[key][0]:
                groups[key] = (None, 'printing-disagreement', None)
            continue
        # Within this verified pass, only complete, mechanically identical
        # shapes share a parse. Names/IDs never select an interpretation.
        if fingerprint not in forms:
            if len(forms) == 512:
                forms.clear()
            result = extraction.extract(row)
            forms[fingerprint] = result['reason'], result['normalized']
        groups[key] = (fingerprint, *forms[fingerprint])
    _require(count == candidates.rows and groups.keys() == candidates.cards.keys()
             and len(seen) == sum(len(g.printings) for g in candidates.cards.values()))
    return groups


def _assess(stream, candidates, *, release, previous=None, changes=None, unavailable=None):
    """Ephemeral analysis inside the eligible processor. No factual write authority.

    The source release (a verified digest for private work), stable identifiers,
    sibling census, projection and implementation all bind the resulting witness.
    Re-read and re-extract each complete release. Only identical mechanical
    premises can share compilation with an earlier, rechecked population.
    """
    groups = _inventory(stream, candidates)
    census = [pin([k, asdict(candidates.cards[k]), groups[k][0]]) for k in sorted(groups)]
    version = pin([extraction.VERSION, release, census])
    gaps = {k:reason for k, (_, reason, premise) in groups.items() if premise is None}
    def premises():
        for key, (_, _, premise) in groups.items():
            if premise is not None:
                yield dict(premise, name=key, exclusions=['conditional-provider-slice'])
    options = dict(release=version, changes=changes, unavailable=unavailable)
    if previous is not None:
        _require(type(previous) is Population and not previous._retained)
        pop = previous.revise(premises(), **options)
    else:
        pop = Population(premises(), retained=False, release=version,
                         changes=() if changes is None else changes,
                         unavailable=() if unavailable is None else unavailable)
    for key in groups.keys() - gaps.keys():
        blocks = pop.record(key)['blocks']
        if blocks:
            gaps[key] = blocks[0]
    return pop, gaps


def _discovery(pop):
    """Probe one bounded draw/funding opportunity, including the removal control.

    Existence only. A negative spot check never rules out other combinations.
    Neither the selected identities nor the reconstructed evidence leave the worker.
    """
    library = 40
    producer = sink = None
    for key, record in pop._records.items():
        if key in pop._excluded:
            continue
        abilities = record['descriptor']['abilities']
        if len(abilities) != 1:
            continue
        a, = abilities
        if a['op']=='mana' and a.get('tap') and type(a.get('amount')) is int and not (
                {'life','cost','loss','sacrifice','on','uses'} & a.keys()) and a['kinds']!='palette':
            if producer is None or a['amount'] > producer[0]:
                producer = a['amount'], key
        if (a['op']=='draw' and a.keys() <= {'op','cost','tap','amount'}
                and len(a.get('cost', []))==1 and a['cost'][0].isdigit()
                and type(a.get('amount',1)) is int and a.get('amount',1)<=library):
            if sink is None or int(a['cost'][0]) < sink[0]:
                sink = int(a['cost'][0]), key
    if not producer or not sink or producer[0] < sink[0]:
        return None
    request = dict(state=dict(library={'A':library}, objects=[dict(id='tap',card=producer[1],ready=True),
                                      dict(id='use',card=sink[1],ready=True)]),
                   goals=dict(draw=dict(tests=[dict(field='drawn',player='A',value=1,compare='ge')]),
                              retain=dict(tests=[dict(field='tapped',object='tap',value=False)])),
                   depth=5,budget=200)
    report = search.compare(request,population=pop)
    search.replay(request,report,report['report_id'],population=pop)
    control = dict(request, state=dict(request['state'],objects=request['state']['objects'][1:]),
                   goals=dict(draw=request['goals']['draw']))
    alone = search.compare(control,population=pop)
    return dict(pair=report, request=request, alone=alone,
                enabled='draw' in report['examples'] and alone['jointly'] is False)


def _reduce(stream, candidates, *, release=None):
    pop, gaps = _assess(stream, candidates, release=release)
    outcomes = {}
    choices = unknown = 0
    for descriptor in pop.descriptors().values():
        shape = pin(descriptor)
        if shape not in outcomes:
            outcomes[shape] = _trial(descriptor)
        possible,gap = outcomes[shape]
        choices += possible
        unknown += gap
    total = len(candidates.cards)
    counts = _validate(dict(groups=total, classified=total-len(gaps), abstained=len(gaps),
                            with_action=choices, with_gaps=unknown, quarantined=candidates.quarantined,
                            unlinked=candidates.unlinked), False)
    if release is not None:
        trial = _discovery(pop)
        counts.update(funding_trials=int(bool(trial)), enabled_draw=int(bool(trial and trial['enabled'])),
                      printing_conflicts=sum(g=='printing-disagreement' for g in gaps.values()))
    return counts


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
                    'first_eight_printings','deferred_groups','funding_trials',
                    'enabled_draw','printing_conflicts'} if plan else set()
        _require(set(result)==required | {'groups','classified','abstained','with_action','with_gaps',
                               'quarantined','unlinked'} and
                 result['groups']==result['classified']+result['abstained'] and
                 result['groups']+result['quarantined']<=source.MAX_GROUPS and
                 max(result['with_action'],result['with_gaps'])<=result['classified'],'OUTPUT_SCOPE')
        if plan:
            _require(result['printing_conflicts'] <= result['abstained'] and
                     result['enabled_draw'] <= result['funding_trials'] <= min(1,result['classified']//2)
                     and result['whole_groups']+result['oversize']==result['groups']
                     and result['first_eight_groups']+result['deferred_groups']==result['whole_groups']
                     and result['first_eight_groups']<=result['first_eight_printings']<=200
                     and result['batches']<=result['whole_groups']<=25*result['batches']
                     and bool(result['deferred_groups'])==(result['batches']>8),'OUTPUT_SCOPE')
    return result


def _movement(prior, current):
    """Measure capability changes by stable parent key, without exporting a key."""
    old, new = prior[0], current[0]
    delta = new.delta(old)
    return _validate_movement(dict(
        previous=len(old._records), current=len(new._records),
        gained=len(delta['gained']), lost=len(delta['lost']), revised=len(delta['revised']),
        compiled=delta['recompiled'], previously_withheld=len(prior[1]), withheld=len(current[1]),
        strengthened=len(set(delta['gained']).intersection(prior[1])),
        weakened=len(set(delta['lost']).intersection(current[1]))))


def _validate_movement(r):
    _require(type(r) is dict and set(r) == {
        'previous','current','gained','lost','revised','compiled','previously_withheld',
        'withheld','strengthened','weakened'} and all(
            type(v) is int and 0 <= v <= source.MAX_GROUPS for v in r.values()), 'OUTPUT_SCOPE')
    _require(r['current']+r['withheld'] <= source.MAX_GROUPS and
             r['previous']+r['previously_withheld'] <= source.MAX_GROUPS and
             r['previous']-r['lost'] == r['current']-r['gained'] >= r['revised'] and
             r['compiled'] == r['gained']+r['revised'] and
             r['strengthened'] <= min(r['previously_withheld'],r['gained']) and
             r['weakened'] <= min(r['withheld'],r['lost']), 'OUTPUT_SCOPE')
    return r
