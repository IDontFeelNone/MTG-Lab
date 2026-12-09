"""Native controlled pilot, real TLS request handling and isolated Git remotes."""
from copy import deepcopy
from datetime import timedelta
import json
from pathlib import Path
import time
import unittest
from unittest.mock import patch

from market import watchlist as w
from market import watchlist_authority as a
from market.watchlist_pilot import (PilotAuthority,RequestLedger,proposal,REST_CEILING,CONTROL_KIND,
    recovery,export_recovery,restore_recovery)
from market.watchlist_operation import run_verified
from market.watchlist_platform import PrivateGitCheckpoint,ScryfallHTTPS,GitHubREST
from market.watchlist_service import request_document
from market.watchlist_store import WatchlistStore
from market_production_fixture import ControlledProduction,git


class RunnerLost(BaseException):pass


class PilotFixture(ControlledProduction):
    def __init__(self,count=10):
        super().__init__(count)
        old=self.policy['body']
        self.policy=proposal(self.subjects,workflow_id=987,repository_id=12345,issue=1,issue_id=7654,
            release_commit=self.release,release_tree=self.tree,validation_run=777,workflow_commit=self.workflow,
            workflow_blob=self.workflow_blob,quota=old['quota'],effective_at=old['effective_at'],
            expires_at=old['expires_at'],retention_until=old['retention_until'],recovery_destination=old['recovery']['destination'])
        self.workflow_state='active';self.attempt=1;self.run_id=123;self.workflow_reads=0;self.after_check=None
        self.provider_attempts={};self.queues={};self.real_pacing=False
        self.revoke_on_read=None;self.fail_on_read=None
    def claims(self):
        c=super().claims();c.update(repository_visibility='private',run_attempt=str(getattr(self,'attempt',1)),run_id=str(getattr(self,'run_id',123)))
        c['exp']=c['iat']+300 # Exercise the shorter assertion shown in official documentation.
        return c
    def authority(self,token=None):
        return PilotAuthority(self.token()if token is None else token,source_root=self.source,record_root=self.records,policy_pr=4)
    def route(self,method,host,path,raw):
        if(method,host,path)in self.overrides:return self.overrides[(method,host,path)]
        prefix='/repos/'+a.REPOSITORY
        if host=='api.github.com'and path==prefix+'/actions/workflows/987':
            self.workflow_reads+=1
            if self.fail_on_read==self.workflow_reads:return 503,{}
            result={'id':987,'path':a.WORKFLOW,'state':self.workflow_state}
            if self.revoke_on_read==self.workflow_reads:self.workflow_state='disabled_manually'
            if self.after_check is not None:
                action=self.after_check;self.after_check=None;action()
            return 200,result
        if host=='api.github.com'and path==prefix+'/actions/runs/'+str(self.run_id):
            return 200,{'id':self.run_id,'head_sha':self.workflow,'event':'workflow_dispatch','run_attempt':self.attempt}
        if host=='api.scryfall.com':
            sid=path.rsplit('/',1)[1];self.provider_attempts[sid]=self.provider_attempts.get(sid,0)+1
            if sid in self.queues:return self.queues[sid].pop(0)[:2]
        return super().route(method,host,path,raw)
    def sleep(self,seconds):
        if getattr(self,'real_pacing',False):time.sleep(seconds)
        super().sleep(seconds)
    def restart(self):
        self.attempt+=1
        target=self.root/('restart-'+str(self.run_id)+'-'+str(self.attempt))
        git(self.root,'clone','--branch','market-state',str(self.remote),str(target))
        self.records=target;git(target,'remote','set-url','origin','https://github.com/'+a.REPOSITORY+'.git')
    def charged(self):
        return sum(x['slots']for x in w.verify(json.loads((self.records/'operations/pilot-budget.json').read_bytes()),CONTROL_KIND)['body']['blocks'])
    def window_charged(self):
        rows=w.verify(json.loads((self.records/'operations/pilot-budget.json').read_bytes()),CONTROL_KIND)['body']['blocks']
        return sum(x['slots']for x in rows if(self.now-w.time(x['at'])).total_seconds()<3600)


class PilotTests(unittest.TestCase):
    def fixture(self,count=10):
        f=PilotFixture(count);self.addCleanup(f.close);return f
    def test_complete_native_vertical_checkpoints_and_exact_readback(self):
        f=self.fixture();result=run_verified(f.authority())
        self.assertEqual(result['status'],'SUCCESS');self.assertEqual(f.posts,1)
        self.assertEqual(sum(f.provider_attempts.values()),10)
        self.assertEqual(git(f.records,'rev-parse','HEAD'),git(f.remote,'rev-parse','market-state'))
        state=json.loads((f.records/'operations/state.json').read_bytes())['body']
        self.assertEqual(len(state['material']),10)
        self.assertEqual(next(iter(state['outbox'].values()))['status'],'DELIVERED')
        methods=[(m,p)for m,h,p,_ in f.requests if h=='api.github.com']
        post=next(i for i,(m,p)in enumerate(methods)if m=='POST')
        self.assertTrue(any('/issues/comments/'in p for m,p in methods[post+1:]if m=='GET'))
        self.assertLess(sum(h=='api.github.com'for _,h,_,_ in f.requests),REST_CEILING)
        self.assertGreaterEqual(f.charged(),sum(h=='api.github.com'for _,h,_,_ in f.requests))

    def test_revocation_before_check_and_window_affects_only_one_checked_action(self):
        f=self.fixture();f.revoke_on_read=2
        # This is the disclosed check-to-action window, not a zero-window claim.
        with self.assertRaises(w.WatchlistError):run_verified(f.authority())
        self.assertEqual(sum(f.provider_attempts.values()),1)
        f.workflow_state='active';f.restart()
        with self.assertRaisesRegex(w.WatchlistError,'POLICY_REVOKED'):f.authority().issue()
        self.assertEqual(f.posts,0)

    def test_unavailable_stop_and_expiry_cannot_send(self):
        f=self.fixture();f.fail_on_read=2
        with self.assertRaises(w.WatchlistError):run_verified(f.authority())
        self.assertEqual(f.provider_attempts,{})
        f.fail_on_read=None;f.restart()
        self.assertEqual(run_verified(f.authority())['status'],'SUCCESS')
        self.assertEqual(sum(f.provider_attempts.values()),10)

    def test_retry_does_not_reset_run_deadline_but_new_run_requires_fresh_admission(self):
        f=self.fixture();f.authority().issue();f.sleep(601);f.restart()
        with self.assertRaisesRegex(w.WatchlistError,'RUN_BUDGET'):f.authority().issue()
        self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)
        f.run_id+=1;f.attempt=0;f.restart()
        self.assertEqual(run_verified(f.authority())['status'],'SUCCESS')

    def test_expiry_and_mutated_admission_context_refuse(self):
        f=self.fixture();authority=f.authority();permit=authority.issue()
        saved=deepcopy(authority.admission_claims);authority.admission_claims['exp']+=86400
        with self.assertRaisesRegex(w.WatchlistError,'POLICY_APPROVAL_DRIFT'):permit.check()
        authority.admission_claims=saved
        f.now=w.time(permit.record['body']['expires_at'])
        with self.assertRaises(w.WatchlistError):permit.check(action='acquire')
        self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)

    def test_standalone_transports_cannot_bypass_git_reservations_or_outbox(self):
        f=self.fixture();permit=f.authority().issue()
        for call in(lambda:ScryfallHTTPS(permit).request(request_document(f.subjects[0])),
                lambda:GitHubREST(permit).post('unbound caller text')):
            with self.assertRaises(w.WatchlistError):call()
        self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)

    def test_approval_release_policy_and_destination_substitution_refuse(self):
        f=self.fixture()
        for attack in('review','release','workflow','public','signature'):
            saved=(deepcopy(f.review),deepcopy(f.overrides),deepcopy(f.repo))
            if attack=='review':f.review['commit_id']='9'*40
            if attack=='release':f.overrides[('GET','api.github.com','/repos/'+a.PUBLIC_REPOSITORY+'/actions/runs/777')]=(200,{})
            if attack=='workflow':f.overrides[('GET','api.github.com','/repos/'+a.REPOSITORY+'/actions/workflows/987')]=(200,{'id':988,'path':a.WORKFLOW,'state':'active'})
            if attack=='public':f.repo['private']=False
            with self.subTest(attack=attack),self.assertRaises(w.WatchlistError):
                f.authority('APPROVED'if attack=='signature'else None).issue()
            f.review,f.overrides,f.repo=saved
        self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)

    def test_budget_cap_refuses_before_send_and_unused_slots_stay_charged(self):
        f=self.fixture();authority=f.authority();authority.issue();ledger=authority.ledger
        b=ledger._read();now=w.stamp(f.now)
        b['blocks']=[dict(at=now,slots=16,invocation='original-synthetic',run_id='123')for _ in range(57)]
        b['blocks'].append(dict(at=now,slots=13,invocation='original-synthetic',run_id='123'));ledger._publish(b)
        ledger.remaining=0;before=len(f.requests)
        with self.assertRaisesRegex(w.WatchlistError,'GITHUB_REQUEST_BUDGET'):authority.get('')
        self.assertEqual(len(f.requests),before);self.assertEqual(f.charged(),925)
        f.restart();before=len(f.requests)
        with self.assertRaisesRegex(w.WatchlistError,'GITHUB_REQUEST_BUDGET'):f.authority().issue()
        # Signature-key retrieval is not a GitHub REST request.
        self.assertFalse(any(h=='api.github.com'for _,h,_,_ in f.requests[before:]))

    def test_secondary_limit_stops_without_retry_or_post(self):
        f=self.fixture();authority=f.authority();authority.issue()
        f.overrides[('GET','api.github.com','/repos/'+a.REPOSITORY)]=(429,{'message':'synthetic secondary restriction'})
        with self.assertRaisesRegex(w.WatchlistError,'GITHUB_RESTRICTION_DEFER'):authority.get('')
        before=len(f.requests)
        with self.assertRaisesRegex(w.WatchlistError,'GITHUB_RESTRICTION_DEFER'):authority.get('')
        self.assertEqual(len(f.requests),before);self.assertEqual(f.posts,0)
        f.restart();before=len(f.requests)
        with self.assertRaisesRegex(w.WatchlistError,'GITHUB_RESTRICTION_DEFER'):f.authority().issue()
        self.assertFalse(any(h=='api.github.com'for _,h,_,_ in f.requests[before:]))

    def test_primary_remaining_zero_blocks_dependent_effect_and_restart(self):
        f=self.fixture();authority=f.authority();authority.issue()
        f.response_headers={'x-ratelimit-remaining':'0','x-ratelimit-reset':str(int(f.now.timestamp())+5000)}
        with self.assertRaisesRegex(w.WatchlistError,'GITHUB_RESTRICTION_DEFER'):authority.get('')
        self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)
        f.restart();before=len(f.requests)
        with self.assertRaisesRegex(w.WatchlistError,'GITHUB_RESTRICTION_DEFER'):f.authority().issue()
        self.assertFalse(any(h=='api.github.com'for _,h,_,_ in f.requests[before:]))

    def test_consumed_action_evidence_cannot_be_replayed(self):
        f=self.fixture();captured=[];original=PilotAuthority.before_effect
        def capture(authority,permit,action,target,content):
            evidence=original(authority,permit,action,target,content)
            captured.append((authority,permit,evidence,action,target,deepcopy(content)));return evidence
        with patch.object(PilotAuthority,'before_effect',capture):run_verified(f.authority())
        self.assertEqual(f.posts,1);self.assertEqual(len(captured),11)
        authority,permit,evidence,action,target,content=captured[-1]
        with self.assertRaisesRegex(w.WatchlistError,'PILOT_EFFECT_BINDING'):
            authority.consume_effect(permit,evidence,action,target,content)
        self.assertEqual(f.posts,1)

    def test_ambiguous_post_reconciles_after_runner_restart_without_duplicate(self):
        f=self.fixture();f.post_mode='DROP'
        run_verified(f.authority());self.assertEqual(f.posts,1)
        state=json.loads((f.records/'operations/state.json').read_bytes())['body']
        self.assertEqual(state['material'],{});self.assertEqual(next(iter(state['outbox'].values()))['status'],'DELIVERY_UNCERTAIN')
        f.restart();f.post_mode='OK';result=run_verified(f.authority())
        self.assertEqual(result['status'],'REUSED_COMPLETE_RUN');self.assertEqual(f.posts,1)
        state=json.loads((f.records/'operations/state.json').read_bytes())['body'];self.assertEqual(len(state['material']),10)

    def test_full_25_subject_75_attempt_run_real_git_and_runner_restart(self):
        f=self.fixture(25)
        original=PrivateGitCheckpoint.publish
        def queue_previous(checkpoint):
            original(checkpoint)
            p=f.records/'operations/state.json'
            if p.exists()and any(e['status']=='PENDING'for e in json.loads(p.read_bytes())['body']['outbox'].values()):raise RunnerLost()
        with patch.object(PrivateGitCheckpoint,'publish',queue_previous),self.assertRaises(RunnerLost):run_verified(f.authority())
        self.assertEqual(f.posts,0)
        f.now+=timedelta(days=1);f.elapsed+=86400;f.run_id=124;f.attempt=0;f.restart()
        f.provider_attempts={};f.requests=[];initial_clock=f.elapsed
        f.comments=[dict(id=100+i,body='Original unrelated catch-up fixture '+str(i))for i in range(101)]
        for s in f.subjects:
            f.queues[s['provider_printing_id']]=[(503,b'',{}),(503,b'',{}),f.provider[s['provider_printing_id']]]
        lost=[False]
        def interrupt(checkpoint):
            original(checkpoint)
            p=f.records/'operations/state.json'
            if p.exists()and any(not r['complete']and len(r['observations'])==4 for r in json.loads(p.read_bytes())['body']['runs'].values())and not lost[0]:
                lost[0]=True;raise RunnerLost()
        with patch.object(PrivateGitCheckpoint,'publish',interrupt):
            with self.assertRaises(RunnerLost):run_verified(f.authority())
        self.assertEqual(sum(f.provider_attempts.values()),12);self.assertEqual(f.posts,1)
        first=f.charged();f.restart();self.assertEqual(f.charged(),first)
        start=time.monotonic();result=run_verified(f.authority());wall=time.monotonic()-start
        self.assertEqual(result['status'],'SUCCESS');self.assertEqual(sum(f.provider_attempts.values()),75)
        self.assertEqual(f.posts,2);self.assertEqual(len(f.provider_attempts),25)
        rest=sum(h=='api.github.com'for _,h,_,_ in f.requests)
        self.assertLessEqual(rest,898);self.assertLessEqual(f.window_charged(),925)
        self.assertLess(f.elapsed-initial_clock,600)
        self.assertEqual(git(f.records,'rev-parse','HEAD'),git(f.remote,'rev-parse','market-state'))
        self.assertTrue(any('page=3'in p for _,h,p,_ in f.requests if h=='api.github.com'))
        print(json.dumps(dict(case='25_subject_75_attempt_restart',rest=rest,reserved=f.window_charged(),
            provider=sum(f.provider_attempts.values()),posts=f.posts,clock_seconds=f.elapsed-initial_clock,restarted_wall_seconds=round(wall,3))))

    def test_current_immutable_oidc_subject_and_wrong_ids(self):
        f=self.fixture();c=f.claims()
        c['sub']='repo:IDontFeelNone@'+a.OWNER_ID+'/MTG-Lab-Operations@12345:ref:refs/heads/main'
        self.assertEqual(f.authority(f.token(c)).issue().record['kind'],'github-market-pilot-policy-v3')
        c['sub']=c['sub'].replace('@12345:','@99999:')
        with self.assertRaisesRegex(w.WatchlistError,'PLATFORM_CONTEXT'):f.authority(f.token(c)).issue()

    def test_run_admission_rejects_inconsistent_owner_evidence(self):
        f=self.fixture();route=f.route;seen=[False]
        def concurrent(method,host,path,raw):
            status,body=route(method,host,path,raw)
            if path.endswith('/reviews?per_page=100')and not seen[0]:
                body=deepcopy(body);seen[0]=True;f.review['state']='DISMISSED'
            return status,body
        with patch.object(f,'route',concurrent),self.assertRaisesRegex(w.WatchlistError,'INCONSISTENT_ADMISSION_EVIDENCE'):
            f.authority().issue()
        self.assertEqual(f.posts,0);self.assertEqual(f.provider_attempts,{})

    def test_reservation_runner_loss_consumes_budget_without_sending(self):
        f=self.fixture();original=PrivateGitCheckpoint.publish;lost=[False]
        def interrupt(checkpoint):
            original(checkpoint);p=f.records/'operations/state.json'
            if p.exists():
                state=json.loads(p.read_bytes())['body']
                if state['last_request']and not state['observations']and not lost[0]:lost[0]=True;raise RunnerLost()
        with patch.object(PrivateGitCheckpoint,'publish',interrupt),self.assertRaises(RunnerLost):run_verified(f.authority())
        self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)
        f.restart();self.assertEqual(run_verified(f.authority())['status'],'SUCCESS')
        state=json.loads((f.records/'operations/state.json').read_bytes())['body']
        self.assertEqual(sum(state['attempts'].values()),11);self.assertEqual(sum(f.provider_attempts.values()),10)

    def test_unknown_budget_push_readback_blocks_all_github_rest(self):
        f=self.fixture();original=RequestLedger.git;reads=[0]
        def uncertain(ledger,*args,**kwargs):
            if args and args[0]=='ls-remote':
                reads[0]+=1
                if reads[0]==2:return 1,''
            return original(ledger,*args,**kwargs)
        with patch.object(RequestLedger,'git',uncertain),self.assertRaisesRegex(w.WatchlistError,'BUDGET_GIT_UNCERTAIN'):f.authority().issue()
        # The Owner-approved read-only bootstrap now precedes any budget push.
        # Uncertainty must still block every dependent ledger-managed request.
        self.assertEqual([(m,p)for m,h,p,_ in f.requests if h=='api.github.com'],
            [('GET','/repos/'+a.REPOSITORY)])
        self.assertEqual(f.charged(),16)
        f.restart();self.assertEqual(run_verified(f.authority())['status'],'SUCCESS')
        self.assertGreater(f.charged(),16);self.assertEqual(f.posts,1)

    def test_configuration_revisions_are_in_scope_and_do_not_reset_baselines(self):
        f=self.fixture();run_verified(f.authority());f.restart()
        settings=dict(thresholds={'absolute_usd':'2','percentage':'15','mode':'OR'},interval_days=2)
        self.assertEqual(run_verified(f.authority(),settings)['status'],'NO_ACQUISITION_NOT_DUE')
        state=json.loads((f.records/'operations/state.json').read_bytes())['body']
        self.assertEqual(len(state['configs']),2);self.assertEqual(len(state['material']),10)
        self.assertEqual(f.posts,1);self.assertEqual(sum(f.provider_attempts.values()),10)

    def test_human_settings_construct_identities_and_refuse_authority_fields(self):
        from market.watchlist_operation import parse_settings
        f=self.fixture();s=f.subjects[0]
        row=dict(printing_id=s['provider_printing_id'],finish=s['finish'],language=s['language'])
        settings=parse_settings(dict(overrides=[dict(row,absolute_usd='2',percentage='20',mode='OR')]))
        self.assertEqual(list(settings['overrides']),[s['subject_id']])
        with self.assertRaises(w.WatchlistError):parse_settings(dict(approved=True))
        with self.assertRaises(w.WatchlistError):parse_settings(dict(overrides=[dict(row,absolute_usd='2',percentage='20',mode='OR')]*2))

    def test_proposal_packaging_generates_pilot_identity_without_authority(self):
        f=self.fixture()
        from market.watchlist_operation import pilot_proposal_package
        p=f.policy['body'];fields=dict(workflow_id=987,repository_id=12345,issue=1,issue_id=7654,
            release_commit=f.release,release_tree=f.tree,validation_run=777,workflow_commit=f.workflow,
            workflow_blob=f.workflow_blob,quota=p['quota'],retention_until=p['retention_until'],recovery_destination=p['recovery']['destination'])
        package=pilot_proposal_package('\n'.join(s['provider_printing_id']+','+s['finish']+','+s['language']for s in f.subjects),now=f.now,platform=fields)
        self.assertEqual(package['proposal'],f.policy);self.assertIn('pending until',package['summary'].lower())
        with self.assertRaises(w.WatchlistError):a.ProductionPermit(package)
        self.assertEqual(f.posts,0);self.assertEqual(f.provider_attempts,{})

    def test_budget_tampering_and_deleted_ledger_cannot_reset_quota(self):
        f=self.fixture();authority=f.authority();authority.issue();ledger=authority.ledger
        p=f.records/'operations/pilot-budget.json';raw=p.read_bytes()
        b=json.loads(raw)['body'];b['blocks']=[];p.write_bytes(w.documents.owned(w.sealed(CONTROL_KIND,b)))
        with self.assertRaisesRegex(w.WatchlistError,'GITHUB_ACCOUNTING_INTEGRITY'):ledger._read()
        p.unlink()
        with self.assertRaisesRegex(w.WatchlistError,'GITHUB_ACCOUNTING_INTEGRITY'):ledger._read()
        p.write_bytes(raw)

    def test_private_destination_drift_is_fresh_even_after_admission(self):
        f=self.fixture();permit=f.authority().issue();f.repo['private']=False
        with self.assertRaisesRegex(w.WatchlistError,'PRIVATE_DESTINATION_REQUIRED'):WatchlistStore(permit)
        self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)

    def test_pagination_incomplete_approval_and_delivery_lookup_are_bounded(self):
        f=self.fixture();path='/repos/'+a.REPOSITORY+'/pulls/4/reviews?per_page=100'
        f.overrides[('GET','api.github.com',path)]=(200,[deepcopy(f.review)for _ in range(100)])
        with self.assertRaisesRegex(w.WatchlistError,'APPROVAL_SCAN_BUDGET'):f.authority().issue()
        del f.overrides[('GET','api.github.com',path)]
        f.comments=[dict(id=100+i,body='Original unrelated synthetic comment '+str(i))for i in range(101)]
        self.assertEqual(run_verified(f.authority())['status'],'SUCCESS');self.assertEqual(f.posts,1)
        pages=[p for m,h,p,_ in f.requests if '/issues/1/comments?'in p]
        self.assertTrue(any('page=3'in p for p in pages))
        self.assertFalse(any('page=4'in p for p in pages))

    def test_delivery_revocation_after_successful_check_is_one_post_only(self):
        f=self.fixture();f.revoke_on_read=12 # admission + ten provider checks + one digest check
        self.assertEqual(run_verified(f.authority())['status'],'SUCCESS');self.assertEqual(f.posts,1)
        self.assertEqual(f.workflow_state,'disabled_manually')
        f.restart()
        with self.assertRaises(w.WatchlistError):run_verified(f.authority())
        self.assertEqual(f.posts,1)

    def test_expiry_during_transport_pacing_blocks_post(self):
        f=self.fixture();expiry=w.time(f.policy['body']['expires_at'])
        f.now=expiry-timedelta(seconds=300);route=f.route
        def near_expiry(method,host,path,raw):
            if path.endswith('/actions/workflows/987')and f.workflow_reads==11:
                f.after_check=lambda:setattr(f,'now',expiry-timedelta(milliseconds=500))
            return route(method,host,path,raw)
        with patch.object(f,'route',near_expiry):
            try:run_verified(f.authority())
            except w.WatchlistError:pass
        self.assertEqual(f.posts,0)

    def test_receipt_checkpoint_failure_cannot_publish_material_baseline(self):
        f=self.fixture();original=PrivateGitCheckpoint.publish;lost=[False]
        def interrupt(checkpoint):
            original(checkpoint)
            records=f.records/'operations/records'
            receipts=[p for p in records.glob('*.json')if json.loads(p.read_bytes())['kind']=='watchlist-delivery-receipt-v1']
            if receipts and not lost[0]:lost[0]=True;raise RunnerLost()
        with patch.object(PrivateGitCheckpoint,'publish',interrupt),self.assertRaises(RunnerLost):run_verified(f.authority())
        state=json.loads((f.records/'operations/state.json').read_bytes())['body']
        self.assertEqual(state['material'],{});self.assertEqual(f.posts,1)
        f.restart();run_verified(f.authority())
        state=json.loads((f.records/'operations/state.json').read_bytes())['body']
        self.assertEqual(len(state['material']),10);self.assertEqual(f.posts,1)

    def test_uncertain_push_is_reconciled_before_provider_or_post(self):
        f=self.fixture();original=PrivateGitCheckpoint.git;injected=[False]
        def uncertainty(checkpoint,*args,**kwargs):
            result=original(checkpoint,*args,**kwargs)
            if args and args[0]=='push'and not injected[0]:injected[0]=True;return 1,''
            return result
        with patch.object(PrivateGitCheckpoint,'git',uncertainty):
            self.assertEqual(run_verified(f.authority())['status'],'SUCCESS')
        self.assertEqual(f.posts,1)
        self.assertEqual(git(f.records,'rev-parse','HEAD'),git(f.remote,'rev-parse','market-state'))

    def test_pilot_recovery_roundtrip_retains_current_budget_and_refuses_invalid_head(self):
        f=self.fixture();authority=f.authority();result=run_verified(authority)
        f.restart();authority=f.authority()
        permit=authority.issue();store=WatchlistStore(permit);archive=export_recovery(store)
        expected=store.state();before=f.charged()
        # An independent synthetic restoration destination in the same isolated
        # repository, preserving the real remote, policy and conservative ledger.
        for p in (store.root/'records').glob('*.json'):p.unlink()
        (store.root/'state.json').unlink()
        git(f.records,'add','operations');git(f.records,'-c','user.name=Original Fixture','-c','user.email=fixture@example.invalid','commit','-m','Original empty recovery target')
        git(f.records,'push',str(f.remote),'HEAD:refs/heads/market-state')
        bad=deepcopy(archive);bad['body']['market']['body']['state']['material']={}
        from market.watchlist_store import production_recovery
        bad=recovery(production_recovery(bad['body']['market']['body']),bad['body']['accounting'],bad['body']['revision'])
        with self.assertRaisesRegex(w.WatchlistError,'RECOVERY_EXPECTED_ID'):restore_recovery(store,bad,expected_id=archive['record_id'])
        with self.assertRaisesRegex(w.WatchlistError,'UNCONFIRMED_MATERIAL_BASELINE'):restore_recovery(store,bad,expected_id=bad['record_id'])
        self.assertFalse((store.root/'state.json').exists())
        restore_recovery(store,archive,expected_id=archive['record_id']);self.assertEqual(store.state(),expected)
        self.assertGreaterEqual(f.charged(),before);self.assertEqual(f.posts,1)


class CompletePilotSizing(unittest.TestCase):
    def test_native_25_subject_30_cycle_v3_export_restore_size_and_integrity(self):
        from test_market_watchlist import EXCLUDED
        from market.watchlist_store import RECOVERY_BYTES
        f=PilotFixture(25);self.addCleanup(f.close)
        total_attempts=0;started=time.monotonic()
        for day in range(30):
            if day:
                f.now+=timedelta(days=1);f.elapsed+=86400;f.run_id+=1;f.attempt=0;f.restart()
            for subject in f.subjects:
                f.queues[subject['provider_printing_id']]=[(503,b'',{}),(503,b'',{}),f.provider[subject['provider_printing_id']]]
            self.assertEqual(run_verified(f.authority())['status'],'SUCCESS')
            total_attempts+=75
            if(day+1)%5==0:print(json.dumps(dict(pilot_cycles=day+1,wall_seconds=round(time.monotonic()-started,3))),flush=True)
        self.assertEqual(sum(f.provider_attempts.values()),2250)
        f.restart();authority=f.authority();permit=authority.issue();store=WatchlistStore(permit)
        archive=export_recovery(store);raw=w.documents.owned(archive,limit=RECOVERY_BYTES)
        market=archive['body']['market'];expected=store.state()
        self.assertEqual(len(market['body']['records']),841);self.assertEqual(len(expected['observations']),750)
        self.assertLess(len(raw),RECOVERY_BYTES);self.assertNotIn(EXCLUDED,raw.decode())
        # Preserve the immutable approved implementation and independently retained ID.
        expected_id=archive['record_id']
        for path in(store.root/'records').glob('*.json'):path.unlink()
        (store.root/'state.json').unlink()
        git(f.records,'add','-u','operations/records','operations/state.json')
        git(f.records,'-c','user.name=Original Fixture','-c','user.email=fixture@example.invalid','commit','-m','Original complete restoration target')
        git(f.records,'push',str(f.remote),'HEAD:refs/heads/market-state')
        restore_recovery(store,archive,expected_id=expected_id)
        self.assertEqual(store.state(),expected);self.assertEqual(f.posts,30)
        self.assertEqual(git(f.records,'rev-parse','HEAD'),git(f.remote,'rev-parse','market-state'))
        for attack in('accounting','revision'):
            bad=deepcopy(archive)
            if attack=='accounting':bad['body']['accounting']['body']['blocks'][0]['slots']=17
            else:bad['body']['revision']='wrong'
            with self.subTest(attack=attack),self.assertRaises(w.WatchlistError):
                recovery(bad['body']['market'],bad['body']['accounting'],bad['body']['revision'])
        print(json.dumps(dict(case='complete_30_cycle_pilot',records=841,observations=750,provider_attempts=2250,
            archive_bytes=len(raw),head_bytes=len(w.documents.owned(expected)),
            accounting_blocks=len(archive['body']['accounting']['body']['blocks']),wall_seconds=round(time.monotonic()-started,3))))
