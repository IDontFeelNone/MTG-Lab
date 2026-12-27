"""Original worker differential in separate interpreter invocations."""
from collections import Counter
from itertools import product
import sys
from research_knowledge.policy import Refused
from test_release_corrections import assess, group
from release_intelligence import inference

rows = [group(1), group(2,'{T}: Draw a card.')]
modes = [([],[],3), (['draw'],[],1), (['fixed-production'],[],2),
         (['fixed-production'],['121.1'],0)]
results = Counter()
for (a,b,x),(c,d,y) in product(modes,repeat=2):
    old = assess(rows,unavailable=a,changes=b)
    new = assess(rows,previous=old[0],unavailable=c,changes=d)
    try:
        r = inference._movement(old,new)
    except Refused as exc:
        results[str(exc)] += 1
        continue
    expected = (x.bit_count(), y.bit_count(), (y & ~x).bit_count(), (x & ~y).bit_count(), 0)
    actual = tuple(r[k] for k in ('previous','current','gained','lost','compiled'))
    results['correct' if expected==actual else 'wrong'] += 1
print(sys.argv[1],results)
assert results == (dict(OUTPUT_SCOPE=12,wrong=3,correct=1) if sys.argv[1]=='before'
                   else dict(correct=16))
