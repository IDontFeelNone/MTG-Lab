"""Two prospective falsifications of original blind expectations, using the frozen graph."""
from itertools import combinations

from test_knowledge_blind import obj, query, player, prop
from research_knowledge.discovery import compare, verify

roster = [obj('metal','Palladium Myr',ready=False), obj('forge','Krark-Clan Ironworks'),
          obj('scribe','Midnight Reaper'), obj('heat','Fervor',controller='B')]
q = query(roster,5,[player('pool',4,kind='C'),player('life',19),player('drawn',1),
                    prop('metal','zone','graveyard')], settled=True)
r = compare(q)
assert r['jointly'] and r['complete']
state = verify(q,r['witness'])[':joint']
assert next(o for o in state['objects'] if o['id']=='forge')['zone']=='graveyard'
print('sacrifices', [e.get('sacrifice') for e in r['witness']['routes'][':joint']
                     if 'sacrifice' in e])
q['goals']['line']['tests'].append(prop('forge','zone','battlefield'))
assert compare(q)['jointly'] is False

for ready in (True, False):
    q=query([obj('rock','Arcane Signet'),obj('wings','Ornithopter of Paradise',ready=ready)],
            1,[player('pool',1,kind='B')])
    missing=compare(q)
    results=[]
    for n in range(6):
        for palette in combinations('WUBRG', n):
            q['state']['palette']={'A':list(palette)}
            r=compare(q)
            assert r['complete'] and r['jointly']==(ready or 'B' in palette)
            results.append(r['counts'][':joint'])
    print('ready',ready,'positive',sum(results),'out of',len(results))
    assert missing['complete']==(len(set(results))==1)
