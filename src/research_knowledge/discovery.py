"""First-hit families with shared continuations over declared mechanical projections."""
from collections import Counter
from pathlib import Path
from hashlib import sha256

from card_intelligence.families import graph
from card_intelligence.state_mana import model as m
from card_rules_pilot import contract
from private_research import options, lands
from . import cards, engine, state

VERSION = 'interaction-research-v1'
MAX_DEPTH = graph.MAX_HORIZON
MAX_BYTES = 24 * 1024**2
MAX_WORK = 12000
JOINT = options.JOINT


def implementation():
    files = {}
    for p in sorted(Path(__file__).parent.glob('*.py')):
        m.require(not p.is_symlink() and p.stat().st_size <= 131072, 'IMPLEMENTATION')
        files[p.name] = sha256(p.read_bytes()).hexdigest()
    return contract.identity(VERSION, dict(files=files, predecessor=options._identity(),
                                          land=lands.implementation_identity(),
                                          routes=sha256(Path(cards.routes.__file__).read_bytes()).hexdigest()), 'id')


_LOADED = implementation()


def _spec(goal, ids, *, prefix=False):
    m.fields(goal, (), ('steps', 'tests', 'settled'))
    m.require(type(goal.get('settled', False)) is bool, 'SETTLED')
    steps, tests = goal.get('steps', []), goal.get('tests', [])
    m.require(type(steps) is list and type(tests) is list and
              len(steps) <= MAX_DEPTH and len(tests) <= 12 and
              (prefix or steps or tests), 'GOAL')
    for row in steps:
        m.fields(row, ('op',), ('player', 'effect', 'object', 'target', 'sacrifice',
                                'ability', 'kind', 'outcome'))
        m.require(row['op'] in ('activate', 'pass', 'resolve', 'spend', 'expire'), 'STEP')
        for field, domain in [('player', state.PLAYERS), ('effect', state.OP),
                              ('kind', m.KINDS), ('object', ids), ('target', ids+state.PLAYERS),
                              ('sacrifice', ids), ('outcome', ('resolved','failed_target','stale_source'))]:
            m.require(field not in row or row[field] in domain, 'STEP_FILTER')
        if 'ability' in row:
            state.num(row['ability'], 0, 7)
    for test in tests:
        m.fields(test, ('field', 'value'), ('object', 'player', 'kind', 'compare'))
        field = test['field']
        if field in ('zone', 'tapped', 'generation', 'counters', 'damage'):
            extra = {'object'}
            m.require(test.get('object') in ids, 'MISSING_SUBJECT')
        elif field in ('life', 'drawn', 'library', 'scry', 'pool', 'tokens', 'creatures'):
            extra = {'player'}
            m.require(test.get('player') in state.PLAYERS, 'PLAYER')
            if 'kind' in test:
                m.require(field == 'pool' and test['kind'] in m.KINDS, 'KIND')
                extra.add('kind')
        else:
            raise m.Invalid('UNSUPPORTED_MEASURE')
        m.require(set(test) - {'value','field','compare'} == extra, 'MEASURE')
        value = test['value']
        op = test.get('compare', 'eq')
        if field == 'zone':
            m.require(op == 'eq' and value in ('battlefield','graveyard','ceased'), 'ZONE')
        elif field == 'tapped':
            m.require(op == 'eq' and type(value) is bool, 'TAP_STATUS')
        else:
            state.num(value, -m.MAX_QUANTITY if field in ('life','counters') else 0, 6000000)
            m.require(op in ('eq','ge','le'), 'COMPARISON')


def _advance(goal, i, action):
    steps = goal.get('steps', [])
    if i < len(steps) and all(action.get(k) == v for k,v in steps[i].items()):
        return i+1
    return i


def _holds(goal, i, s, catalog):
    if i != len(goal.get('steps', [])) or goal.get('settled') and s['stack']:
        return False
    unknown = False
    for t in goal.get('tests', []):
        k, who = t['field'], t.get('player')
        if 'object' in t:
            x = state.get(s,t['object'])[k]
        elif k == 'pool':
            x = sum(l['amount'] for l in s['pool'] if l['player']==who
                    and ('kind' not in t or t['kind']==l['kind']))
        elif k in ('tokens','creatures'):
            x = sum(1 for o in state.battlefield(s) if o['controller']==who and
                    (o['token'] if k=='tokens' else 'creature' in state.card(catalog,o)['types']))
        else:
            x = s[k][who]
        if x is None:
            unknown = True
            continue
        y = t['value']
        if not {'ge': x>=y, 'le': x<=y, 'eq': x==y}[t.get('compare','eq')]:
            return False
    return None if unknown else True


def _inputs(request):
    q = m.own(request)
    m.fields(q, ('state','goals','depth','budget'), ('checkpoint','prefer','invalidate'))
    state.num(q['depth'], 1, MAX_DEPTH)
    state.num(q['budget'], 1, MAX_WORK)
    defs = cards.descriptors()
    start = engine.initial(q['state'],defs)
    goals = q['goals']
    m.require(type(goals) is dict and 1 <= len(goals) <= 4, 'GOALS')
    ids = tuple(o['id'] for o in start['objects'])
    for name,g in goals.items():
        m.check_value('id', name)
        _spec(g,ids)
    _spec(q.get('checkpoint',{}),ids,prefix=True)
    state.unique(q.get('prefer',[]), goals)
    invalid = q.get('invalidate',[])
    m.require(type(invalid) is list and len(invalid)<=64, 'INVALIDATION')
    families = cards.families()
    state.unique(invalid, set().union(*families.values()))
    selected = sorted({o['card'] for o in start['objects']} - state.TOKENS.keys())
    # Include implicit generated objects even when no Treasure is present yet.
    # Do not let a change to a payment dependency leak via token production.
    reach = {o['card'] for o in start['objects']}
    if any(a['op'] == 'treasure' for n in selected for a in defs[n]['abilities']):
        reach.add('#treasure')
    for token in reach & state.TOKENS.keys():
        families[token] = [cards._family(a) for a in state.TOKENS[token]['abilities']]
    blocked = [name for name in reach if set(invalid).intersection(families[name])]
    m.require(not blocked, 'DEPENDENCY_REVIEW_REQUIRED')
    return q,start,defs,selected


class _Graph:
    """Exact future-readable state, remaining depth and event-monitor positions.

    Edges are kept even when they converge. An identical state at another
    depth or with a different monitor position is never interchangeable.
    """
    def __init__(self, q, catalog):
        self.q = q
        self.catalog = catalog
        self.nodes = []
        self.memo = {}
        self.hits = {}
        self.work = self.size = self.reuse = 0
        self.palette_proof = None
        self.stop = None
        self.gaps = Counter()

    def check_palette(self, start):
        """A missing palette can enable choices, never disable existing edges.

        Compare against the maximal supergraph within the SAME global budgets.
        Our tests cannot inspect a palette. Every known first hit injects into
        the supergraph and retains all positive labels. Equal path and label
        counts therefore prove equal opportunities for every completion.
        Never publish a path obtained only under the maximal assumption.
        """
        if self.stop or set(self.gaps) != {'NEED_PALETTE'}:
            return
        upper = _Graph(self.q, self.catalog)
        upper.work, upper.size = self.work, self.size
        palette = {p: list(m.COLORS) if kinds is None else kinds
                   for p, kinds in start['palette'].items()}
        upper.visit(dict(start, palette=palette))
        self.work, self.size = upper.work, upper.size
        if upper.stop:
            self.stop = upper.stop
            return

        def totals(g):
            _, weights, _ = options._multiplicity(g.nodes)
            return (g.nodes[0]['found'], [sum(weights[i] for i,h in g.hits.items() if k in h)
                                        for k in (*self.q['goals'], JOINT)])

        if not upper.gaps and totals(self) == totals(upper):
            self.palette_proof = 'EQUAL_MONOTONE_EXTREMES'
            self.gaps.clear()

    def advance(self, s):
        rows, gaps = engine.edges(s,self.catalog)
        self.gaps.update(gaps)
        for action, after in rows:
            if self.stop:
                break
            if self.work >= self.q['budget']:
                self.stop = 'SEARCH_BUDGET'
                break
            self.work += 1
            self.size += len(contract.canonical(action))+len(contract.canonical(after))
            if self.size > MAX_BYTES:
                self.stop = 'STORAGE_BUDGET'
                break
            yield action,after

    def visit(self, s, depth=0, progress=0, future=False):
        key = (future, depth, progress, contract.canonical(s))
        if key in self.memo:
            self.reuse += 1
            return self.memo[key]
        if future:
            answers = self.memo[key] = {}
            goals = self.q['goals']
            for i,(name,g) in enumerate(goals.items()):
                truth = _holds(g,progress[i],s,self.catalog)
                if truth is None:
                    self.gaps['GOAL_UNKNOWN'] += 1
                elif truth:
                    answers[name] = ()
            if len(answers)==len(goals):
                answers[JOINT] = ()
                return answers
            if depth < self.q['depth']:
                for row,after in self.advance(s):
                    indices = tuple(_advance(g,i,row) for g,i in zip(goals.values(),progress))
                    suffix = self.visit(after,depth+1,indices,True)
                    for name,path in suffix.items():
                        answers.setdefault(name, (row,)+path)
                    if len(answers)==len(goals)+1:
                        break  # all existential queries already proved for this suffix
            return answers
        number = self.memo[key] = len(self.nodes)
        node = dict(depth=depth, edges=[], found=0, hit=False)
        self.nodes.append(node)
        prefix = self.q.get('checkpoint',{})
        match = _holds(prefix,progress,s,self.catalog)
        if match:
            node.update(found=1,hit=True)
            self.hits[number] = self.visit(s,depth,(0,)*len(self.q['goals']),True)
        elif match is None:
            self.gaps['CHECKPOINT_UNKNOWN'] += 1
        elif depth < self.q['depth']:
            for row,after in self.advance(s):
                j = self.visit(after,depth+1,_advance(prefix,progress,row))
                child = self.nodes[j]
                if node['found']+child['found']>graph.MAX_COUNT:
                    self.stop = 'COUNT_LIMIT'
                    break
                node['edges'].append((row,j))
                node['found'] += child['found']
        return number


def verify(request, witness):
    """Reconstruct positive paths without the discovery graph or a supplied state."""
    q,start,catalog,selected = _inputs(request)
    if cards.HISTORICAL.keys() & set(selected):
        cards.inventory()  # re-open the pinned historical decision and sibling joins
    witness = m.own(witness,m.REPORT_BYTES)
    m.fields(witness, ('prefix','routes','request_id','implementation'))
    m.require(witness['request_id']==contract.identity(VERSION,q,'_unused') and
              witness['implementation']==_LOADED==implementation(), 'STALE_WITNESS')
    prefix = witness['prefix']
    routes = witness['routes']
    m.require(type(prefix) is list and len(prefix)<=q['depth'] and type(routes) is dict
              and bool(routes) and routes.keys()<=set(q['goals'])|{JOINT}, 'INVALID_WITNESS')

    def follow(s, action):
        rows,_ = engine.edges(s,catalog)
        matches = [nxt for row,nxt in rows if contract.canonical(row)==contract.canonical(action)]
        m.require(len(matches)==1, 'INVALID_EDGE')
        return matches[0]

    check = q.get('checkpoint',{})
    cur, i = start,0
    for row in prefix:
        m.require(_holds(check,i,cur,catalog) is False,'NOT_FIRST_HIT')
        cur = follow(cur,row)
        i = _advance(check,i,row)
    m.require(_holds(check,i,cur,catalog) is True, 'INVALID_PREFIX')
    finals = {}
    for label,steps in routes.items():
        m.require(type(steps) is list and len(prefix)+len(steps)<=q['depth'], 'DEPTH')
        after = cur
        for row in steps:
            after = follow(after,row)
        for name,g in q['goals'].items():
            if label in (name,JOINT):
                i = 0
                for row in steps:
                    i = _advance(g,i,row)
                m.require(_holds(g,i,after,catalog) is True,'UNSATISFIED')
        finals[label] = after
    return finals


def compare(request, *, index=None):
    """Return exact bounded counts only on complete coverage. Keep partial positives."""
    m.require(implementation()==_LOADED, 'IMPLEMENTATION_MISMATCH')
    q,start,catalog,selected = _inputs(request)
    model = _Graph(q,catalog)
    model.visit(start)
    model.check_palette(start)
    nodes, hits = model.nodes,model.hits
    found = nodes[0]['found']
    complete = not model.gaps and not model.stop
    order,weights,first = options._multiplicity(nodes)
    labels = [*q['goals'],JOINT]
    examples = {label:min(first[i] for i in hits if label in hits[i])
                for label in labels if any(label in h for h in hits.values())}
    counts = {k:sum(weights[i] for i,h in hits.items() if k in h) if complete else None
              for k in labels}
    separate = [first[i] for i,h in hits.items() if set(q['goals'])<=h.keys()]
    losses = options._losses(nodes,order,weights,first,hits)[0] if complete else None
    chosen = index
    witness = finals = None
    if chosen is None:
        chosen = examples.get(JOINT,min(examples.values(), default=None))
    if chosen is not None:
        path = graph.select(dict(nodes=nodes,found=found,prefix=[]),chosen)
        i = 0
        for step in path:
            i, = [j for row,j in nodes[i]['edges'] if row==step]
        if hits[i]:
            witness = dict(prefix=path,request_id=contract.identity(VERSION,q,'_unused'),
                           implementation=_LOADED,routes={k:list(v) for k,v in hits[i].items()})
            finals = verify(q,witness)
    inventory = cards.inventory() if set(selected)&cards.HISTORICAL.keys() else {}
    m.require(implementation()==_LOADED, 'IMPLEMENTATION_MISMATCH')
    result = dict(version=VERSION, implementation=_LOADED,
                  request_id=contract.identity(VERSION,q,'_unused'),
                  authority='CONDITIONAL_PROJECTION_ONLY', current_source=False, gameplay=False,
                  historical={n:inventory[n]['historical'] for n in selected if n in inventory},
                  hypotheses=[n for n in selected if n not in cards.HISTORICAL],
                  bindings={n:sha256(contract.canonical(catalog[n])).hexdigest() for n in selected},
                  palette_proof=model.palette_proof, prefix_found=found, prefix_count=found if complete else None,
                  complete=complete, gaps=dict(model.gaps), stop=model.stop,
                  counts=counts, examples=examples, index=chosen,
                  jointly=True if JOINT in examples else False if complete else None,
                  separately=True if separate else False if complete else None,
                  classes=options._classes(hits,weights,first,q.get('prefer')) if complete else None,
                  irreversible=losses, witness=witness, final=finals,
                  metrics=dict(work=model.work, bytes=model.size, reused=model.reuse,
                               states=len(model.memo)))
    return m.own(contract.seal(VERSION,result,'report_id'),m.REPORT_BYTES)


def replay(request, report, *, expected_id):
    m.require(type(expected_id) is str and type(report) is dict
              and expected_id==report.get('report_id'), 'REPORT_ID')
    fresh = compare(request,index=report.get('index'))
    contract.exact(fresh,report)
    return fresh
