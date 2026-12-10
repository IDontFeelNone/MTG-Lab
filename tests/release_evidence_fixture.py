"""Synthetic hosted responses only; never external validation authority."""
import json
from copy import deepcopy
import release_validation as ci
REPO='IDontFeelNone/MTG-Lab'
TIME='2026-12-01T00:00:00Z'

def writer():
    return dict(actual_writer_card_count=654,simulated_platform_only=True,published_to='disposable_local_bare_remote',
        published_head='e'*40,readback_head='e'*40,nested_discovery=dict(tests=4216,skipped=0,elapsed_seconds=100.,log_sha256='a'*64),
        validation=dict(exit_status=0,tests=4216,log_sha256='a'*64),
        validation_budget=dict(policy='isolated-admission-validation-budget-v2',deadline_seconds=7200,
            implementation_id='sha256:0001a8d56e3606873eac20a77dd1a157a9611b7544ffb572785bbfda6ca5d91d',remaining_seconds=7100.))

def job(run,attempt,jid,conclusion='success',started=TIME):
    return dict(id=jid,name='test',run_id=run,run_attempt=attempt,status='completed',conclusion='success',
        started_at=started,completed_at=TIME,steps=[dict(name='Verify validation scope',status='completed',conclusion='success')]+
        [dict(name=n,status='completed',conclusion=conclusion) for n in (ci.DISCOVERY,ci.PUBLICATION)])

def run(rid,commit,event='push',attempt=1):
    return dict(id=rid,run_attempt=attempt,head_sha=commit,head_branch='main',event=event,path=ci.WORKFLOW,
        repository=dict(full_name=REPO),status='completed',conclusion='success')

def log(commit,scope=None,receipt=None):
    lines=['[command]/usr/bin/git log -1 --format=%H',commit]
    if scope is not None:lines.append(json.dumps(scope,sort_keys=True))
    if scope is None or scope['full']:
        lines+=['Ran 4216 tests in 120.000s','OK',json.dumps(receipt or writer(),sort_keys=True),'Ran 1 test in 130.000s','OK']
    return '\n'.join('2026-12-01T00:00:00.0000000Z '+x for x in lines)+'\n'

def direct(commit,tree):
    scope=dict(schema_version='ci-validation-scope-v1',full=True,commit=commit,tree=tree)
    return {'/actions/runs/777':run(777,commit),'/actions/runs/777/attempts/1/jobs?per_page=100':dict(total_count=1,jobs=[job(777,1,778)]),
            '/actions/jobs/778/logs':log(commit,scope)}

class Graph:
    def __init__(self,commit='3'*40,tree='5'*40,reuse=False):
        self.commit,self.tree,self.parents,self.paths=commit,tree,['1'*40,'2'*40],['src/probability/example.py']
        self.rows=direct(commit,tree);self.calls=[]
        if reuse:
            tested='4'*40
            self.rows['/actions/runs/777/attempts/1/jobs?per_page=100']['jobs']=[job(777,1,778,'skipped',started='2026-12-01T02:00:00Z')]
            pr=dict(number=42,merged_at='2026-12-01T01:00:00Z',merge_commit_sha=commit,
                head=dict(sha=self.parents[1]),base=dict(sha=self.parents[0],ref='main',repo=dict(full_name=REPO)))
            original=run(20,self.parents[1],'pull_request',attempt=2)
            self.rows['/commits/'+commit+'/pulls?per_page=100']=[pr]
            self.rows['/actions/workflows/python-validation.yml/runs?event=pull_request&head_sha='+self.parents[1]+'&per_page=100']=dict(total_count=1,workflow_runs=[original])
            self.rows['/actions/runs/20']=original
            self.rows['/actions/runs/20/attempts/2/jobs?per_page=100']=dict(total_count=1,jobs=[job(20,2,30)])
            self.rows['/actions/jobs/30/logs']=log(tested)
            self.rows['/git/commits/'+tested]=dict(sha=tested,tree=dict(sha=tree),parents=[dict(sha=p)for p in self.parents])
            # Expected chain is authored from fixture facts, not the verifier result.
            evidence=dict(pr=42,run_id=20,job_id=30,tested_commit=tested,tested_tree=tree,
                workflow_url='https://github.com/'+REPO+'/actions/runs/20',validation=dict(outer_tests=4216,
                outer_summary='Ran 4216 tests in 120.000s',outer_outcome='OK',writer=writer()))
            self.rows['/actions/jobs/778/logs']=log(commit,dict(schema_version='ci-validation-scope-v1',full=False,
                commit=commit,tree=tree,evidence=evidence))
    def get(self,path,*,text=False):
        self.calls.append((path,text))
        if len(self.calls)>ci.MAX_RELEASE_REQUESTS:raise ci.Inconclusive('fixture request overflow')
        value=self.rows[path]
        if isinstance(value,Exception):raise value
        return deepcopy(value)
    def verify(self):return ci.release_evidence(self,REPO,self.commit,self.tree,self.parents,self.paths,777,validation_id=writer()['validation_budget']['implementation_id'])
