"""Sealed independent decision oracles. No imports from the project."""
import json, itertools, collections, pathlib
def emit(name, payload):
    pathlib.Path(name+'.json').write_text(json.dumps(payload, sort_keys=True, indent=2)+'\n')

def delayed():
    # Cast needs the reward. Choose distinct producers, insert the pass exactly once after a.
    rows=[]
    for depth in range(3,9):
        for sequence in itertools.permutations('abcdef',depth-2):
            if 'a' not in sequence: continue
            for i in range(sequence.index('a')+1,len(sequence)+1):
                trace=sequence[:i]+('resolve',)+sequence[i:]+('pin',)
                free=set('bf').difference(trace)
                rows.append((trace, ''.join(sorted(free))))
    assert len(set(h for h,_ in rows))==5056
    return dict(first_hit_depths=dict(collections.Counter(len(h) for h,_ in rows)),
                unspent_bf=dict(collections.Counter(k for _,k in rows)),
                continue_total_horizon=11,settled=True,options=['b','f'],
                individual=[sum(c in k for _,k in rows) for c in 'bf'],
                joint=sum(k=='bf' for _,k in rows), count=len(rows))

def late():
    # Alternate case where an additional independent lot makes joint feasible.
    # Open requires 1. West needs 9 U from w. East needs 1 U from w, e.
    outcomes=[]
    for extra in (False,True):
        all_lots=set('abcdefghi')
        rows={}
        for used in sorted(all_lots|{'z'}):
            left=all_lots-{used}
            west=len(left)>=9
            east=len(left)+extra>=1
            rows[used]=dict(west=west,east=east,joint=west and len(left)+extra>=10)
        outcomes.append(dict(extra=extra,by_open_spend=rows))
    return outcomes

if __name__=='__main__':
    emit('expected',dict(delayed=delayed(),late=late()))
