"""Layered decision graph. Exact suffix sharing, bounded counting and path selection."""
from collections import Counter

from card_rules_pilot import contract
from ..state_mana import model as m
from ..transitions import engine, search, state
from .domain import MAX_HORIZON, Question, score

MAX_COUNT = (1 << 63) - 1
MAX_GRAPH_BYTES = 384 * 1024


def key(s, depth, index):
    # V1 treats the inventory as lots keyed by ID. Payment splits read sorted
    # eligible rows. Spend emits one simultaneous group with a common view and
    # listener priority. Even same-listener copies are distinguished by ordinal.
    # Sorting ONLY for lookup is sound when each simultaneous spend has at
    # most one lot (in particular, single-unit demands). Otherwise preserve
    # storage order as well, since a cause ordinal could identify another lot.
    return contract.canonical([depth, index, s])


def unordered_inventory(q):
    """Sufficient syntactic proof that at most one row fires per spend."""
    for a in q.base.actions.values():
        if 'surcharge' in a:
            return False
        if a['kind'] == 'produce':
            if a['definition']['cost'] != '{T}':
                return False
        else:
            tokens = (q.base.objects[a['object']].get('mana_cost') if a['kind'] == 'cast'
                      else a.get('cost', []))
            if type(tokens) is not list or len(tokens) > 1 or any(
                    t not in ('{0}', '{1}', *('{' + k + '}' for k in m.KINDS)) for t in tokens):
                return False
    return True


def lower_bound(q, s, index):
    """Each edge advances at most one checkpoint, and commits at most one
    action outside the payment exception. An inserted producer can share that
    edge. Ignore all additional costs, ordering and missing prerequisites.
    """
    needed = {}
    for d in q.domains[index:]:
        for action in d.obj['required']:
            needed[action] = max(1, needed.get(action, 0))
        for action, n in d.obj.get('times', {}).items():
            needed[action] = max(n, needed.get(action, 0))
    direct = inserted = 0
    for action, count in needed.items():
        remaining = max(0, count - s['counts'].get(action, 0))
        if action in q.base.timing:
            inserted += remaining
        else:
            direct += remaining
    return max(len(q.domains) - index, direct, inserted)


class Builder:
    def __init__(self, q, optimize):
        self.q = q
        self.optimize = optimize
        self.sort_lots = optimize and unordered_inventory(q)
        self.run = search.Run()
        self.memo = {}
        self.nodes = []
        self.mandatory = {}
        self.minimum = {}
        self.bytes = self.hits = self.key_bytes = 0
        self.cuts = []

    def charge(self, amount):
        if self.bytes + amount > MAX_GRAPH_BYTES:
            raise search.Stop('GRAPH_STORAGE_LIMIT')
        self.bytes += amount

    def visit(self, s, index, depth):
        q, run = self.q, self.run
        run.tick()
        normalized = dict(s, pool=sorted(s['pool'], key=lambda r: r['id'])) if self.sort_lots else s
        material = key(normalized, depth, index)
        if self.optimize and material in self.memo:
            self.hits += 1
            return self.memo[material]
        self.charge(272)
        number = len(self.nodes)
        if self.optimize:
            self.key_bytes += len(material)
            if self.key_bytes > 16 * 1024 * 1024:
                raise search.Stop('STATE_STORAGE_LIMIT')
            self.memo[material] = number
        hit = index == len(q.domains)
        node = dict(state_id=state.digest(normalized), depth=depth, stage=index, edges=[],
                    hit=hit, best_score=None)
        self.nodes.append(node)
        if hit:
            node['best_score'] = score(q, s, depth)
            self.mandatory[number] = set(s['counts'])
            left = {lot['id']: lot['amount'] for lot in s['pool']}
            self.minimum[number] = {lot['id']: lot['amount'] - left[lot['id']]
                                    for lot in q.origin['pool']}
        elif s['terminal']:
            run.fail('TERMINAL')
        elif depth == q.limit:
            run.fail('DECLARED_DEPTH')
        elif self.optimize and (bound := lower_bound(q, s, index)) > q.limit - depth:
            self.cuts.append(dict(node=number, rule='MINIMUM_STEPS', minimum=bound,
                                  remaining=q.limit-depth))
        else:
            for decision, after, tx in engine.edges(q.domains[index], s, depth+1, run):
                if run.evaluated >= q.base.obj['budget']:
                    raise search.Stop('SEARCH_BUDGET')
                run.evaluated += 1
                with run.guard():
                    nxt = q.advance(index, s, decision, after, tx.events)
                    self.charge(len(contract.canonical(decision)) + 12)
                    # Attach before descent so earlier siblings in a partially
                    # visited subtree survive a global stop.
                    dest = len(self.nodes)
                    node['edges'].append([decision, dest])
                    try:
                        node['edges'][-1][1] = self.visit(after, nxt, depth+1)
                    finally:
                        if dest == len(self.nodes) and node['edges'][-1][1] == dest:
                            node['edges'].pop()
        return number

    def finish(self, stop):
        run = self.run
        hist = {}
        for i in sorted(range(len(self.nodes)), key=lambda k: -self.nodes[k]['depth']):
            node = self.nodes[i]
            counts = Counter()
            best = int(node['hit'])
            if best:
                counts[node['depth']] = 1
            for _, pos in node['edges']:
                if not hist[pos]:
                    continue
                counts.update(hist[pos])
                child = self.nodes[pos]
                if i in self.mandatory:
                    self.mandatory[i].intersection_update(self.mandatory[pos])
                    for lot, amount in self.minimum[pos].items():
                        self.minimum[i][lot] = min(self.minimum[i][lot], amount)
                else:
                    self.mandatory[i] = self.mandatory[pos].copy()
                    self.minimum[i] = self.minimum[pos].copy()
                if node['best_score'] is None or child['best_score'] < node['best_score']:
                    node['best_score'], best = child['best_score'], 0
                if node['best_score'] == child['best_score']:
                    best += child['best_count']
            total = sum(counts.values())
            if total > MAX_COUNT:
                stop = stop or 'COUNT_LIMIT'
            node.update(found=min(total, MAX_COUNT), best_count=min(best, MAX_COUNT))
            hist[i] = counts
        complete = not run.gaps and stop is None
        for node in self.nodes:
            node['count'] = node['found'] if complete else None
            if not complete:
                node.update(best_score=None, best_count=None)
        first = self.nodes[0]
        if first['found']:
            status = 'FEASIBLE'
        elif complete:
            status = 'INFEASIBLE'
        elif stop:
            status = 'INCOMPLETE'
        else:
            status = next(k for k in ('REFUSED', 'UNSUPPORTED', 'UNRESOLVED') if k in run.gaps)
        return dict(status=status, complete=complete, stop=stop, input_id=self.q.id,
                    optimize=self.optimize, sorted_inventory=self.sort_lots,
                    work=run.work, evaluated=run.evaluated, hits=self.hits, key_bytes=self.key_bytes,
                    gaps=dict(run.gaps), obstacles=dict(run.obstacles), cuts=self.cuts,
                    nodes=self.nodes, prefix=self.q.prefix, found=first['found'],
                    count=first['count'], best_score=first['best_score'],
                    best_count=first['best_count'],
                    minimum_spent=self.minimum.get(0) if complete else None,
                    mandatory=sorted(self.mandatory[0]) if complete and first['found'] else None,
                    depths={str(k): v for k, v in hist[0].items()} if complete else None)

    def build(self):
        q, run = self.q, self.run
        stop = None
        try:
            if not search.reserved(q.base, q.start):
                run.fail('INITIAL_RESERVE')
            elif self.optimize and not q.explicit and (cut := search.exclusion(q.base, q.start)):
                # This is the original one-question fixed supply proof. It
                # cannot certify a staged goal or an altered starting state.
                self.cuts.append(dict(cut, node=0))
            else:
                with run.guard():
                    self.visit(q.start, q.initial_index(), len(q.prefix))
        except search.Stop as exc:
            stop = str(exc)
        if not self.nodes:
            self.nodes.append(dict(state_id=state.digest(q.start), depth=len(q.prefix),
                                   stage=0, edges=[], hit=False, best_score=None))
        return self.finish(stop)


def compute(request, optimize=True):
    m.require(type(optimize) is bool, 'INVALID_SEARCH_MODE')
    return Builder(Question(request), optimize).build()


def select(result, index, best=False):
    """Unrank a path in a freshly generated (or independently replayed) graph."""
    m.require(type(best) is bool and (not best or result['complete']), 'UNCERTIFIED_BEST')
    field = 'best_count' if best else 'found'
    m.require(type(index) is int and 0 <= index < result[field], 'INVALID_INDEX')
    path = list(result['prefix'])
    node = result['nodes'][0]
    for _ in range(MAX_HORIZON + 1):
        if node['hit']:
            return path
        for decision, pos in node['edges']:
            child = result['nodes'][pos]
            if best and child['best_score'] != node['best_score']:
                continue
            if index < child[field]:
                m.require(child['depth'] == node['depth'] + 1, 'INCONSISTENT_INDEX')
                path.append(decision)
                node = child
                break
            index -= child[field]
        else:
            raise m.Invalid('INCONSISTENT_INDEX')
    raise m.Invalid('INCONSISTENT_INDEX')
