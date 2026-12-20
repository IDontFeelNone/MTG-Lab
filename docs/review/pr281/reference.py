"""Independent expected values. No production imports or report consumption."""
from itertools import combinations, product
import json

def expected():
    # One responding two-mode group has C plus five colored modes and pass.
    panels = []
    for size in (0, 1, 2, 3, 4, 5):
        palette = 'GRBUW'[:size]
        for restricted in (True, False):
            choices = [None] if restricted else [None, *sorted(palette)]
            panels.append(dict(palette=palette, restricted=restricted,
                               pairs=list(product(choices, [None, 'C', *'WUBRG']))))
    # A known veto or zero payable modes removes every possible reply.
    values = (True, False, None)
    obstacles = []
    for actor, target, funding in product(values, values, ('none', 'conditional', 'fixed')):
        impossible = False in (actor, target) or funding == 'none'
        proven = actor is True and target is True and funding == 'fixed'
        obstacles.append([actor, target, funding, 'NO_ROUTE_IN_DOMAIN' if impossible
                          else 'WITNESSED' if proven else 'UNKNOWN', impossible])
    # Independent whole-group packer over synthetic multiplicities. There
    # are two artifacts for each selected double group. Group 4 conflicts.
    def pages(eligible, cap):
        batches = []
        for key, weight in eligible:
            if not batches or sum(w for _, w in batches[-1]) + weight > cap:
                batches.append([])
            batches[-1].append((key, weight))
        return [[[k for k, w in group] for group in batches[i:i+8]]
                for i in range(0, len(batches), 8)]
    return dict(panels=panels, obstacles=obstacles,
                large=pages([(j,1) for j in range(1,202)],25),
                uneven=pages([(j,1 if j%5==0 else 2) for j in range(1,20) if j!=4],2))

if __name__ == '__main__':
    print(json.dumps(expected(), sort_keys=True, separators=(',', ':')))
