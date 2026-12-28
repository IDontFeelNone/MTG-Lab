"""Independent process on the same adapter as the phone. No browser claim here."""
import json
import time
from collections import Counter

from test_release_dynamics_questions import panel
from bridge import _study, _spec, _scan, _opportunities, _handle
from release_intelligence.population import Population

p = Population(**_spec({})[0])
started = time.monotonic()
out = Counter()
for label, q, expected in panel():
    result = _study(dict(op='compare',query=q), p)
    report = result['report']
    assert report['complete'] and report['jointly'] is expected, label
    assert bool(result['frames']) is expected, label
    out[str(expected)] += 1
assert sum(out.values())==120
print('Cross-card expected outcomes',out,'seconds',time.monotonic()-started)
start = time.monotonic()
leads = _opportunities(p)['leads']
results = Counter()
work = 0
seen = set()
for i in range(0,leads,4):
    for trial in _scan(p,i)['trials']:
        key = json.dumps(trial['query'],sort_keys=True)
        assert key not in seen
        seen.add(key)
        results[trial['reason'],trial['route'],trial['complete']] += 1
        work += trial['work']
assert len(seen)==leads
print('Role scan',results,'edges',work,'seconds',time.monotonic()-start)
historical = _handle(dict(library={},op='historical'))
for pair in historical['comparisons']:
    r = pair['report']
    print('Historical conditional',pair['request']['state']['sink'],r['separately'],r['jointly'],r['complete'])
notes = [dict(name='Grey',type='Creature',toughness='1',lines='When this creature dies, investigate.'),
         dict(name='Clear',type='Artifact',lines='{T}: Investigate.'),
         dict(name='Rejected',type='Artifact',lines='{T}: Investigate.\nUnmodeled.')]
start = time.monotonic()
r = _handle(dict(op='revise',previous=dict(notes=notes,investigate=False),library=dict(notes=notes)))
print('Clue prediction',len(notes),'actual',r['delta'],'seconds',time.monotonic()-start)
