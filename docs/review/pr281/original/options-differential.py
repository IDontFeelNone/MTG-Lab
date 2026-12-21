"""Independent per-role permutation enumeration for additional payment cases."""
from itertools import permutations,product
from collections import Counter
from pathlib import Path
import json
from private_research.options import compare
fixtures=Path('tests/fixtures/mechanical_families_v1')
modes = [['open'],['open','sail'],['open','sink'],[]]
total=0
for uses in product(modes,repeat=3):
 q=json.loads((fixtures/'gate.json').read_bytes())
 pool=q['root']['pool']=[dict(id=label,amount=1,kind='U',uses=mode) for label,mode in zip('abc',uses)]
 groups=Counter()
 for k in range(3):
  keep=set()
  for i,j in permutations(set(range(3))-{k}):
   if not uses[i] or 'sail' in uses[i]:
    keep.add('sail')
    if not uses[j] or 'sink' in uses[j]:
     keep.add(':joint')
   if not uses[j] or 'sink' in uses[j]:
    keep.add('sink')
  groups[tuple(sorted(keep))]+=1
 for reverse in (False,True):
  if reverse:
   pool.reverse()
   q['root']['actions'].reverse()
   for k,row in enumerate(pool): row.update(id='lot'+str(k))
  r=compare(q,['sail','sink'],3)
  observed={tuple(g['preserved']):g['histories'] for g in r['classes']}
  assert observed==groups and r['complete'] and r['prefix_count']==3,(uses,groups,observed)
  total+=1
print('3 lots, 4 restrictions per lot, 2 label and order permutations:',total,'families,',3*total,'histories, 0 discrepancies.')
