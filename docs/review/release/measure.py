"""Recompute public conditional measurements, including a separate pair oracle."""
from collections import Counter
from itertools import combinations, product
from pathlib import Path
import json
import os
import resource
import time
import tracemalloc

from query.engine import CanonicalQueryEngine, normalize_name
from release_intelligence import evidence, population as p, roster, insights, search
from research_knowledge import cards, discovery
from test_release_blind import assess, SUBJECTS


def timed(function):
    tracemalloc.start()
    start = time.monotonic()
    result = function()
    seconds = time.monotonic() - start
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return result,dict(seconds=round(seconds,5),python_peak_bytes=peak)


def pairs():
    # Independently price both claims on each pair by simultaneous counting
    # per alternative. Restricted and staged pools aren't in this experiment.
    r = evidence.research(('U','B'))
    db = CanonicalQueryEngine('magic',data_root=Path('data'),games_root=Path('data/canonical/games'))
    assert db.snapshot().snapshot_id==r['snapshot']
    subjects = db.entities(entity_type='card')
    counts = Counter(normalize_name(c.canonical_values['name']) for c in subjects)

    def enough(stock,*choices):
        for vector in product(*choices):
            need = sum((Counter(v) for v in vector),Counter())
            if need.total()<=stock.total() and all(need[k]<=stock[k] for k in need if k!='generic'):
                return True
        return False

    before,after = Counter('UB'),Counter('UBCC')
    eligible, identities = {},set()
    for c in subjects:
        fields = c.canonical_values
        name = normalize_name(fields['name'])
        identities.add(name)
        if (fields.get('layout')=='normal' and counts[name]==1 and c.canonical_identity!=r['source']):
            prices = evidence._prices(fields.get('mana_cost'))
            if enough(after,prices):
                eligible[c.canonical_identity] = prices
    ledger = {}
    for a,b in combinations(sorted(eligible),2):
        claims = eligible[a],eligible[b]
        ledger[a+'/'+b] = ('retained' if enough(before,*claims) else
                           'enabled' if enough(after,*claims) else 'compete')
    assert 'sha256:'+r['pin']==p.pin(ledger)
    assert r['outcomes']==Counter(ledger.values())
    assert set(r['observations'])<={s.canonical_identity for s in subjects}
    return dict(snapshot=r['snapshot'],cards=r['cards'],names=len(identities),
                printings=r['printings'],observed=len(r['observations']),
                considered=r['considered'],eligible=len(eligible),pairs=len(ledger),
                reference=p.pin(ledger),outcomes=r['outcomes'],
                name_overlap=len(identities.intersection(map(normalize_name,p.Population().descriptors()))))


def run():
    pre = p.Population(roster.rows(expanded=False))
    rows = roster.rows()
    incremental, inc = timed(lambda:pre.revise(rows))
    clean, full = timed(lambda:p.Population(rows))
    assert clean.check()==incremental.check()
    old = cards.descriptors()
    fam = Counter(k for groups in cards.families().values() for k in groups)
    printings, t = timed(pairs)
    benchmarks = {}
    for name in ('clue','kitchen','payoff','draw','return'):
        q = insights.example(name)
        report = search.compare(q,population=clean)
        assert report['jointly'] and report['complete']
        audit = search.verify(q,report['witness'],population=clean)
        assert audit==report['final']
        benchmarks[name]=dict(edges=len(report['witness']['routes'][':joint']),
                              pin=report['report_id'],**report['metrics'])
    blind = assess()
    del blind['cases']
    assert {row['subject'] for row in SUBJECTS}==set(
        Path('docs/review/release/holdout.txt').read_text().splitlines())
    assert not set(x['name'] for x in rows).intersection(x['subject'] for x in SUBJECTS)
    return dict(implementation=p.LOADED, predecessor=discovery.implementation(),
                before=dict(cards=len(old),families=len(fam),reusable=sum(n>1 for n in fam.values()),
                            abilities=sum(len(d['abilities']) for d in old.values())),
                inventory=clean.report(),blind=blind,experiments=benchmarks,
                pre=pre.report()['abilities'],feedback=insights.feedback(),
                measures=dict(incremental=inc,full=full,pairs=t),actual=printings,
                priorities=insights.priorities(clean)[:12],
                record_bytes=len(p.contract.canonical(clean._records)),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True))
