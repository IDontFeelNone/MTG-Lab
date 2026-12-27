"""Read developer test vectors only. Do not import the browser adapter."""
import json
import sys

from release_intelligence import search, roster
from release_intelligence.population import Population, pin

p = Population(roster.rows(), release=pin([]))
cases = json.load(sys.stdin)
if not cases:
    raise ValueError("missing comparisons")
for case in cases:
    q, r = case['query'], case['report']
    search.replay(q, r, r['report_id'], population=p)
    if r['witness']:
        if search.verify(q,r['witness'],population=p) != r['final']:
            raise ValueError("witness divergence")
print('Native exact replays', len(cases))
