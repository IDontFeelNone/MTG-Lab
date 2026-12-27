"""Exercise pinned project observations as a distinct input to the native search.

No provider text, private reader, roster name dispatch or current acceptance.
The tap-output fact has no type or sibling claim. Its ready, unrestricted
artifact premises are explicit assumptions. Damage is approximated only by
the life delta for the two historical readings with such exposure.
"""
from card_intelligence.state_mana import model as m
from private_research import lands, routes
from research_knowledge.examples import subject, step, test
from . import evidence, search
from .population import Population, pin


def _statement(r):
    price = r['generic_cost']
    exposure = r['damage_clause']
    if r['trigger']:
        m.require(not r['tap_cost'] and r['pattern'] == 'damage_trigger_without_mana_output'
                  and exposure and price is None, 'HISTORICAL_TRIGGER')
        return f'when this taps: lose {exposure} life'
    m.require(r['tap_cost'] and price is not None, 'HISTORICAL_COST')
    prefix = (f'pay {price}, ' if price else '') + 'tap: '
    effect = {
        'fixed_colorless': 'produce 1 of C',
        'commander_color_context_dependent': 'produce 1 of palette',
        'swamp_count_dependent': 'produce swamps of B',
        'unrestricted_color_choice': 'produce 1 of any color',
        'targeted_land_tapping_utility': 'tap target land',
    }.get(r['pattern'])
    m.require(effect is not None and (not exposure or effect.startswith('produce ')),
              'HISTORICAL_EFFECT')
    return prefix + effect + (f' and lose {exposure} life' if exposure else '')


def joined():
    groups = routes.catalog()
    readings = {r['subject']: r for r in lands.inventory()['subjects']}
    rows, evidence_links = [], {}
    for key, group in sorted(groups.items()):
        siblings = [readings[s] for s in sorted(group['subjects'])]
        for r in siblings:
            m.require(r['card']==group['card'] and r['face']=='host_card' and
                      r['release']==group['release'] and r['printing']==group['printing'] and
                      r['observation']==group['observation'] and
                      {**r['siblings'],r['subject']:r['candidate_id']}==group['subjects'],
                      'EVIDENCE_JOIN')
        rows.append(dict(name=key, types=['land'], abilities=list(map(_statement,siblings)),
                         exclusions=['historical-slice','no-damage-modifiers']))
        evidence_links[key] = group
    for key, obs in evidence.observations().items():
        a = obs['fragment']
        if a.get('requires')=='tap' and a['op']=='produce':
            m.require(key not in groups, 'UNRESOLVED_OVERLAP')
            rows.append(dict(name=key, types=['artifact'],
                             abilities=[f"tap: produce {a['quantity']} of {a['kind']}"],
                             exclusions=['assumed-artifact','tap-output-fragment','unknown-siblings']))
            evidence_links[key] = obs
    return Population(rows,retained=False,release=pin(evidence_links)), evidence_links


def study():
    """Can one observed tap cover both an activation and a second generic payment?"""
    pop, links = joined()
    defs = pop.descriptors()
    def one(predicate):
        matches = [key for key,d in defs.items() if predicate(d)]
        m.require(len(matches)==1, 'NON_UNIQUE_ROLE')
        return matches[0]
    utility = one(lambda d:any(a.get('target')=='land' and a['op']=='tap' for a in d['abilities']))
    source = one(lambda d:d['types']==['artifact'])
    foe = one(lambda d:d['types']==['land'] and len(d['abilities'])==1 and
              d['abilities'][0].get('kinds')=='C')
    objects = [subject('fuel',source),subject('utility',utility),subject('other',foe,controller='B')]
    goals = dict(activate=dict(steps=[step('resolve',effect='tap',target='other',outcome='resolved')]),
                 additional=dict(steps=[step('spend')]),
                 response=dict(tests=[test('pool',1,player='B',kind='C')]))
    comparisons = []
    for sink in (1,2):
        q = dict(state=dict(objects=objects,sink=sink),goals=goals,depth=8,budget=1800)
        report = search.compare(q,population=pop)
        search.replay(q,report,report['report_id'],population=pop)
        comparisons.append(dict(request=q,report=report))
    return dict(links=links, inventory=pop.report(), comparisons=comparisons,
                scope='HISTORICAL_AND_CONDITIONAL',current=False,execution=False)
