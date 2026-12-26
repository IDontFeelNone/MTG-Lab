"""Operational diagnostics over public conditional observations."""
from collections import Counter
from . import dynamics, roster
from .population import Population, pin
from .search import compare
from research_knowledge.examples import sample, subject, test, stock
from research_knowledge import engine


def example(name):
    if name in ('return','coffers','port','tokens'):
        return sample(name)
    if name == 'kitchen':
        objects = [subject('cook','Gilded Goose'), subject('cat','Cauldron Familiar',zone='graveyard'),
                   subject('baker','Experimental Confectioner')]
        return dict(state=dict(objects=objects, pool=[stock('G',2)]), depth=14, budget=2500,
                    goals=dict(recover=dict(tests=[test('zone','battlefield',object='cat'),
                                                   test('life',21,player='A')]),
                               army=dict(tests=[test('tokens',1,player='A')])))
    if name == 'clue':
        objects = [subject('clue','#clue'), subject('school','Ulvenwald Mysteries'),
                   subject('tracker','Tireless Tracker')]
        return dict(state=dict(objects=objects, pool=[stock('C',2)]),depth=10,budget=1200,
                    goals=dict(card=dict(tests=[test('drawn',1,player='A')]),
                               pressure=dict(tests=[test('counters',1,object='tracker'),
                                                    test('creatures',2,player='A')])))
    if name == 'payoff':
        objects = [subject('priest','Hallowed Priest'),subject('animal','Brindle Boar'),
                   subject('blessing','Boon Reflection'),subject('training','Hardened Scales')]
        return dict(state=dict(objects=objects),depth=7,budget=300,
                    goals=dict(life=dict(tests=[test('life',28,player='A')]),
                               counters=dict(tests=[test('counters',2,object='priest')])))
    if name == 'draw':
        objects = [subject('source','Mana Confluence'),subject('broker','Vilis, Broker of Blood'),
                   subject('reward','Chasm Skulker')]
        return dict(state=dict(objects=objects,library={'A':1}),depth=7,budget=400,
                    goals=dict(stock=dict(tests=[test('pool',1,player='A')]),
                               growth=dict(tests=[test('drawn',1,player='A'),
                                                  test('counters',1,object='reward')])))
    raise ValueError('UNKNOWN_EXAMPLE')


def entry(descriptor):
    """Counterfactual on the same permanent arriving alone, before resolving triggers.

    This event probe is not a route from the opening hand. The incoming permanent
    has not been continuously controlled. No tap was paid or assumed on arrival.
    """
    defs = dynamics.catalog({'incoming':descriptor})
    first = dynamics.initial(dict(objects=[subject('a','incoming',ready=False)]),defs)
    tx = dynamics.Transaction(first,defs,defs)
    tx.observe('enter',tx.s['objects'][0])
    f = engine.Frontier()
    f.finish(tx,dict(op='entry'))
    options = set()
    for _,s in f.results:
        rows,gaps = dynamics.edges(s,defs)
        f.gaps.update(gaps)
        options.update(a['kind'] for a,_ in rows if a.get('effect')=='mana')
    return dict(tapped=tx.s['objects'][0]['tapped'],choices=sorted(options),gaps=sorted(f.gaps),
                tap_events=sum(r['event']=='tap' for r in tx.events))


def feedback():
    before = Population(roster.rows(expanded=False))
    revised = before.revise(roster.rows())
    clean = Population()
    delta = revised.delta(before)
    base,now = before.descriptors(),revised.descriptors()
    affected = [n for n in base if 'entry-tap' in before.record(n)['exclusions']]
    forecasts = sum(any(a['op']=='mana' and a.get('tap') and not a.get('cost')
                        for a in base[n]['abilities']) for n in affected)
    trials = [(n,entry(base[n]),entry(now[n])) for n in affected]
    questions = {}
    for name in ('clue','kitchen'):
        questions[name] = [compare(example(name),population=p)['jointly'] for p in (before,revised)]
    return dict(before=before.report()['available'],after=len(now), predicted_tap_losses=forecasts,
                measured_tap_losses=sum(bool(a['choices']) and not b['choices'] for _,a,b in trials),
                tap_events=sum(b['tap_events'] for _,_,b in trials), trial_pin=pin(trials),
                reclassified=len(delta['revised']), added=sum(len(now[n]['abilities'])-
                len(base[n]['abilities']) for n in now), recompiled=revised.recompiled,
                matches_rebuild=clean.check()==revised.check(), opportunities=questions)


def priorities(population):
    """Rank co-occurring declared exclusions. Counts measure exposure, not success."""
    subjects = population.descriptors()
    frequencies = Counter()
    abilities = Counter()
    for name,desc in subjects.items():
        for tag in set(population.record(name)['exclusions'])-{'historical-slice'}:
            frequencies[tag] += 1
            abilities[tag] += len(desc['abilities'])
    return [dict(gap=k,subjects=frequencies[k],affected_slices=abilities[k])
            for k in sorted(frequencies,key=lambda k:(-frequencies[k],k))]
