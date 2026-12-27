"""Private, conditional analysis. No file I/O, user code, admission or release activation."""
from collections import Counter
from research_knowledge import document
import json

from card_intelligence.state_mana import model as m
from card_rules_pilot import contract
from release_intelligence import dynamics, extraction, roster, search, retained, insights
from release_intelligence.population import Population, LOADED, pin, _affected

ENGINE = 'sha256:8431fe916426006874536e6ee9433de1b333c5183da57c79033de14e7c537026'


def _unique(pairs):
    result = dict(pairs)
    m.require(len(result) == len(pairs), 'DUPLICATE')
    return result


def _project(obs, expand):
    """Reconcile all siblings. Additional equivalences require complete line matches."""
    m.fields(obs, ('name', 'type', 'lines'), ('toughness',))
    name, lines = obs['name'], obs['lines']
    m.require(isinstance(name, str) and 0 < len(name) <= 96 and
              isinstance(lines, str) and len(lines) <= 2048, 'OBSERVATION')
    row = dict(layout='normal', type_line=obs['type'], oracle_text=lines,
               toughness=obs.get('toughness'))
    baseline = extraction.extract(row)
    adjusted = False
    if expand and baseline['status'] in ('unsupported','partial'):
        # Only translate exact unconditional costs and effects. Reject qualifiers,
        # counterexamples with additional conditions and unknown siblings.
        normalized = []
        for line in lines.split('\n'):
            if line == 'When this creature dies, investigate.':
                line = 'When this creature dies, create a Clue token.'
            if line == 'Whenever you sacrifice an artifact, investigate.':
                line = 'Whenever you sacrifice an artifact, create a Clue token.'
            if line.endswith(': Investigate.') and line.count(': ') == 1:
                line = line[:-len('Investigate.')] + 'Create a Clue token.'
            normalized.append(line)
        adjusted = True
        baseline = extraction.extract(dict(row, oracle_text='\n'.join(normalized)))
    if baseline['descriptor'] is None:
        return None, baseline['reason']
    return dict(baseline['normalized'], name=name, exclusions=['authored-slice'] + (['clue-only-no-investigate-listeners'] if adjusted else [])), None


def _spec(data):
    m.fields(data, (), ('notes','changes','unavailable','investigate'))
    notes = data.get('notes', [])
    m.require(type(notes) is list and len(notes) <= 5000 and
              type(data.get('investigate', True)) is bool, 'LIBRARY_LIMIT')
    rows, rejected = roster.rows(), {}
    changes = data.get('changes', [])
    m.require(type(changes) is list and len(changes)<=256 and
              all(type(x) is str and document._LABEL.fullmatch(x) for x in changes), 'RULES')
    from query.engine import normalize_name
    from research_knowledge import cards
    seen = {normalize_name(r['name']) for r in rows} | {normalize_name(k) for k in cards.descriptors()}
    for note in notes:
        result, reason = _project(note, data.get('investigate', True))
        key = normalize_name(note['name'])
        m.require(key and key not in seen, 'DUPLICATE')
        seen.add(key)
        if (result and 'clue-only-no-investigate-listeners' in result['exclusions']
                and _affected({'701'}, set(changes))):
            reason = 'investigate-rule-review'
        if reason:
            rejected[note['name']] = reason
        else:
            rows.append(result)
    return dict(rows=rows, changes=changes,
                unavailable=data.get('unavailable', []),
                release=pin(sorted(notes, key=lambda x:x['name']))), rejected


def _library(p, rejected):
    inventory = p.report()
    keys = ('descriptor', 'blocks', 'families', 'depends', 'exclusions', 'status')
    records = []
    for name in sorted(p._records):
        record = p.record(name)
        row = {k:record[k] for k in keys}
        if 'clue-only-no-investigate-listeners' in row['exclusions']:
            row['depends'] = sorted(set(row['depends']) | {'701'})
        records.append(dict(name=name, **row))
    return dict(inventory=inventory, cards=records, rejected=rejected,
                omissions=insights.priorities(p)[:12],
                gaps=Counter(rejected.values()), revision=inventory['revision'])


def _study(msg, p):
    query = msg['query']
    if msg['op'] == 'replay':
        report = search.replay(query, msg['report'], msg['report']['report_id'], population=p)
    else:
        report = search.compare(query, population=p)
    q, defs, start, _ = search._inputs(query, p)
    opening, gaps = dynamics.edges(start, defs)
    deps = [p._instance(o) for o in q['state']['objects']]
    for dep in deps:
        if 'clue-only-no-investigate-listeners' in report['exclusions'].get(dep['card'], []):
            dep['depends'] = sorted(set(dep['depends']) | {'701'})
    frames = {}
    witness = report['witness']
    if witness:
        finals = search.verify(query, witness, population=p)
        for label, steps in witness['routes'].items():
            cur = start
            frames[label] = []
            for action in witness['prefix'] + steps:
                cur, = [s for a, s in dynamics.edges(cur, defs)[0]
                        if contract.canonical(action) == contract.canonical(a)]
                frames[label].append(dict(action=action, state=cur))
            contract.exact(cur, finals[label])
    return dict(report=report, start=start, opening=[a for a, _ in opening],
                opening_gaps=gaps, dependencies=deps, frames=frames)


def _prices(msg, spec, data=None):
    from pathlib import Path
    from release_intelligence import evidence
    data = data or json.loads(Path(__file__).with_name('prices.json').read_bytes())
    if msg['op'] == 'prices':
        return data
    m.require(not _affected({'106','107','118','601','605','602'}, set(spec['changes']))
              and 'fixed-production' not in spec['unavailable'], 'NO_BINDING')
    kinds, pair = msg['kinds'], msg['pair']
    m.require(type(kinds) is str and 0 < len(kinds) <= 16 and
              all(k in 'WUBRGC' for k in kinds) and len(pair)==2 and
              len(set(pair)) == 2, 'INPUT')
    # Select by retained effect. Do not infer production from a Card name.
    (uid, fragment), = [(key,r['fragment']) for key,r in evidence.observations().items()
                        if r['fragment'].get('requires') == 'tap']
    m.require(uid not in pair, 'SOURCE_ALREADY_IN_PLAY')
    extra = evidence.evaluate(fragment, tap_available=True)
    offers = [evidence._prices(data['costs'][i][1]) for i in pair]
    m.require(all(offers) and len(offers[0])*len(offers[1]) <= 256, 'INPUT')
    start = [dict(id=f'lot{i}',kind=k,amount=1,after=-1,uses=[]) for i,k in enumerate(kinds)]
    funded = start+[dict(id='tap',kind=extra['kind'],amount=extra['amount'],after=-1,uses=[])]
    return dict(stock=start, source=data['source'], extra=extra,
                individual=[bool(evidence.fund(funded,x)) for x in offers],
                without=evidence.fund(start,*offers), with_tap=evidence.fund(funded,*offers),
                authority='COSTS_ONLY', snapshot=data['snapshot'])


def _opportunities(p):
    """Join procedures by cost/event roles. A lead is never itself a witness."""
    producers, returns, payoffs = [], [], []
    for name, item in p.descriptors().items():
        for a in item['abilities']:
            if (a['op']=='mana' and a.get('sacrifice') in ('creature','another')
                    and not set(a).intersection(('tap','cost','on','life','uses','loss'))
                    and type(a['amount']) is int and a['kinds']!='palette'):
                producers.append((name,a['amount']))
            if 'creature' in item['types'] and a.get('on')=='self_death':
                if a['op'] in ('undying','persist'):
                    returns.append(name)
                elif a['op'] in ('clue','treasure','food','token'):
                    payoffs.append(name)
    producers = sorted(set(producers))
    returns, payoffs = sorted(set(returns)), sorted(set(payoffs))
    if _affected({'111','704.5d'}, set(p.changes)):
        payoffs = []
    return dict(outlets=producers, returns=returns, payouts=payoffs,
                leads=sum(len(group) - int(producer in group)
                          for producer,_ in producers for group in (returns,payoffs)))


def _scan(p, offset):
    leads = _opportunities(p)
    m.require(type(offset) is int and 0<=offset<=leads['leads'], 'INPUT')
    from itertools import islice
    def candidates():
        for source, n in leads['outlets']:
            for group, label in [('returns','recursion'),('payouts','tokens')]:
                for name in leads[group]:
                    if source!=name:
                        yield source,n,name,label
    trials = []
    for source,n,name,label in islice(candidates(),offset,offset+4):
        goals = dict(mana=dict(settled=True,tests=[
            dict(field='pool',player='A',value=n*(2 if label=='recursion' else 1),compare='ge')]))
        if label=='tokens':
            goals['token'] = dict(settled=True,tests=[
                dict(field='tokens',player='A',value=1,compare='ge')])
        else:
            goals['mana']['steps'] = [dict(op='activate',object='p0',sacrifice='p1')]*2
        q = dict(state=dict(objects=[dict(id='p0',card=source), dict(id='p1',card=name)]),
                 goals=goals, depth=5, budget=512)
        r = search.compare(q,population=p)
        if r['witness']:
            search.verify(q,r['witness'],population=p)
        trials.append(dict(query=q, route=r['jointly'], complete=r['complete'],
                           reason=label, work=r['metrics']['work']))
    return dict(total=leads['leads'], offset=offset, trials=trials)


def _handle(msg):
    m.require(LOADED == ENGINE, 'ENGINE_VERSION')
    op = msg['op']
    spec, rejected = _spec(msg['library'])
    if op in ('prices','fund'):
        return _prices(msg,spec)
    if op == 'feedback':
        m.require(not (spec['changes'] or spec['unavailable']), 'NO_BINDING')
        return insights.feedback()
    if op == 'historical':
        pop, _ = retained.joined()
        # The seven-subject exercise also uses the entire cohort to choose
        # its unique roles. Check every contributing descriptor before use.
        for row in pop._records.values():
            m.require(not (_affected(row['depends'], set(spec['changes'])) or
                           set(row['families']).intersection(spec['unavailable'])), 'NO_BINDING')
        return retained.study()
    if op == 'revise':
        before, old_gaps = _spec(msg['previous'])
        prior = Population(**before)
        revised = prior.revise(**spec)
        m.require(revised.check() == Population(**spec).check(), 'REBUILD_DISAGREEMENT')
        delta = revised.delta(prior)
        delta.update(old_leads=_opportunities(prior)['leads'],
                     new_leads=_opportunities(revised)['leads'])
        return dict(_library(revised, rejected), delta=delta,
                    prior_abstentions=len(old_gaps))
    p = Population(**spec)
    if op == 'scan':
        return _scan(p,msg.get('offset',0))
    if op == 'inventory':
        return _library(p, rejected)
    m.require(op in ('compare','replay'), 'OPERATION')
    return _study(msg,p)


def call(raw):
    try:
        m.require(type(raw) is str and len(raw.encode()) <= 4 << 20, 'INPUT_LIMIT')
        result = _handle(json.loads(raw, object_pairs_hook=_unique))
        output = json.dumps(result, separators=(',', ':'), allow_nan=False)
        m.require(len(output) <= 12 << 20, 'OUTPUT_LIMIT')
        return output
    except m.Invalid as exc:
        return json.dumps(dict(error=exc.code))
    except Exception:
        return '{"error":"CHECK_INPUT_OR_VERSION"}'
