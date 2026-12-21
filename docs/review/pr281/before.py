import os,tempfile,time
from private_research import routes, cohorts as c
from factual_admission_fixture import Fixture,document,row
from owner_fixture import Authenticator,reopen
from contextlib import ExitStack
def repro():
    os.umask(0o077)
    gs=routes.catalog()
    get=lambda x:next(g for g in gs.values() if x in g['subjects'])
    q=dict(controlled=[get('port-utility'),get('tower-mana')],opposing=get('snow-wastes-mana'),priority=True,eligible=True,colorless_only=True,palette=None)
    a=routes.discover(q);print('missing',a['status'],a['count'],a['gaps'])
    print('completions',[routes.discover(dict(q,palette=[c for i,c in enumerate('WUBRG') if m>>i&1]))['count'] for m in range(32)])
    for n,batch in [(9,1),(201,25)]:
        with ExitStack() as st:
            def tmp():
                d=tempfile.TemporaryDirectory();st.enter_context(d);return d
            doc=document();del doc['data']['FJB']
            doc['data']['FJA']['cards']=[row(j,j,f'Vector {j}',j)for j in range(1,n+1)]
            f=Fixture(tmp().name,source_document=doc,baseline=False)
            a=f.assess()
            dest=tmp(); kw=dict(expected_assessment_id=a.report['assessment_id'],expires=int(time.time())+1800,batch_size=batch)
            p=c.plan(a,dest,**kw)
            print(n,p.scope['quotas'],p.scope['deferred_groups'],flush=True)
            if n==9:
                auth=Authenticator();gate=auth.gate(tmp());auth.enroll(gate)
                g=auth.approve(gate,p.scope);pin=None
                for child in p.scope['children']:
                    pin=c.commit(p,gate,g,expected_parent=pin,expected_manifest_id=child['manifest_id'])
                gate=reopen(gate,gate.checkpoint)
                print('entities',len(c.view(p,gate,g,expected_head=pin).entities))
                p2=c.plan(a,dest,**kw)
                g2=auth.approve(gate,p2.scope)
                try:c.commit(p2,gate,g2,expected_parent=None,expected_manifest_id=p2.scope['children'][0]['manifest_id'])
                except Exception as err: print('same destination',type(err).__name__)
            fresh=c.plan(a,tmp(),**kw)
            print('fresh repeats',p._groups==fresh._groups, p.scope['children']==fresh.scope['children'],flush=True)
if __name__=='__main__':repro()
