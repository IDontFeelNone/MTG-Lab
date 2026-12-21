from private_research import options as o,lands
import json, os,time,traceback,copy
from pathlib import Path
b=Path(os.environ['b'])
ex=json.loads((b/'expected.json').read_text())
def run(case,f):
 t=time.monotonic()
 try:
  val=f()
  print(case,'PASS',val,round(time.monotonic()-t,3),flush=True)
 except Exception as err:
  print(case,'FAIL',repr(err),traceback.format_exc(),flush=True)
def fixture(name):
 return json.loads(Path('tests/fixtures/mechanical_families_v1/'+name+'.json').read_bytes())
def delayed():
 q=fixture('delayed')
 r=o.compare(q,['b','f'],11,preferences=['b','f',':joint'],index=0)
 v=(r['prefix_count'],r['option_counts'],r['joint_count'],r['complete'])
 w=ex['delayed']
 assert v==(w['count'],dict(zip('bf',w['individual'])),w['joint'],True), (v,r.get('option_gaps'))
 assert o.verify(q,['b','f'],11,r['witness'])==r['final_states']
 return v
def late(extra,flip,budget=1024):
 q=fixture('gate')
 root=q['root']
 for a,k,m in zip(root['actions'][1:],['west','east'],[9,1]):
  a.update(id=k,cost=['{'+str(m)+'}'])
 root['pool']=[dict(id=k,kind='U',amount=1,uses=[]) for k in 'abcdefghi']+[dict(id='A' if flip else 'z',kind='U',amount=1,uses=['open'])]
 if extra:root['pool'].append(dict(id='more',kind='U',amount=1,uses=['east']))
 if flip:root['pool'].reverse()
 root['objective']['budget']=budget
 rows={}
 for i in range(10 if budget==1024 else 1):
  r=o.compare(q,['west','east'],3,preferences=['east'],index=i)
  if budget!=1024:
   if not r['complete']:
    assert r['classes'] is None and r['joint_count'] is None
   return (r['complete'],r['examples'],r['prefix_count'])
  assert r['complete'],(r['examples'],r['option_gaps'])
  assert o.verify(q,['west','east'],3,r['witness'])==r['final_states']
  lot=r['witness']['checkpoint']['decisions'][0]['payment'][0]['lot']
  routes=r['witness']['routes']
  rows['z' if lot=='A' else lot]=dict(west='west' in routes,east='east' in routes,joint=':joint' in routes)
  assert all(row['tied_histories']==10 for row in r['classes'])
 assert rows==ex['late'][int(extra)]['by_open_spend'],rows
 return r['option_counts'],r['examples'],r['joint_count']
if __name__=='__main__':
 run('delayed',delayed)
 for ext in [False,True]:
  for flip in [False,True]:run(f'late {ext} {flip}',lambda:late(ext,flip))
 for budget in (9,10,11,12,14,20,32): run(f'partial {budget}',lambda:late(True,False,budget))
