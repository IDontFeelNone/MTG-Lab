"""Run with PYTHONPATH=src:tests from either tree. No external data."""
import io
from release_intelligence import population as p, inference, search, recognition
from test_release_dynamics_questions import panel, case, mana, life
from test_release_companion import crosswalk
from test_knowledge_population import row, as_data

print(p.LOADED)
q = next(q for label,q,expected in panel()
         if [o['card'] for o in q['state']['objects']]==["Ashnod's Altar",'Vorapede']
         and q['state']['objects'][1].get('token'))
qs = [q, case('elf','Elvish Mystic',1,mana('G',1),token='x')[1],
      case('boar','Brindle Boar',4,life(24),token='x')[1]]
for rule in ('','111','111.4','111.7','704.5d'):
    changes = [rule] if rule else []
    pop = p.Population(changes=changes)
    for question in qs:
        print(rule or 'baseline',question['state']['objects'][-1]['card'],end=' ')
        try:
            r = search.compare(question,population=pop)
            print(r['jointly'],r['complete'],bool(search.verify(question,r['witness'],population=pop)),
                  search.replay(question,r,r['report_id'],population=pop)==r)
        except ValueError as exc:
            print(str(exc))
    a = p.Population([dict(name=name,types=['artifact'],abilities=['sacrifice token: '+name])
                      for name in ('draw 1','produce 1 of G')],changes=changes)
    print('token costs eligible', sorted({'draw 1','produce 1 of G'} & a.descriptors().keys()))
for t in ('Land — Island','Land — island','Land — ISLAND','Artifact — Creature',
          'Artifact — Artifact','Artifact'):
    data=[dict(row(1,1),type_line=t,oracle_text='{T}: Add {G}.')]
    print(t,inference._reduce(io.BytesIO(as_data(data)),crosswalk(data)))
for n in (3500,3501,5000):
    try:
        pop=p.Population([dict(name=f'Probe {i}',types=['artifact'],abilities=['tap: draw 1'])
                          for i in range(n)])
        print(n,pop.report()['population'])
    except ValueError as exc:
        print(n,str(exc))
for text in ('sacrifice a creature: deal 1 to any target','sacrifice creature: deal 1 to target any'):
    print(text,recognition.recognize(dict(types=['enchantment'],abilities=[text]))['status'])
