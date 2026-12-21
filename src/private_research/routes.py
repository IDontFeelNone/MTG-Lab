"""Discover conditionally funded target interactions from whole historical groups.

One instance per supplied group per side. The fixed question is a single
paid activation, with either no response or one immediate opposing tap.
Routes do not exhaust alternate timing, stack or strategic decisions.
"""
from hashlib import sha256
from pathlib import Path
import json

from card_rules_pilot import contract
from . import lands, scope

VERSION = 'historical-route-panel-v2'
FOLDER = Path('docs/design/rules-card-intelligence-v1')
COLORS = tuple(lands.scenario.COLORS)
_ORIGINAL = sha256(Path(__file__).read_bytes()).hexdigest()


def _require(condition):
    if not condition:
        raise ValueError('route outside fixed historical evidence')


def catalog():
    """Only the two reviewed, minimized join tables. Recheck before each selection."""
    pins = scope.require('history', 'land-v1', 'observe')['evidence']
    def read(name):
        p = FOLDER / name
        _require(all(not a.is_symlink() for a in (p, *p.parents)) and p.is_file()
                 and p.stat().st_size == pins[name]['bytes'])
        with p.open('rb') as f:
            raw = f.read(pins[name]['bytes'] + 1)
        _require(sha256(raw).hexdigest() == pins[name]['sha256'])
        return contract.parse_json(raw)

    joins = read('identity-joins.json')
    audit = read('source-bindings.json')
    _require(joins['decision_id'] == pins['decision_id'] and
             any(r['path'] == 'data/review/land-semantic-decisions/owner-acceptance-v1.json'
                 and r['sha256'] == 'd842e14ba5609f21820c6a6ef9bd686d835169e2162d456911aacfe0b2ca6063'
                 for r in audit['files']))
    historical = {r['subject']: r for r in lands.inventory()['subjects']}
    groups = {}
    for s in joins['subjects']:
        row = historical[s['subject_id']]
        _require(row['card'][1] == s['card_id'] and row['candidate_id'] == s['candidate_id']
                 and row['field_id'] == s['source_field_identity']
                 and row['collection'] == joins['collection_id'])
        card = next(c for c in joins['cards'] if c['card_id'] == s['card_id'])
        _require(card['printing_id'] == row['printing'][1] and card['provider_record_id'] == row['observation'][1]
                 and card['dossier_id'] == row['dossier_id'] == s['mechanical_dossier_id'])
        group = groups.setdefault(card['card_id'], dict(
            card=row['card'], printing=row['printing'], observation=row['observation'],
            decision=pins['decision_id'], face=row['face'], release=row['release'], subjects={}))
        group['subjects'][s['subject_id']] = s['candidate_id']
    for row in historical.values():
        _require(groups[row['card'][1]]['subjects'] ==
                 {**row['siblings'], row['subject']: row['candidate_id']})
    return groups


# Possible *kinds*, independent of palette, amount, and upstream payment.
# Unknown patterns lack an exclusion proof. A generic cost imposes no filter.
_KINDS = {'fixed_colorless': ('C',), 'unrestricted_color_choice': COLORS,
          'commander_color_context_dependent': COLORS, 'swamp_count_dependent': ('B',)}


def _modes(group, palette, gaps, side, *, require_colorless=False):
    for name in sorted(group['subjects']):
        row = lands._get(name)
        if row.pattern in (lands._TRIGGER, lands._UTILITY):
            continue
        kinds = _KINDS.get(row.pattern)
        if require_colorless and kinds is not None and 'C' not in kinds:
            continue
        if row.pattern == 'fixed_colorless':
            yield dict(subject=name, choice=None, palette=None)
        elif row.pattern == 'unrestricted_color_choice':
            for color in COLORS:
                yield dict(subject=name, choice=color, palette=None)
        elif row.pattern == 'commander_color_context_dependent' and side == 'A':
            if palette is None:
                gaps.append([side, name, 'NEED_PALETTE'])
            else:
                for color in sorted(palette):
                    yield dict(subject=name, choice=color, palette=palette)
        else:
            gaps.append([side, name, 'ADDITIONAL_PAYMENT_OR_RESPONSE_CONTEXT'])


def _inputs(q):
    _require(type(q) is dict and set(q) == {'controlled', 'opposing', 'priority', 'eligible',
                                             'palette', 'colorless_only'})
    groups = catalog()
    _require(type(q['controlled']) is list and 1 <= len(q['controlled']) <= 6)
    for group in [*q['controlled'], q['opposing']]:
        _require(type(group) is dict and type(group.get('card')) is list and
                 len(group['card']) == 2 and type(group['card'][1]) is str)
        contract.exact(group, groups.get(group['card'][1]))
    keys = [g['card'][1] for g in q['controlled']]
    colors = q['palette']
    _require(len(set(keys)) == len(keys) and type(q['colorless_only']) is bool and
             all(type(q[k]) is bool or q[k] is None for k in ('eligible', 'priority')))
    _require(colors is None or (type(colors) is list and len(colors) <= 5 and
             all(c in COLORS for c in colors) and len(colors) == len(set(colors))))
    roles = [(g, name) for g in q['controlled'] for name in g['subjects']
             if lands._get(name).pattern == lands._UTILITY]
    _require(len(roles) == 1)
    group, utility = roles[0]
    dual, = [n for n in group['subjects'] if lands._get(n).pattern == 'fixed_colorless']
    return group, utility, dual


def discover(request):
    q = json.loads(contract.owned(request, limit=16384))
    device, utility, dual = _inputs(q)
    gaps, paths = [], []
    target = q['opposing']
    # Validate the entire request first. A known veto defeats the conjunction
    # even if its other inputs are missing. A reply depends on a live payment.
    funding = []
    if q['priority'] is not False and q['eligible'] is not False:
        for group in sorted(q['controlled'], key=lambda g: g['card']):
            if group != device:
                funding.extend(_modes(group, q['palette'], gaps, 'A',
                                      require_colorless=q['colorless_only']))
    responses = list(_modes(target, None, gaps, 'B')) if funding else []
    # No response requires only the target's tap listeners, independent of its
    # mana ability. Same-ability damage never fires on that external tap.
    any_mana = next(n for n in target['subjects'] if lands._get(n).pattern not in
                    (lands._TRIGGER, lands._UTILITY))
    settle = ['pass:A', 'pass:B', 'resolve']
    for mode in funding:
        for reply in [None, *responses]:
            args = dict(funding=mode['subject'], choice=mode['choice'], palette=mode['palette'],
                        utility=utility, dual=dual, eligible=q['eligible'], priority=q['priority'],
                        target_subject=reply['subject'] if reply else any_mana,
                        response_choice=reply['choice'] if reply else None)
            # This closed profile can leave at most three entries. Resolve
            # each in turn and require two independent decisions every time.
            first = ['produce:plain', 'activate:plain']
            if reply:
                first += ['pass:A', 'respond:B', 'pass:B', 'pass:A', 'resolve']
            else:
                first += settle
            for _ in range(3):
                result = lands.utility_path(first, **args)
                witness = result['witness']
                last = witness['state']
                if witness['status'] != 'SATISFIED' or not last['stack']:
                    break
                first += settle
            if witness['status'] != 'SATISFIED':
                if witness['status'] == 'UNRESOLVED':
                    gaps.append(['procedure', mode['subject'], witness['reason']])
                continue
            _require(not last['stack'] and last['resolved'] in ('TAPPED', 'ALREADY_TAPPED'))
            paths.append(dict(witness_id=result['id'], arguments=result['request'],
                              paid_from=mode, response=reply, resolution=last['resolved'],
                              actor_life=last['life'], opposing_life=last['opponent_life'],
                              opposing_mana=last['opponent_mana']))
    _require(_ORIGINAL == sha256(Path(__file__).read_bytes()).hexdigest())
    return contract.seal(VERSION, dict(
        version=VERSION, scope='ONE_ACTIVATION_ZERO_OR_ONE_RESPONSE_THEN_PASS',
        assumption='UNTAPPED_DISTINCT_INSTANCES_A_PRIORITY_AFTER_EACH_RESOLUTION',
        question=q, implementation=lands.implementation_identity(), adapter=_ORIGINAL,
        routes=paths, count=len(paths) if not gaps else None, complete=not gaps,
        gaps=[list(row) for row in sorted(set(tuple(row) for row in gaps))],
        status='WITNESSED' if paths else 'UNKNOWN' if gaps else 'NO_ROUTE_IN_DOMAIN',
        authority='HISTORICAL_CONDITIONAL_ONLY', execution='BLOCKED'), 'id')


def detail(request, record, expected_id, index):
    fresh = discover(request)
    contract.exact(record, fresh)
    _require(fresh['id'] == expected_id and type(index) is int and 0 <= index < len(fresh['routes']))
    row = fresh['routes'][index]
    witness = lands.utility_path(**row['arguments'])
    _require(witness['id'] == row['witness_id'])
    return witness


def sample():
    groups = list(catalog().values())
    def by_pattern(pattern, damage):
        return next(g for g in groups if any(lands._get(k).pattern == pattern and
                    lands._get(k).exposure == damage for k in g['subjects']))
    opponent = by_pattern('unrestricted_color_choice', 3)
    return dict(controlled=[by_pattern(lands._UTILITY, 0), opponent], opposing=opponent,
                eligible=True, priority=True, colorless_only=False, palette=None)


if __name__ == '__main__':
    report = discover(sample())
    print('Conditional payment / response / opposing mana / life A, B')
    for row in report['routes']:
        reply = row['response']
        print(row['paid_from']['choice'] or 'C', (reply['choice'] or 'C') if reply else 'pass',
              row['opposing_mana'], row['actor_life'], row['opposing_life'])
    print(report['scope'], report['status'], report['count'], report['id'])
