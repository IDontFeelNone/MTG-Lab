"""First-hit opportunity comparison over a release-bound, explicitly conditional slice."""
from copy import deepcopy
from card_intelligence.families import graph
from card_intelligence.state_mana import model as m
from card_rules_pilot import contract
from private_research import options
from research_knowledge import discovery as d, state
from . import dynamics
from .population import Population, LOADED, pin


def _goal(goal, ids, prefix=False):
    # Delegate the common language to the frozen V1 checker. V2 extends the
    # effect enum, one zone and one nonnegative player metric.
    check = deepcopy(goal)
    m.require(type(check) is dict, 'GOAL')
    for field in ('steps','tests'):
        m.require(type(check.get(field,[])) is list and
                  all(type(x) is dict for x in check.get(field,[])), 'GOAL')
    for step in check.get('steps',[]):
        if 'effect' in step:
            m.require(step.pop('effect') in dynamics.OP,'STEP_FILTER')
    for test in check.get('tests',[]):
        if test.get('field')=='milled':
            test['field']='drawn'
        if test.get('field')=='zone' and test.get('value')=='hand':
            test['value']='graveyard'
    d._spec(check, ids, prefix=prefix)


def _inputs(request, population):
    q = m.own(request)
    m.fields(q, ('state','goals','budget','depth'), ('checkpoint','prefer'))
    state.num(q['budget'],1,d.MAX_WORK)
    state.num(q['depth'],1,d.MAX_DEPTH)
    raw = q['state']
    m.require(type(raw) is dict and type(raw.get('objects')) is list and all(
        type(x) is dict and type(x.get('card')) is str for x in raw['objects']), 'OBJECTS')
    ids = tuple(o.get('id') for o in raw['objects'])
    goals = q['goals']
    m.require(type(goals) is dict and 1<=len(goals)<=4,'GOALS')
    for name,g in goals.items():
        m.check_value('id',name)
        _goal(g,ids)
    _goal(q.get('checkpoint',{}),ids,True)
    state.unique(q.get('prefer',[]),goals)
    catalog = population.select(raw['objects'], goals=(*goals.values(), q.get('checkpoint',{})))
    start = dynamics.initial(raw,catalog)
    return q,catalog,start,pin(dict(query=q,population=population._revision, order=list(goals)))


class _Study(d._Graph):
    def advance(self, s):
        rows, gaps = dynamics.edges(s,self.catalog)
        self.gaps.update(gaps)
        for action,after in rows:
            if self.stop:
                return
            if self.work >= self.q['budget']:
                self.stop = 'SEARCH_BUDGET'
                return
            self.work += 1
            self.size += len(contract.canonical(action))+len(contract.canonical(after))
            if self.size>d.MAX_BYTES:
                self.stop = 'STORAGE_BUDGET'
                return
            yield action,after


def verify(request, witness, *, population=None):
    """Reconstruct each claimed alternative separately from the exact prefix."""
    p = Population() if population is None else population
    q,defs,start,identity = _inputs(request,p)
    return _verify(q,defs,start,identity,witness)


def _verify(q,defs,start,identity,witness):
    proof = m.own(witness,m.REPORT_BYTES)
    m.fields(proof,('request_id','prefix','routes'))
    m.require(proof['request_id']==identity,'STALE')
    prefix, routes = proof['prefix'],proof['routes']
    m.require(type(prefix) is list and len(prefix)<=q['depth'] and type(routes) is dict
              and routes and routes.keys()<=set(q['goals'])|{d.JOINT},'ROUTES')

    def follow(cur, step):
        matches = [after for action,after in dynamics.edges(cur,defs)[0]
                   if contract.canonical(action)==contract.canonical(step)]
        m.require(len(matches)==1,'EDGE')
        return matches[0]

    check = q.get('checkpoint',{})
    cur, index = start,0
    for step in prefix:
        m.require(d._holds(check,index,cur,defs) is False,'FIRST_HIT')
        cur = follow(cur,step)
        index = d._advance(check,index,step)
    m.require(d._holds(check,index,cur,defs) is True,'CHECKPOINT')
    finals = {}
    for label,path in routes.items():
        m.require(type(path) is list and len(prefix)+len(path)<=q['depth'],'DEPTH')
        after = cur
        for step in path:
            after = follow(after,step)
        for name,goal in q['goals'].items():
            if label in (name,d.JOINT):
                offset = 0
                for step in path:
                    offset = d._advance(goal,offset,step)
                m.require(d._holds(goal,offset,after,defs) is True,'GOAL_NOT_MET')
        finals[label] = after
    return finals


def compare(request, *, population=None, index=None):
    p = Population() if population is None else population
    q, catalog, start, identity = _inputs(request,p)
    model = _Study(q,catalog)
    model.visit(start)
    nodes,hits = model.nodes,model.hits
    complete = not model.stop and not model.gaps
    found = nodes[0]['found']
    order,weights,first = options._multiplicity(nodes)
    counts,examples = {},{}
    for k in [*q['goals'],d.JOINT]:
        eligible = [i for i,h in hits.items() if k in h]
        counts[k] = sum(weights[i] for i in eligible) if complete else None
        if eligible:
            examples[k] = min(first[i] for i in eligible)
    separate = any(q['goals'].keys()<=h.keys() for h in hits.values())
    if index is None:
        index = examples.get(d.JOINT,min(examples.values(),default=None))
    witness = finals = None
    if index is not None:
        path = graph.select(dict(nodes=nodes,found=found,prefix=[]),index)
        hit = 0
        for step in path:
            hit, = [j for row,j in nodes[hit]['edges'] if row==step]
        if hits[hit]:
            witness = dict(prefix=path, request_id=identity,
                           routes={k:list(v) for k,v in hits[hit].items()})
            finals = _verify(q,catalog,start,identity,witness)
    premises = {name:p.record(name)['exclusions'] for name in sorted(catalog)
                if name not in dynamics.TOKENS}
    result = dict(implementation=LOADED, request_id=identity, revision=p.check(),
                  authority='CONDITIONAL_ANALYSIS_ONLY', exclusions=premises,
                  complete=complete, gaps=dict(model.gaps), stop=model.stop,
                  prefix_found=found, prefix_count=found if complete else None,
                  counts=counts, examples=examples, index=index, final=finals, witness=witness,
                  jointly=True if d.JOINT in examples else False if complete else None,
                  separately=True if separate else False if complete else None,
                  classes=options._classes(hits,weights,first,q.get('prefer')) if complete else None,
                  irreversible=options._losses(nodes,order,weights,first,hits)[0] if complete else None,
                  metrics=dict(work=model.work,states=len(model.memo),bytes=model.size,reused=model.reuse))
    return m.own(contract.seal('release-comparison-v1',result,'report_id'),m.REPORT_BYTES)


def replay(request, report, expected_id, *, population=None):
    m.require(type(report) is dict and type(expected_id) is str and
              report.get('report_id')==expected_id,'REPORT_ID')
    fresh = compare(request,population=population,index=report.get('index'))
    contract.exact(fresh,report)
    return fresh
