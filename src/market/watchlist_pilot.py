"""Thirty-day market pilot: admission approval and action-bound stop evidence.

The accepted read-to-action interval is specific to this pilot. Neither this
module nor a signed workflow identity grants canonical admission authority.
"""
from copy import deepcopy
from datetime import timedelta
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from . import watchlist as w
from . import watchlist_authority as a

PROPOSAL_KIND='market-pilot-operating-proposal-v3'
POLICY_KIND='github-market-pilot-policy-v3'
CONTROL_KIND='market-pilot-request-accounting-v1'
REST_CEILING=925
BLOCK=16
_ADMITTED={}


def accounting(record):
    r=w.verify(record,CONTROL_KIND);b=r['body']
    w.documents.owned(r,limit=131072)
    w.require(type(b)is dict and set(b)=={'repository_id','blocks','stopped'}and a._id(b['repository_id'])
        and type(b['blocks'])is list and len(b['blocks'])<=2048 and type(b['stopped'])is list and len(b['stopped'])<=128,'GITHUB_ACCOUNTING_INTEGRITY')
    for row in b['blocks']:
        w.require(type(row)is dict and set(row)=={'at','slots','invocation','run_id'}and type(row['slots'])is int
            and 1<=row['slots']<=BLOCK and type(row['invocation'])is str and len(row['invocation'])<=100,'GITHUB_ACCOUNTING_INTEGRITY')
        w.require(type(row['run_id'])is str and a._id(row['run_id']),'GITHUB_ACCOUNTING_INTEGRITY')
        w.time(row['at'])
    for s in b['stopped']:
        w.require(type(s)is str,'GITHUB_ACCOUNTING_INTEGRITY')
        if s.startswith('GITHUB_DEFER_UNTIL:'):w.time(s[len('GITHUB_DEFER_UNTIL:'):])
        else:w.require(re.fullmatch('sha256:[0-9a-f]{64}',s)is not None,'GITHUB_ACCOUNTING_INTEGRITY')
    return r


def proposal(subjects,*,workflow_id,**fields):
    base=a.proposal(subjects,**fields)['body']
    w.require(a._id(workflow_id),'WORKFLOW_ID')
    base.update(workflow_id=int(workflow_id),revocation='FRESH_WORKFLOW_STOP_BEFORE_EACH_EFFECT',
        configuration_scope='SUBJECT_SUBSET_THRESHOLDS_AND_INTERVAL_WITHIN_APPROVED_LIMITS',
        pilot_amendment=dict(scope='THIRTY_DAY_PRIVATE_MARKET_PILOT_ONLY',
            check_to_action_window='ONLY_THE_ALREADY_CHECKED_ACTION_MAY_START',
            emergency_stop='DISABLE_WORKFLOW_AND_SEPARATELY_CANCEL_ACTIVE_RUN; PENDING_UNTIL_RUN_ENDS',
            automatic_renewal=False),
        github_budget=dict(rest_per_rolling_hour=REST_CEILING,reservation_block=BLOCK,
            read_minimum_interval_ms=250,mutation_minimum_interval_ms=1000,
            bootstrap_scope='ONE_READ_ONLY_FIXED_REPOSITORY_GET_PER_AUTHENTICATED_WORKFLOW_ATTEMPT_NO_RETRY',
            bootstrap_accounting='SUCCESS_CHARGED_IN_FIRST_VERIFIED_BLOCK_ABANDONED_CALL_MAY_BE_UNJOURNALED',
            ceiling_scope='925_LEDGER_MANAGED_CALLS_NOT_A_HARD_AGGREGATE_BOUND_INCLUDING_ABANDONED_BOOTSTRAPS'))
    return w.sealed(PROPOSAL_KIND,base)


def check_proposal(record):
    r=w.verify(record,PROPOSAL_KIND);b=deepcopy(r['body'])
    try:
        workflow=b.pop('workflow_id');b.pop('pilot_amendment');b.pop('github_budget');b.pop('configuration_scope')
        b['revocation']='CLOSED_PR_NEGATIVE_OWNER_REVIEW_OR_SUSPEND_LABEL'
        old=a.check_proposal(w.sealed('market-operating-proposal-v1',b))['body']
        fields=dict(repository_id=old['storage']['repository_id'],issue=old['recipient']['issue'],
            issue_id=old['recipient']['issue_id'],release_commit=old['release_commit'],release_tree=old['release_tree'],
            validation_run=old['validation_run'],workflow_commit=old['workflow_commit'],workflow_blob=old['workflow_blob'],
            quota=old['quota'],effective_at=old['effective_at'],expires_at=old['expires_at'],
            retention_until=old['retention_until'],recovery_destination=old['recovery']['destination'],
            thresholds=old['thresholds'],overrides=old['overrides'],interval_days=old['interval_days'])
        w.require(r==proposal(old['subjects'],workflow_id=workflow,**fields),'PROPOSAL_SHAPE')
    except (KeyError,TypeError,ValueError):raise w.WatchlistError('PROPOSAL_SHAPE')from None
    return r


class RequestLedger:
    """Conservative write-ahead REST blocks, never a policy issuer.

    Current private repository metadata is required before the first write.
    One non-retried bootstrap GET per workflow attempt precedes accounting;
    success is charged in the first block, abandoned calls may be unjournaled.
    Every ledger-managed request has a confirmed reservation before dispatch.
    Lost/unused slots remain charged; blocks are never refunded.
    All market state still uses the standalone PrivateGitCheckpoint verifier.
    """
    def __init__(self,authority,claims):
        self.authority=authority;self.root=authority.boundary.root
        self.claims=deepcopy(claims);self.remaining=0;self.calls=[];self.last=None
        self.path=self.root/'operations/pilot-budget.json'
        self.invocation=w.identity('market-pilot-invocation-v1',{
            k:claims[k]for k in ('repository_id','run_id','run_attempt','jti','workflow_sha')})
        w.require(claims.get('repository_visibility')=='private','PRIVATE_WORKFLOW_REQUIRED')
        b=self._read()
        starts=[w.time(row['at'])for row in b['blocks']if row['run_id']==str(claims['run_id'])]
        self.authority.boundary.pilot_started=w.stamp(min(starts)if starts else a.utcnow())
    def git(self,*args,allow=False):
        from .watchlist_platform import git_environment
        try:p=subprocess.run(['git','-C',str(self.root),*args],env=git_environment(),capture_output=True,timeout=30)
        except Exception:raise w.WatchlistError('BUDGET_GIT_UNCERTAIN')from None
        w.require(allow or p.returncode==0,'BUDGET_GIT_FAILED')
        return p.returncode,p.stdout.decode('utf-8','strict').strip()
    def _read(self):
        self.authority.boundary.check_root(self.root)
        w.require(not(self.root/'operations').is_symlink()and not self.path.is_symlink(),'STORE_PATH')
        code,committed=self.git('show','HEAD:operations/pilot-budget.json',allow=True)
        if not self.path.exists():
            w.require(code!=0,'GITHUB_ACCOUNTING_INTEGRITY')
            return dict(repository_id=str(self.claims['repository_id']),blocks=[],stopped=[])
        try:
            raw=self.path.read_bytes();w.require(len(raw)<=131072,'GITHUB_ACCOUNTING_BUDGET')
            w.require(code==0 and raw==(committed+'\n').encode('utf-8'),'GITHUB_ACCOUNTING_INTEGRITY')
            r=accounting(json.loads(raw));w.require(raw==w.documents.owned(r),'GITHUB_ACCOUNTING_INTEGRITY')
            b=r['body'];w.require(set(b)=={'repository_id','blocks','stopped'}
                and b['repository_id']==str(self.claims['repository_id'])and len(b['blocks'])<=2048
                and len(b['stopped'])<=128,'GITHUB_ACCOUNTING_INTEGRITY')
            return b
        except (ValueError,UnicodeError,KeyError,TypeError):raise w.WatchlistError('GITHUB_ACCOUNTING_INTEGRITY')from None
    def _publish(self,b):
        w.require(getattr(self,'bootstrap_verified',False),'PRIVATE_DESTINATION_REQUIRED')
        accounting(w.sealed(CONTROL_KIND,b))
        w.require(self.git('config','--get','remote.origin.url')[1]=='https://github.com/'+a.REPOSITORY+'.git'
            and self.git('symbolic-ref','--short','HEAD')[1]=='market-state','GIT_DESTINATION_DRIFT')
        head=self.git('rev-parse','HEAD')[1]
        code,remote=self.git('ls-remote','--exit-code','origin','refs/heads/market-state',allow=True)
        w.require(code==0 and remote==head+'\trefs/heads/market-state','GIT_REVISION_CONFLICT')
        self.path.parent.mkdir(exist_ok=True)
        raw=w.documents.owned(w.sealed(CONTROL_KIND,b),limit=131072)
        if self.path.exists()and self.path.read_bytes()==raw:return
        temporary=self.path.with_suffix('.next');w.require(not temporary.is_symlink(),'STORE_PATH')
        with temporary.open('wb')as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,self.path)
        self.git('add','--','operations/pilot-budget.json')
        self.git('-c','user.name=MTG Lab Market Monitor','-c','user.email=market-monitor@users.noreply.github.com',
            'commit','-m','Reserve bounded pilot API accounting')
        target=self.git('rev-parse','HEAD')[1]
        self.git('push','origin','HEAD:refs/heads/market-state',allow=True)
        code,remote=self.git('ls-remote','--exit-code','origin','refs/heads/market-state',allow=True)
        w.require(code==0 and remote==target+'\trefs/heads/market-state','BUDGET_GIT_UNCERTAIN')
    def ensure(self,slots=1):
        self.authority.boundary.check_root(self.root)
        w.require(not any(s.startswith('GITHUB_DEFER_UNTIL:')and a.utcnow()<w.time(s[len('GITHUB_DEFER_UNTIL:'):])
            for s in self._read()['stopped']),'GITHUB_RESTRICTION_DEFER')
        if self.remaining<slots:
            with(self.root/'.git/market-pilot-budget.lock').open('a+b')as lock:
                try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:raise w.WatchlistError('RUN_ALREADY_ACTIVE')from None
                b=self._read();now=a.utcnow()
                w.require(all(w.time(x['at'])<=now for x in b['blocks']),'GITHUB_ACCOUNTING_CLOCK')
                used=sum(x['slots']for x in b['blocks']if(now-w.time(x['at'])).total_seconds()<3600)
                count=min(BLOCK,REST_CEILING-used);w.require(count>=slots,'GITHUB_REQUEST_BUDGET')
                b['blocks'].append(dict(at=w.stamp(now),slots=count,invocation=self.invocation,run_id=str(self.claims['run_id'])))
                self._publish(b);self.remaining=count
    def bootstrap_capacity(self):
        """Read-only refusal before the single explicitly excepted GET."""
        b=self._read();now=a.utcnow()
        w.require(all(w.time(x['at'])<=now for x in b['blocks']),'GITHUB_ACCOUNTING_CLOCK')
        w.require(not any(s.startswith('GITHUB_DEFER_UNTIL:')and now<w.time(s[len('GITHUB_DEFER_UNTIL:'):])
            for s in b['stopped']),'GITHUB_RESTRICTION_DEFER')
        used=sum(x['slots']for x in b['blocks']if(now-w.time(x['at'])).total_seconds()<3600)
        w.require(used<REST_CEILING,'GITHUB_REQUEST_BUDGET')
        return min(BLOCK,REST_CEILING-used)
    def charge_bootstrap(self):
        self.ensure();self.remaining-=1;self.last=self.authority.boundary.clock.elapsed
        self.calls.append(dict(method='GET',path='/repos/'+a.REPOSITORY,at=w.stamp(a.utcnow()),bootstrap=True))
    def reserve(self,method,path):
        self.ensure()
        clock=self.authority.boundary.clock
        interval=1 if method=='POST'else .25
        if self.last is not None:clock.sleep(max(0,interval-(clock.elapsed-self.last)))
        self.authority.boundary.check_root(self.root)
        self.remaining-=1;self.last=clock.elapsed
        self.calls.append(dict(method=method,path=path,at=w.stamp(a.utcnow())))
    def stopped(self,policy):return policy in self._read()['stopped']
    def stop(self,policy):
        b=self._read()
        if policy not in b['stopped']:b['stopped'].append(policy);self._publish(b)
    def restrict(self,status,headers):
        now=a.utcnow();delay=3600
        try:
            retry=headers.get('retry-after','');reset=headers.get('x-ratelimit-reset','')
            if retry:delay=max(delay,int(retry))
            if reset:delay=max(delay,int(reset)-int(now.timestamp()))
        except (ValueError,TypeError):delay=30*86400
        # No automatic same-run retries. A later invocation still needs fresh
        # Owner approval and source/destination evidence after this cooldown.
        delay=min(366*86400,max(3600,delay))
        self.stop('GITHUB_DEFER_UNTIL:'+w.stamp(now+timedelta(seconds=delay)))


class PilotAuthority(a.GitHubMarketAuthority):
    """Fresh signed admission; the only runtime stop source is workflow state.

    PR closure/negative review prevents next admission. Immediate current-run
    stopping requires workflow disablement and separate cancellation. A stop
    is latched locally and, where Git is available, durably for this policy.
    """
    def proposal_record(self,record):return check_proposal(record)
    def subject_claim(self,c):
        owner,repo=a.REPOSITORY.split('/')
        immutable=f"repo:{owner}@{a.OWNER_ID}/{repo}@{c['repository_id']}:ref:refs/heads/main"
        return super().subject_claim(c)or c['sub']==immutable
    def claims(self):
        c=super().claims()
        if not hasattr(self,'admission_claims'):
            w.require(not getattr(self,'bootstrap_attempted',False),'BOOTSTRAP_ALREADY_ATTEMPTED')
            self.bootstrap_attempted=True
            ledger=RequestLedger(self,c);capacity=ledger.bootstrap_capacity()
            # Owner-approved exception: no durable write precedes this one GET.
            # No retry on unavailable/lost response. A fresh runner may have no
            # durable charge for an abandoned bootstrap; never claim otherwise.
            repo=self.api.json('GET','https://api.github.com/repos/'+a.REPOSITORY)
            w.require(type(repo)is dict and repo.get('private')is True and str(repo.get('id'))==str(c['repository_id'])
                and str(repo.get('owner',{}).get('id'))==a.OWNER_ID,'PRIVATE_DESTINATION_REQUIRED')
            headers=self.api.response_headers
            try:
                remaining=int(headers['x-ratelimit-remaining']);reset=int(headers['x-ratelimit-reset'])
                w.require(remaining>=capacity and reset>a.utcnow().timestamp(),'BOOTSTRAP_QUOTA_UNAVAILABLE')
            except (KeyError,ValueError,TypeError):raise w.WatchlistError('BOOTSTRAP_QUOTA_UNAVAILABLE')from None
            w.require(a.utcnow().timestamp()<c['exp'],'PLATFORM_EXPIRED')
            ledger.bootstrap_verified=True
            ledger.charge_bootstrap()
            self.admission_claims=deepcopy(c);self.ledger=ledger;self.api.budget=ledger
        w.require(c==self.admission_claims,'PLATFORM_RUN_DRIFT')
        return c
    def get(self,path):
        result=super().get(path)
        if getattr(self,'collecting',False):self.admission_reads[path]=deepcopy(result)
        return result
    def verify(self):
        self.collecting=True;self.admission_reads={}
        try:record=super().verify()
        finally:self.collecting=False
        for path in('/pulls/'+str(self.policy_pr),'/pulls/'+str(self.policy_pr)+'/reviews?per_page=100',
                '/issues/'+str(self.policy_pr)+'/events?per_page=100'):
            w.require(self.get(path)==self.admission_reads[path],'INCONSISTENT_ADMISSION_EVIDENCE')
        b=record['body'];workflow=self.get('/actions/workflows/'+str(b['workflow_id']))
        self.workflow_check(workflow,b)
        result=w.sealed(POLICY_KIND,b)
        w.require(not self.ledger.stopped(result['record_id']),'POLICY_REVOKED')
        self.admitted=deepcopy(result);self.stopped=False;self.sequence=0
        self.invocation=self.ledger.invocation
        _ADMITTED[id(self)]=(self,self.invocation,deepcopy(result),deepcopy(self.admission_claims),
            self.boundary,self.boundary.root,self.source_root,self.ledger,self.boundary.pilot_started)
        return result
    def workflow_check(self,workflow,p):
        w.require(type(workflow)is dict and workflow.get('id')==p['workflow_id']
            and workflow.get('path')==a.WORKFLOW,'WORKFLOW_DRIFT')
        w.require(workflow.get('state')=='active','POLICY_REVOKED')
    def check(self,permit,*,root=None,config=None,action='storage'):
        registered=_ADMITTED.get(id(self))
        w.require(registered is not None and registered[0]is self and registered[1]==self.invocation
            and registered[2]==self.admitted==permit.record and registered[3]==self.admission_claims
            and registered[4]is self.boundary and registered[5]==self.boundary.root
            and registered[6]==self.source_root and registered[7]is self.ledger
            and registered[8]==self.boundary.pilot_started,'POLICY_APPROVAL_DRIFT')
        self.boundary.check_root(self.boundary.root if root is None else root)
        w.require(not self.stopped,'POLICY_REVOKED')
        p=permit.record['body'];now=a.utcnow()
        w.require(w.time(p['effective_at'])<=now<w.time(p['retention_until']),'RETENTION_EXPIRED')
        w.require(now.timestamp()<self.admission_claims['exp'],'PLATFORM_EXPIRED')
        if action in('acquire','deliver','observe','configure'):w.require(now<w.time(p['expires_at']),'POLICY_EXPIRED')
        if config is not None:
            b=w.check_config(config)['body']
            w.require(b['policy_id']==permit.record['record_id']and b['source_review_id']==p['source_review_id'],'POLICY_MISMATCH')
            w.require({s['subject_id']for s in b['subjects']}<=set(p['subject_ids'])
                and b['interval_days']>=p['interval_days'],'OUT_OF_POLICY')
        return deepcopy(p)
    def before_effect(self,permit,action,target,content):
        w.require(action in('acquire','deliver'),'PILOT_ACTION')
        p=self.check(permit,action=action)
        # Reserve enough REST capacity before the final stop read. No budget
        # checkpoint may intervene between that read and its dependent POST.
        self.ledger.ensure(2 if action=='deliver'else 1)
        head=self.ledger.git('rev-parse','HEAD')[1]
        code,remote=self.ledger.git('ls-remote','--exit-code','origin','refs/heads/market-state',allow=True)
        w.require(code==0 and remote==head+'\trefs/heads/market-state','GIT_PUSH_UNCERTAIN')
        raw=self.ledger.git('show','HEAD:operations/state.json')[1]
        state=w.verify(json.loads(raw),'market-operational-head-v1')['body']
        if action=='acquire':
            sid=w.check_subject(content['subject'])['subject_id']
            reserved=[(rid,r)for rid,r in state['runs'].items()
                if r.get('reservation_invocations',{}).get(sid)==self.invocation and not r['complete']]
            w.require(len(reserved)==1,'REQUEST_RESERVATION_REQUIRED')
            rid,run=reserved[0]
            reservation=w.identity('pilot-request-reservation-v1',dict(run=rid,subject=sid,attempt=run['attempts'][sid]))
        else:
            match=re.match(r'^<!-- mtglab-digest:(sha256:[0-9a-f]{64}) -->\n',content['body'])
            w.require(match is not None,'DURABLE_OUTBOX_REQUIRED');did=match[1]
            entry=state['outbox'].get(did,{})
            w.require(entry.get('status')=='DELIVERY_UNCERTAIN'and entry.get('dispatch_invocation')==self.invocation,'DURABLE_OUTBOX_REQUIRED')
            digest=w.verify(json.loads(self.ledger.git('show','HEAD:operations/records/'+did[7:]+'.json')[1]),'watchlist-digest-v1')
            w.require(content['body']=='<!-- mtglab-digest:'+did+' -->\n'+digest['body']['text'],'PILOT_EFFECT_BINDING')
            reservation=w.identity('pilot-delivery-intent-v1',dict(digest=did,attempt=entry['attempts']))
        w.require(reservation not in getattr(self,'consumed',set()),'PILOT_EFFECT_REPLAY')
        try:self.workflow_check(self.get('/actions/workflows/'+str(p['workflow_id'])),p)
        except w.WatchlistError as error:
            self.stopped=True
            # Unavailability aborts this invocation. Only observed revocation
            # terminally stops the policy; temporary errors may be rechecked
            # on a fresh, authenticated invocation after any cooldown.
            if error.code=='POLICY_REVOKED':self.ledger.stop(permit.record['record_id'])
            raise
        self.check(permit,action=action)
        self.sequence+=1
        result=w.sealed('market-pilot-effect-check-v1',dict(invocation=self.invocation,policy_id=permit.record['record_id'],
            action=action,target=target,content_sha256=hashlib.sha256(w.documents.owned(content)).hexdigest(),
            expected_revision=self.ledger.git('rev-parse','HEAD')[1],sequence=self.sequence))
        self.pending=result;self.pending_reservation=reservation
        return result
    def consume_effect(self,permit,evidence,action,target,content):
        self.check(permit,action=action)
        w.require(getattr(self,'pending',None)is evidence,'PILOT_EFFECT_BINDING')
        self.pending=None
        b=evidence['body']
        w.require(b['action']==action and b['target']==target
            and b['content_sha256']==hashlib.sha256(w.documents.owned(content)).hexdigest()
            and b['expected_revision']==self.ledger.git('rev-parse','HEAD')[1],'PILOT_EFFECT_BINDING')
        if not hasattr(self,'consumed'):self.consumed=set()
        self.consumed.add(self.pending_reservation)


def recovery(market,control,revision):
    """Versioned V3 pilot wrapper; historical V1 and V2 codecs stay unchanged."""
    from .watchlist_store import check_production_recovery,RECOVERY_BYTES
    market=check_production_recovery(market);control=accounting(control)
    w.require(a._sha(revision),'RECOVERY_REVISION')
    value=dict(kind='watchlist-pilot-recovery-v3',body=dict(market=market,accounting=control,revision=revision))
    raw=w.documents.owned(value,limit=RECOVERY_BYTES)
    value['record_id']='sha256:'+hashlib.sha256(raw).hexdigest()
    w.documents.owned(value,limit=RECOVERY_BYTES)
    return deepcopy(value)


def export_recovery(store):
    from .watchlist_store import WatchlistStore
    w.require(type(store)is WatchlistStore and type(store.permit.authority)is PilotAuthority,'PILOT_RECOVERY_AUTHORITY')
    ledger=store.permit.authority.ledger
    return recovery(store.export_production(),w.sealed(CONTROL_KIND,ledger._read()),ledger.git('rev-parse','HEAD')[1])


def restore_recovery(store,value,*,expected_id):
    from .watchlist_store import WatchlistStore
    w.require(type(store)is WatchlistStore and type(store.permit.authority)is PilotAuthority,'PILOT_RECOVERY_AUTHORITY')
    w.require(type(value)is dict and set(value)=={'kind','body','record_id'}and value['kind']=='watchlist-pilot-recovery-v3','RECOVERY_KIND')
    w.require(value['record_id']==expected_id,'RECOVERY_EXPECTED_ID')
    b=value['body'];w.require(type(b)is dict and set(b)=={'market','accounting','revision'},'RECOVERY_SHAPE')
    w.require(value==recovery(b['market'],b['accounting'],b['revision']),'RECOVERY_INTEGRITY')
    ledger=store.permit.authority.ledger;old=accounting(b['accounting'])['body'];current=ledger._read()
    w.require(old['repository_id']==current['repository_id'],'RECOVERY_DESTINATION')
    w.require(b['market']['body']['policy_id']==store.permit.record['record_id'],'RECOVERY_POLICY')
    merged=deepcopy(current)
    # Preserve multiplicity: equal-looking reserved blocks are still separate
    # charges. A recovery package must not collapse them into a set.
    from collections import Counter
    seen=Counter();retained=Counter(json.dumps(row,sort_keys=True)for row in merged['blocks'])
    for row in old['blocks']:
        key=json.dumps(row,sort_keys=True);seen[key]+=1
        if seen[key]>retained[key]:merged['blocks'].append(row)
    merged['stopped']=sorted(set(old['stopped'])|set(current['stopped']))
    w.require(store.permit.record['record_id']not in merged['stopped'],'POLICY_REVOKED')
    w.require(not(store.root/'state.json').exists(),'RESTORE_REQUIRES_EMPTY_STORE')
    # First retain conservative quota/revocation evidence, never roll it back.
    # A later invalid market head can leave only harmless conservative charges.
    ledger._publish(merged);ledger.remaining=0
    store.restore_production(b['market'])
