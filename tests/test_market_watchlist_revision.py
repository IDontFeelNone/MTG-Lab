"""Independent bootstrap and bot-proposal proof, real controlled TLS and Git."""
import base64
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from market import watchlist as w
from market import watchlist_authority as a
from market.watchlist_pilot import RequestLedger
from market.watchlist_operation import create_pilot_proposal,run_verified
from test_market_watchlist_pilot import PilotFixture
from market_production_fixture import git


class ProposalFixture(PilotFixture):
    def __init__(self):
        super().__init__()
        self.control=self.root/'control';self.control.mkdir()
        workflow=self.control/a.WORKFLOW;workflow.parent.mkdir(parents=True)
        workflow.write_text('Original offline trusted monitor workflow, not installed.\n')
        git(self.control,'init','-b','main');git(self.control,'add','.')
        git(self.control,'-c','user.name=Original Fixture','-c','user.email=fixture@example.invalid','commit','-m','Original trusted control')
        self.workflow=git(self.control,'rev-parse','HEAD');self.workflow_blob=git(self.control,'rev-parse','HEAD:'+a.WORKFLOW)
        self.settings=dict(repository_id=12345,issue=1,validation_run=777,quota=self.policy['body']['quota'],
            retention_days=60,recovery_destination='Original synthetic Owner Files fixture')
        self.review['state']='COMMENTED';self.created=[]
    def command(self,*args,input=None,env=None):
        p=subprocess.run(['git','-C',str(self.control),*args],input=input,env=env,capture_output=True,check=True)
        return p.stdout.decode().strip()
    def route(self,method,host,path,raw):
        prefix='/repos/'+a.REPOSITORY;suffix=path[len(prefix):]if path.startswith(prefix)else None
        if(method,host,path)in self.overrides:return self.overrides[(method,host,path)]
        if host=='api.github.com':
            if suffix=='/actions/runs/456':return 200,dict(id=456,run_attempt=1,event='workflow_dispatch',head_sha=self.workflow,
                path='.github/workflows/private-market-proposal.yml',actor={'id':int(a.OWNER_ID),'type':'User'},
                triggering_actor={'id':int(a.OWNER_ID),'type':'User'})
            if suffix=='/actions/workflows/private-market-watchlist.yml':return 200,dict(id=987,path=a.WORKFLOW)
            if suffix=='/git/ref/heads/main':return 200,dict(object={'sha':git(self.control,'rev-parse','main')})
            if suffix and suffix.startswith('/git/commits/')and method=='GET':
                sha=suffix.rsplit('/',1)[1]
                return 200,dict(sha=sha,tree={'sha':git(self.control,'rev-parse',sha+'^{tree}')},
                    parents=[{'sha':s}for s in git(self.control,'show','-s','--format=%P',sha).split()])
            if suffix and suffix.startswith('/contents/'):
                name,sha=suffix[len('/contents/'):].split('?ref=')
                content=subprocess.check_output(['git','-C',str(self.control),'show',sha+':'+name])
                return 200,dict(sha=a.blob_id(content),content=base64.b64encode(content).decode())
            if method=='POST':
                body=json.loads(raw);self.created.append((suffix,deepcopy(body)))
                if suffix=='/git/blobs':
                    assert body['encoding']=='base64'
                    return 201,dict(sha=self.command('hash-object','-w','--stdin',input=base64.b64decode(body['content'])))
                if suffix=='/git/trees':
                    index=self.root/'proposal-index';env=dict(os.environ,GIT_INDEX_FILE=str(index))
                    self.command('read-tree',body['base_tree'],env=env)
                    for row in body['tree']:
                        assert row['type']=='blob'and row['mode']=='100644'
                        self.command('update-index','--add','--cacheinfo',row['mode'],row['sha'],row['path'],env=env)
                    return 201,dict(sha=self.command('write-tree',env=env))
                if suffix=='/git/commits':
                    assert len(body['parents'])==1
                    return 201,dict(sha=self.command('-c','user.name=Original Bot','-c','user.email=bot@example.invalid',
                        'commit-tree',body['tree'],'-p',body['parents'][0],input=body['message'].encode()))
                if suffix=='/git/refs':
                    self.command('update-ref',body['ref'],body['sha'],'0'*40);return 201,dict(object={'sha':body['sha']})
                if suffix=='/pulls':
                    self.proposal_head=git(self.control,'rev-parse',body['head']);self.pr['head']['sha']=self.proposal_head
                    self.pr['base']['sha']=self.workflow
                    names=git(self.control,'diff','--name-only',self.workflow,self.proposal_head).splitlines()
                    self.asserted_names=names
                    name=next(n for n in names if n.endswith('.json'))
                    self.policy=json.loads(subprocess.check_output(['git','-C',str(self.control),'show',self.proposal_head+':'+name]))
                    return 201,dict(self.pr,number=4)
            if suffix=='/pulls/4/files?per_page=100'and self.created:
                return 200,[dict(filename=name,status='added',sha=git(self.control,'rev-parse',self.proposal_head+':'+name))for name in self.asserted_names]
        return super().route(method,host,path,raw)
    def propose(self):
        return create_pilot_proposal('\n'.join(s['provider_printing_id']+','+s['finish']+','+s['language']for s in self.subjects),
            source_root=self.source,control_root=self.control,settings=self.settings,run_id=456,run_attempt=1)


class BootstrapAndProposalTests(unittest.TestCase):
    def fixture(self,cls=PilotFixture):
        f=cls();self.addCleanup(f.close);return f
    def test_first_write_requires_current_identity_privacy_and_available_quota(self):
        for attack in('public','id','owner','unavailable','lost','quota_missing','quota_zero','quota_stale'):
            with self.subTest(attack=attack):
                f=PilotFixture();original=RequestLedger.git;pushes=[]
                try:
                    token=f.token();initial=git(f.remote,'rev-parse','market-state')
                    if attack=='public':f.repo['private']=False
                    if attack=='id':f.repo['id']=54321
                    if attack=='owner':f.repo['owner']['id']=42
                    if attack=='unavailable':f.overrides[('GET','api.github.com','/repos/'+a.REPOSITORY)]=(503,{})
                    if attack=='lost':f.overrides[('GET','api.github.com','/repos/'+a.REPOSITORY)]=('DROP',None)
                    if attack=='quota_missing':f.response_headers={'x-ratelimit-remaining':''}
                    if attack=='quota_zero':f.response_headers={'x-ratelimit-remaining':'0'}
                    if attack=='quota_stale':f.response_headers={'x-ratelimit-reset':'1'}
                    def observe(ledger,*args,**kwargs):
                        if args and args[0]=='push':pushes.append(args)
                        return original(ledger,*args,**kwargs)
                    authority=f.authority(token)
                    with patch.object(RequestLedger,'git',observe),self.assertRaises(w.WatchlistError):authority.issue()
                    self.assertEqual(pushes,[]);self.assertEqual(initial,git(f.remote,'rev-parse','market-state'))
                    self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)
                    self.assertFalse((f.records/'operations/pilot-budget.json').exists())
                    before=len([r for r in f.requests if r[1]=='api.github.com'])
                    with self.assertRaisesRegex(w.WatchlistError,'BOOTSTRAP_ALREADY_ATTEMPTED'):authority.issue()
                    self.assertEqual(before,len([r for r in f.requests if r[1]=='api.github.com']))
                finally:f.close()
    def test_successful_bootstrap_is_charged_before_other_requests_and_survives_restart(self):
        f=self.fixture();before=[];route=f.route
        def record(method,host,path,raw):
            if host=='api.github.com':before.append((path,(f.records/'operations/pilot-budget.json').exists()))
            return route(method,host,path,raw)
        with patch.object(f,'route',record):authority=f.authority();authority.issue()
        self.assertEqual(before[0],('/repos/'+a.REPOSITORY,False))
        self.assertTrue(all(charged for _,charged in before[1:]))
        self.assertTrue(authority.ledger.calls[0]['bootstrap'])
        first=f.charged();f.restart();second=f.authority();second.issue()
        self.assertGreater(f.charged(),first)
        self.assertGreaterEqual(f.charged(),sum(h=='api.github.com'for _,h,_,_ in f.requests))
    def test_expiry_during_bootstrap_cannot_publish_accounting(self):
        f=self.fixture();initial=git(f.remote,'rev-parse','market-state');route=f.route
        token=f.token()
        def delayed(method,host,path,raw):
            result=route(method,host,path,raw)
            if host=='api.github.com'and path=='/repos/'+a.REPOSITORY:f.sleep(301)
            return result
        with patch.object(f,'route',delayed),self.assertRaisesRegex(w.WatchlistError,'PLATFORM_EXPIRED'):
            f.authority(token).issue()
        self.assertEqual(initial,git(f.remote,'rev-parse','market-state'))
        self.assertFalse((f.records/'operations/pilot-budget.json').exists())
        self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)
    def test_owner_input_creates_real_exact_commit_bot_pr_then_separate_approval_admits(self):
        f=self.fixture(ProposalFixture);result=f.propose()
        self.assertEqual(result['authority'],'NONE_PENDING_OWNER_REVIEW')
        self.assertEqual(result['proposal_commit'],f.proposal_head)
        self.assertEqual(result['policy_id'],f.policy['record_id'])
        self.assertEqual(len(f.asserted_names),2)
        self.assertEqual(git(f.control,'show','-s','--format=%P',f.proposal_head),f.workflow)
        self.assertEqual(f.pr['user']['login'],'github-actions[bot]')
        with self.assertRaisesRegex(w.WatchlistError,'OWNER_APPROVAL_REQUIRED'):f.authority().issue()
        self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)
        f.review.update(state='APPROVED',commit_id='9'*40)
        with self.assertRaisesRegex(w.WatchlistError,'OWNER_APPROVAL_REQUIRED'):f.authority().issue()
        f.review.update(commit_id=f.proposal_head)
        permit=f.authority().issue()
        self.assertEqual(permit.record['body']['proposal_id'],result['policy_id'])
        self.assertEqual(permit.record['body']['approval']['commit'],f.proposal_head)
        self.assertFalse(any('reviews'in path for path,_ in f.created))
        self.assertEqual(run_verified(f.authority())['status'],'SUCCESS')
        self.assertEqual(f.posts,1)
        state=json.loads((f.records/'operations/state.json').read_bytes())['body']
        self.assertEqual(len(state['material']),10)
    def test_different_policy_commit_cannot_reuse_prior_approval(self):
        f=self.fixture(ProposalFixture);first=f.propose();approved=first['proposal_commit']
        f.settings['retention_days']=61;second=f.propose()
        self.assertNotEqual(first['policy_id'],second['policy_id']);self.assertNotEqual(approved,second['proposal_commit'])
        f.review.update(state='APPROVED',commit_id=approved)
        with self.assertRaisesRegex(w.WatchlistError,'OWNER_APPROVAL_REQUIRED'):f.authority().issue()
        self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)
    def test_wrong_destination_or_non_owner_input_cannot_create_proposal(self):
        for attack in('public','id','actor','quota','unavailable'):
            f=ProposalFixture()
            try:
                if attack=='public':f.repo['private']=False
                if attack=='id':f.repo['id']=42
                if attack=='actor':f.overrides[('GET','api.github.com','/repos/'+a.REPOSITORY+'/actions/runs/456')]=(200,{})
                if attack=='quota':f.response_headers={'x-ratelimit-remaining':'0'}
                if attack=='unavailable':f.overrides[('GET','api.github.com','/repos/'+a.REPOSITORY)]=(503,{})
                with self.subTest(attack=attack),self.assertRaises(w.WatchlistError):f.propose()
                self.assertEqual(f.created,[]);self.assertEqual(f.posts,0)
            finally:f.close()
    def test_ambiguous_proposal_creation_is_not_retried(self):
        f=self.fixture(ProposalFixture)
        f.overrides[('POST','api.github.com','/repos/'+a.REPOSITORY+'/git/blobs')]=('DROP',None)
        with self.assertRaisesRegex(w.WatchlistError,'PROPOSAL_CREATION_UNCERTAIN_RECONCILE_NO_RETRY'):f.propose()
        self.assertEqual(sum(m=='POST'for m,_,_,_ in f.requests),1)
        self.assertEqual(f.posts,0)
    def test_proposal_template_is_inactive_pinned_and_has_no_approval_permission_path(self):
        root=Path(__file__).resolve().parents[1]
        text=(root/'operations/private-market-watchlist/proposal-workflow.yml.template').read_text()
        for expected in('if: ${{ false }}','ref: REPLACE_WITH_VALIDATED_40_CHARACTER_COMMIT',
                'contents: write','pull-requests: write','actions: read','issues: read','watchlist_operation propose'):
            self.assertIn(expected,text)
        self.assertNotIn('id-token: write',text);self.assertNotIn('\n  schedule:',text)
        self.assertNotIn('inputs.implementation',text);self.assertNotIn('/reviews',text)
        self.assertFalse((root/'.github/workflows/private-market-proposal.yml').exists())

    def test_reviewed_runtime_native_identity_and_original_interfaces_remain_reproducible(self):
        from watchlist_pilot_revision_preservation import reviewed_runtime
        identity,output=reviewed_runtime()
        self.assertEqual(identity,'sha256:05fa4f85686e0af06d9ac5b3f020b663a078b8d7aa6555439b9af9fae5e1d02b')
        self.assertIn('Ran 3 tests',output);self.assertIn('OK',output)

    def test_proposal_cli_consumes_owner_data_without_manual_internal_metadata(self):
        from contextlib import redirect_stdout
        import io
        from market.watchlist_operation import main
        f=self.fixture(ProposalFixture);settings=f.control/'operations/proposal-settings.json'
        settings.parent.mkdir();settings.write_text(json.dumps(f.settings))
        git(f.control,'add','.');git(f.control,'-c','user.name=Original Fixture','-c','user.email=fixture@example.invalid','commit','-m','Original proposal deployment settings')
        f.workflow=git(f.control,'rev-parse','HEAD')
        env={'GITHUB_RUN_ID':'456','GITHUB_RUN_ATTEMPT':'1','MTG_PROPOSAL_SUBJECTS':'\n'.join(
            s['provider_printing_id']+','+s['finish']+','+s['language']for s in f.subjects),
            'MTG_PROPOSAL_ABSOLUTE':'2','MTG_PROPOSAL_PERCENTAGE':'15','MTG_PROPOSAL_MODE':'OR','MTG_PROPOSAL_INTERVAL':'2'}
        output=io.StringIO()
        with patch.dict(os.environ,env),redirect_stdout(output):
            status=main(['propose','--source-root',str(f.source),'--control-root',str(f.control),'--settings',str(settings)])
        self.assertEqual(status,0);result=json.loads(output.getvalue())
        self.assertEqual(result['proposal_commit'],f.proposal_head)
        self.assertEqual(f.policy['body']['thresholds'],{'absolute_usd':'2','percentage':'15','mode':'OR'})
        self.assertEqual(f.policy['body']['interval_days'],2)
        self.assertEqual(sum(h=='api.github.com'for _,h,_,_ in f.requests),20)
        self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)
        print(json.dumps({'case':'bot_proposal_cli','rest':20,'mutations':len(f.created),'approval_submissions':0}))
