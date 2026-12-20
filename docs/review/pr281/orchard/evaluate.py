from pathlib import Path
from copy import deepcopy
from private_research import lands,procedure
import json,time,hashlib,subprocess
root=Path(__file__).parent
assert hashlib.sha256((root/'SHA256SUMS').read_bytes()).hexdigest()=='ed02c9231d07179e3ec8c442ea1daf9dfe76cd210ae6a356d006dcadbd3a2644'
for row in (root/'SHA256SUMS').read_text().splitlines():
    digest,path=row.split()
    assert hashlib.sha256((root/path).read_bytes()).hexdigest()==digest
for f in ('lands','procedure','lands_data','scope','options','__init__'):
    path='src/private_research/'+f+'.py'
    assert Path(path).read_bytes()==subprocess.check_output(['git','show','3800f4416dbb33a411696187c8303a5c2bfa1c4a:'+path])
seal=json.loads((root/'challenge.json').read_bytes())
base=seal['premises']
def translate(name):
    objs=deepcopy(base['objects'])
    byid={o['id']:o for o in objs}
    for o in objs:o.pop('role',None)
    if name=='ownership':byid['bridge']['owner']='A'
    if name=='exchange':byid['bridge']['controller']='B'
    if name=='zone':byid['clay']['zone']='graveyard'
    if name=='last':
        for k in ('clay','bridge','peat'):byid[k]['subtypes']=['Mountain']
    if name=='dry':
        for o in objs:
            if o.get('controller')=='A' and o['zone']=='battlefield' and 'Swamp' in o['subtypes']:o['subtypes'].remove('Swamp')
    if name=='opaque':del byid['clay']['subtypes']
    if name=='excluded_unknown':del byid['fern']['subtypes']
    pool=deepcopy(base['initial_lots'])
    if name=='underfunded':pool.pop()
    steps=['produce:plain','activate:plain']
    resolve=['pass:A','pass:B','resolve']
    if name=='removed':steps+=['invalidate']+resolve
    elif name=='response':steps+=['pass:A','respond:B','pass:B','pass:A','resolve']+resolve
    else:steps+=resolve*2
    assert len(steps)<=32
    kwargs=dict(steps=steps,population_state={'objects':objs},target='beacon',funding='coffers-mana',target_subject='city-mana',
                response_choice='U' if name=='response' else None,pool=pool,
                allocation=None if name=='underfunded' else {'icicle':1,'stone':1})
    if name=='unauthorized':kwargs['real_execution']=True
    return kwargs
def amount(s):return sum(x['amount'] for x in s['pool'])
def check(name,r):
    scope=r['historical']
    a=r['life_bound']
    assert scope['authority']=='NO_GAMEPLAY_OR_CARD_ADMISSION'
    assert a['legal_activation']=='NOT_ESTABLISHED' and a['real_execution']=='BLOCKED'
    t=a['trace'];s=a['state']
    assert not s['stack']
    if name in ('underfunded','opaque'):
        assert a['status']==('UNRESOLVED' if name=='opaque' else 'REFUSED')
        assert len(t)==1 and t[0]['before']==t[0]['after'] and not t[0]['events'] and not s['tapped']
        assert amount(s)==(2 if name=='opaque' else 1)
        return
    gross={'dry':0,'last':1,'exchange':3,'zone':3}.get(name,4)
    assert amount(t[0]['state'])==gross and t[0]['state']['tapped']==['plain']
    assert {x['lot']:x['amount'] for x in t[0]['checks']['funding']}=={'icicle':1,'stone':1}
    assert amount(s)==max(0,gross-1)
    if name=='dry':
        assert len(t)==2 and a['status']=='REFUSED' and t[1]['before']==t[1]['after'] and not t[1]['events']
        assert s['tapped']==['plain']
        return
    payment=t[1]['checks']['payment']
    assert (payment['lot'],payment['kind'],payment['amount'])==('plain','B',1)
    assert a['status']=='SATISFIED'
    assert t[1]['state']['tapped']==['dual','plain'] and t[1]['state']['stack'][0]['kind']=='tap'
    assert s['life']==20 and s['opponent_life']==(11 if name=='removed' else 10)
    taps=[e for row in t for e in row['events'] if e['type']=='tap' and e['object']=='beacon']
    if name=='removed':
        assert not taps and s['resolved']=='TARGET_LOST'
        return
    assert len(taps)==1
    b=3 if name=='response' else 4
    at=t[b]['state']
    assert at['opponent_life']==11 and at['stack'][-1]['cause']==taps[0]['id']
    assert at['stack'][-1]['kind']=='trigger' and at['stack'][-1]['player']=='B'
    assert t[b+3]['state']['opponent_life']==10
    if name=='response':
        assert s['opponent_mana']==1 and s['opponent_lots'][0]['kind']=='U' and s['resolved']=='ALREADY_TAPPED'
    else:
        assert s['opponent_mana']==0 and s['resolved']=='TAPPED'
started=time.monotonic()
for case in seal['cases']:
    name=case['id']
    inputs=translate(name)
    r={'inputs':inputs}
    try:
        try:
            history=lands.utility_path(**inputs)
        except TypeError as err:
            if name!='unauthorized' or 'real_execution' not in str(err):raise
            r.update(refusal=str(err),result='PASS')
        else:
            assert name!='unauthorized'
            r.update(historical=history)
            lands.replay('utility_path',inputs,history,expected_id=history['id'])
            fresh=procedure.evaluate(dict(history['premises'],life=20,opponent_life=11))
            r.update(life_bound=fresh)
            procedure.replay(fresh['request'],fresh,expected_id=fresh['id'])
            check(name,r)
            r.update(result='PASS')
    except Exception as error:
        import traceback
        r.update(result='DISCREPANCY',reason=traceback.format_exc())
    p=root/(name+'.json')
    with p.open('x') as f:json.dump(r,f,sort_keys=True)
    print(name,r['result'],r.get('reason',''))
duration=time.monotonic()-started
print('duration',duration)
assert duration<60
