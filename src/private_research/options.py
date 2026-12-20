"""Whole-family conditional options. No source access, semantic approval or game actions."""
import argparse
from collections import Counter
import hashlib
from pathlib import Path
import sys

from card_intelligence.families import domain, graph, reports
from card_intelligence.state_mana import model as m
from card_intelligence.transitions import engine, schema, search, state
from card_rules_pilot import contract


VERSION = 'whole-family-options-v1'
JOINT = ':joint'  # outside the action ID alphabet


def _identity():
    files = {}
    for path in (Path(__file__), Path(__file__).with_name('__init__.py')):
        m.require(path.resolve() == path.absolute() and path.is_file()
                  and path.stat().st_size <= 65536, 'IMPLEMENTATION_MISMATCH')
        with path.open('rb') as stream:
            data = stream.read(65537)
        m.require(len(data) <= 65536, 'IMPLEMENTATION_LIMIT')
        files[path.name] = hashlib.sha256(data).hexdigest()
    binding = dict(predecessor=reports.implementation_identity(), files=files)
    return contract.identity(VERSION, binding, 'implementation_id')


_IMPORTED = _identity()


class _Checkpoints(graph.Builder):
    """Retain one actual state per distinct hit in the bounded V1 graph."""
    def __init__(self, q):
        super().__init__(q, True)
        self.states = {}

    def visit(self, s, index, depth):
        pos = super().visit(s, index, depth)
        if self.nodes[pos]['hit']:
            self.states.setdefault(pos, s)
        return pos


def _parameters(q, options, horizon, settled, preferences):
    schema.number(horizon, q.limit, domain.MAX_HORIZON)
    m.require(type(options) is list and 2 <= len(options) <= 3 and
              all(type(k) is str and k in q.base.actions for k in options) and
              len(set(options)) == len(options) and type(settled) is bool, 'INVALID_OPTIONS')
    keys = options + [JOINT]
    m.require(preferences is None or (type(preferences) is list and
              1 <= len(preferences) <= len(keys) and
              all(type(p) is str and p in keys for p in preferences) and
              len(set(preferences)) == len(preferences)), 'INVALID_PREFERENCES')
    return keys


class _Futures:
    """Share continuation exploration across options AND checkpoint histories.

    Values are paths relative to this boundary. A positive single must never
    imply a joint result. Only an actual path to all requested uses proves it.
    """
    def __init__(self, q, options, horizon, settled):
        self.d, self.options, self.limit, self.settled = q.base, options, horizon, settled
        self.audit = search.Run()
        self.sort_lots = graph.unordered_inventory(q)
        self.memo = {}
        self.hits = self.bytes = self.keys = 0
        self.stop = None

    def visit(self, s, depth, used):
        if self.stop:
            return {}
        answers = {}
        try:
            self.audit.tick()
            # Use the V1 single-lot spend proof for lookup only. Multi-lot
            # payments retain order even when aggregate balances match.
            view = dict(s, pool=sorted(s['pool'], key=lambda r: r['id'])) if self.sort_lots else s
            material = graph.key(view, depth, sorted(used))
            if material in self.memo:
                self.hits += 1
                return self.memo[material]
            self.keys += len(material)
            if self.keys > 16 * 1024 * 1024:
                raise search.Stop('STATE_STORAGE_LIMIT')
            self.memo[material] = answers
            if not self.settled or not s['stack']:
                answers.update((k, ()) for k in used)
                if len(used) == len(self.options):
                    answers[JOINT] = ()
            # Counts are monotone. Exhausted action IDs can never be used
            # again, including after untap, zone changes or payment windows.
            possible = used.union(k for k in self.options
                                  if s['counts'].get(k, 0) < self.d.actions[k].get('limit', 1))
            if len(possible) == len(self.options):
                possible = possible.union([JOINT])
            if s['terminal'] or depth == self.limit or possible <= answers.keys():
                return answers
            for row, after, _ in engine.edges(self.d, s, depth+1, self.audit):
                if self.audit.evaluated == self.d.obj['budget'] * len(self.options):
                    raise search.Stop('OPTION_BUDGET')
                self.audit.evaluated += 1
                self.bytes += len(contract.canonical(row))
                if self.bytes > graph.MAX_GRAPH_BYTES:
                    raise search.Stop('OPTION_STORAGE_LIMIT')
                fresh = (row.get('action'), row.get('during', {}).get('action'))
                marks = used.union(k for k in self.options if k in fresh)
                child = self.visit(after, depth+1, marks)
                for k, suffix in child.items():
                    if k not in answers:
                        answers[k] = (row,) + suffix
                if self.stop:
                    break
        except search.Stop as exc:
            # Unwind with every earlier positive, including one deep inside
            # the interrupted branch. No negative conclusion survives a stop.
            self.stop = str(exc)
        return answers


def _multiplicity(nodes):
    """Count paths to each hit and locate its first DFS ordinal without expansion."""
    weights, first = Counter({0: 1}), {0: 0}
    order = sorted(range(len(nodes)), key=lambda i: nodes[i]['depth'])
    for i in order:
        if i not in first:
            continue
        start = first[i]
        for _, j in nodes[i]['edges']:
            if nodes[j]['found']:
                weights[j] = min(graph.MAX_COUNT, weights[j]+weights[i])
                first[j] = min(first.get(j, start), start)
                start += nodes[j]['found']
    return order, weights, first


def _losses(nodes, order, weights, first, hits):
    # A label disappears irreversibly exactly at a successful edge whose
    # parent still has some preserving checkpoint and whose child has none.
    labels = {}
    losses = {}
    for i in reversed(order):
        if i not in first:
            continue
        children = [j for _, j in nodes[i]['edges'] if nodes[j]['found']]
        possible = labels[i] = set(hits.get(i, {})).union(*(labels[j] for j in children))
        offset = first[i]
        for j in children:
            for key in sorted(possible - labels[j]):
                step = nodes[j]['depth']
                row = losses.setdefault(key, dict(earliest=step, example=offset, steps=Counter()))
                row['steps'][str(step)] += weights[i] * nodes[j]['found']
                if (step, offset) < (row['earliest'], row['example']):
                    row.update(earliest=step, example=offset)
            offset += nodes[j]['found']
    for row in losses.values():
        row['steps'] = dict(row['steps'])
    return losses, labels


def _classes(hits, weights, first, preferences):
    groups = {}
    for i, answers in hits.items():
        key = tuple(sorted(answers))
        group = groups.setdefault(key, dict(preserved=list(key), histories=0, example=first[i]))
        group['histories'] += weights[i]
        group['example'] = min(group['example'], first[i])
    rows = list(groups.values())
    if preferences:
        # Componentwise preference for retaining the explicitly named options.
        # No automatic weighting of life, tempo, resources or strategic value.
        scores = [set(row['preserved']).intersection(preferences) for row in rows]
        for row, score in zip(rows, scores):
            row['dominates'] = [r['example'] for r, v in zip(rows, scores) if score > v]
            row['tied_histories'] = sum(r['histories'] for r, v in zip(rows, scores) if v == score)
            row['undominated'] = not any(v > score for v in scores)
    return sorted(rows, key=lambda row: row['example'])


def _verify(q, options, horizon, settled, witness):
    m.fields(witness, ('checkpoint', 'routes'))
    plan, routes = witness['checkpoint'], witness['routes']
    m.require(type(plan) is dict and type(routes) is dict and
              routes.keys() <= set(options + [JOINT]), 'INVALID_WITNESS')
    expected, _ = domain.reconstruct(q, plan.get('decisions'))
    contract.exact(plan, expected)
    checks = {}
    for label, tail in routes.items():
        depth = len(plan['decisions'])
        m.require(type(tail) is list and 1 <= len(tail) <= horizon-depth, 'INVALID_WITNESS')
        s = plan['final']
        audit = search.Run(audit=True)
        for number, row in enumerate(tail, depth+1):
            s, _ = domain.step(q.base, s, number, row, audit)
        required = options if label == JOINT else [label]
        m.require((not settled or not s['stack']) and all(
            s['counts'].get(k, 0) > plan['final']['counts'].get(k, 0) for k in required),
            'INVALID_WITNESS')
        checks[label] = state.digest(s)
    return checks


def verify(request, options, horizon, witness, *, settled=True):
    """Replay one checkpoint and each offered positive suffix without searching."""
    m.require(_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    q = domain.Question(request)
    keys = _parameters(q, m.own(options), horizon, settled, None)
    result = _verify(q, keys[:-1], horizon, settled, m.own(witness, m.REPORT_BYTES))
    m.require(_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    return result


def _witness(q, family, index, hits, labels):
    path = graph.select(family, index)
    plan, _ = domain.reconstruct(q, path)
    pos, lost = 0, {}
    for step, decision in enumerate(path[len(q.prefix):], len(q.prefix)+1):
        child = next(j for row, j in family['nodes'][pos]['edges'] if row == decision)
        if labels:
            for label in labels[pos] - labels[child]:
                lost[label] = step
        pos = child
    witness = dict(checkpoint=plan, routes={k: list(v) for k, v in hits[pos].items()})
    return witness, lost if labels else None


def compare(request, options, horizon, *, settled=True, preferences=None, index=None):
    """Quantify conditional options over all first-hit histories. Index is zero-based."""
    m.require(_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    options, preferences = m.own(options), m.own(preferences)
    q = domain.Question(request)
    keys = _parameters(q, options, horizon, settled, preferences)
    builder = _Checkpoints(q)
    family = builder.build()
    nodes = family['nodes']
    order, weights, first = _multiplicity(nodes)
    future = _Futures(q, options, horizon, settled)
    hits = {i: future.visit(s, nodes[i]['depth'], frozenset())
            for i, s in builder.states.items() if i in first}
    complete = family['complete'] and not future.stop and not future.audit.gaps
    examples = {k: min(first[i] for i in hits if k in hits[i])
                for k in keys if any(k in row for row in hits.values())}
    counts = {k: sum(weights[i] for i in hits if k in hits[i]) for k in keys}
    separate = [first[i] for i in hits if set(options) <= hits[i].keys()]
    negative = False if complete else None
    losses, labels = _losses(nodes, order, weights, first, hits) if complete else (None, None)
    result = dict(
        version=VERSION, implementation_id=_IMPORTED, input_id=q.id,
        authority='HYPOTHETICAL_ONLY', options=options, preferences=preferences, horizon=horizon,
        settled=settled, index=index, prefix_count=family['count'], prefix_found=family['found'],
        prefix_status=family['status'], prefix_stop=family['stop'], prefix_gaps=family['gaps'],
        prefix_obstacles=family['obstacles'], complete=complete,
        all_separately=bool(separate) or negative, separate_example=min(separate, default=None),
        jointly=JOINT in examples or negative, examples=examples,
        option_counts={k: counts[k] if complete else None for k in options},
        joint_count=counts[JOINT] if complete else None,
        classes=_classes(hits, weights, first, preferences) if complete else None,
        irreversible=losses,
        prefix_best_count=family['best_count'], prefix_best_score=family['best_score'],
        option_stop=future.stop, option_gaps=dict(future.audit.gaps),
        option_obstacles=dict(future.audit.obstacles),
        metrics=dict(prefix_edges=family['evaluated'], prefix_work=family['work'],
                     distinct_hits=len(hits), option_edges=future.audit.evaluated,
                     option_work=future.audit.work, states=len(future.memo), reuse=future.hits,
                     key_bytes=future.keys, edge_bytes=future.bytes))
    if index is not None:
        result['witness'], result['lost_at'] = _witness(q, family, index, hits, labels)
        result['final_states'] = _verify(q, options, horizon, settled, result['witness'])
    m.require(_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    return m.own(contract.seal(VERSION, result, 'report_id'), m.REPORT_BYTES)


def replay(request, saved, *, expected_id):
    report = m.own(saved, m.REPORT_BYTES)
    m.require(type(report) is dict and type(expected_id) is str and
              report.get('report_id') == expected_id, 'EXPECTED_REPORT_MISMATCH')
    result = compare(request, report.get('options'), report.get('horizon'),
                     settled=report.get('settled'), preferences=report.get('preferences'),
                     index=report.get('index'))
    m.require(contract.canonical(report) == contract.canonical(result), 'STALE_REPORT')
    return result


def add_lot(request, options, horizon, lot, *, settled=True, preferences=None):
    """One declared intervention. Recompute both worlds with identical questions."""
    q, lot = m.own(request), m.own(lot)
    options, preferences = m.own(options), m.own(preferences)
    before = compare(q, options, horizon, settled=settled, preferences=preferences)
    q['root']['pool'].append(lot)
    after = compare(q, options, horizon, settled=settled, preferences=preferences)
    return dict(before=before, after=after, change=lot,
                sufficient=(None if before['jointly'] is None or after['jointly'] is None
                            else before['jointly'] is False and after['jointly'] is True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', choices=('gate', 'delayed'))
    parser.add_argument('horizon', type=int)
    parser.add_argument('options', nargs='+')
    parser.add_argument('--index', type=int)
    parser.add_argument('--prefer', action='append')
    parser.add_argument('--unsettled', action='store_true')
    args = parser.parse_args()
    try:
        folder = Path(__file__).resolve().parents[2] / 'tests/fixtures/mechanical_families_v1'
        q = contract.read_json(folder / (args.fixture + '.json'), limit=m.REQUEST_BYTES)
        result = compare(q, args.options, args.horizon, index=args.index,
                         preferences=args.prefer, settled=not args.unsettled)
        sys.stdout.buffer.write(contract.canonical(result))
    except (OSError, ValueError) as exc:
        print(getattr(exc, 'code', 'INPUT_OR_BINDING_REFUSED'), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
