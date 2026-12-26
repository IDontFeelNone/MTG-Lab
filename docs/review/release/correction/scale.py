"""In-memory, authored Scryfall-shaped capacity. No provider or private material."""
import io
import json
import resource
import sys
import time

from release_intelligence import inference, search
from test_release_companion import crosswalk
from test_knowledge_population import as_data, row


def run(n):
    assert 5_000 <= n <= 30_000
    times = {}
    def measure(label, records, previous=None, **kwargs):
        start = time.monotonic()
        pop, gaps = inference._assess(io.BytesIO(as_data(records)), crosswalk(records),
                                      release='capacity', previous=previous, **kwargs)
        times[label] = round(time.monotonic()-start, 3)
        return pop, gaps

    def record(i):
        return dict(row(i,i), type_line='Artifact', oracle_text=(
            '{T}: Add {C}{C}.' if i%2 else '{2}, {T}: Draw a card.'))

    records = [record(i) for i in range(1,n+1)]
    records.append(dict(records[0], id=row(1,n+2)['id'],collector_number=str(n+2)))
    initial, gaps = measure('initial', records)
    assert not gaps and initial.report()['available']==n
    # One sibling disagrees. A second group disappears. A third changes
    # price. A new identity enters. Revoke the draw family, then restore it.
    records[-1]['oracle_text'] = '{T}: Add {R}.'
    records[3]['oracle_text'] = '{3}, {T}: Draw a card.'
    records[1] = record(n+1)
    revised, held = measure('withdraw', records, initial, unavailable=['draw'])
    assert revised.recompiled==2 and len(held)==n//2
    restored, diagnostics = measure('restore', records, revised, unavailable=[])
    clean, clean_gaps = measure('rebuild', records[::-1])
    assert restored.recompiled==0 and restored.check()==clean.check()
    assert diagnostics==clean_gaps and list(diagnostics.values())==['printing-disagreement']
    result = inference._discovery(restored)
    assert result['enabled'] and not result['pair']['jointly']
    assert search.verify(result['request'],result['pair']['witness'],population=clean)==result['pair']['final']
    return dict(authored_groups=n, printings=len(records), revised_available=restored.report()['available'],
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, seconds=times,
                compiled_on_change=revised.recompiled, compiled_on_restoration=restored.recompiled,
                matched_clean=True, revision=restored.check(), interaction_reconstructed=True)


if __name__=='__main__':
    print(json.dumps(run(int(sys.argv[1])),sort_keys=True))
