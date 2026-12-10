"""One acquisition-to-readback lifecycle with closed, verified transport choices."""
from copy import deepcopy
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import sys

from . import watchlist as w
from .watchlist_service import (IsolatedMarketBoundary,OperatingPermit,ScryfallWatchlistService,
                               require_permit,live_operation)
from .watchlist_store import WatchlistStore,implementation_identity


def github_request_document(method,recipient,body=None):
    """Exact REST adapter specification; no credentials or network invocation."""
    w.require(method in ('GET','POST') and recipient==dict(repository='isolated/operations',private=True,issue=1),'PRIVATE_DESTINATION_REQUIRED')
    request=dict(method=method,url='https://api.github.com/repos/'+recipient['repository']+'/issues/1/comments',
        headers={'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28',
            'User-Agent':'MTGLab-Watchlist/1.0'},scope='ISOLATED_SYNTHETIC_ONLY')
    if method=='POST':
        w.require(type(body) is str and len(body.encode())<=32768,'DIGEST_BUDGET')
        request['json']={'body':body}
    return request


class SyntheticGitHub:
    """Durable isolated remote fixture, independent of the application's state."""
    def __init__(self,boundary):
        w.require(type(boundary) is IsolatedMarketBoundary,'ISOLATED_BOUNDARY')
        self.boundary=boundary;self.path=boundary.root/'remote-comments.json';self.mode='OK';self.posts=0;self.requests=[]
        self.repository=dict(repository='isolated/operations',private=True,issue=1)
    def comments(self):
        self.boundary.check_root(self.boundary.root)
        w.require(self.path==self.boundary.root/'remote-comments.json' and not self.path.is_symlink(),'DELIVERY_PATH')
        self.requests.append(github_request_document('GET',self.repository))
        if self.mode=='READ_FAILURE':raise w.WatchlistError('DELIVERY_READ_FAILED')
        if not self.path.exists():return []
        w.require(self.path.stat().st_size<=1048576,'DELIVERY_SCAN_BUDGET')
        try:rows=json.loads(self.path.read_text())
        except (ValueError,UnicodeError):raise w.WatchlistError('DELIVERY_READ_FAILED') from None
        w.require(type(rows) is list and len(rows)<=128,'DELIVERY_SCAN_BUDGET')
        for row in rows:
            w.require(type(row) is dict and set(row)=={'id','body'} and type(row['id']) is int
                and row['id']>0 and type(row['body']) is str and len(row['body'].encode())<=32768,'DELIVERY_READ_FAILED')
        return rows
    def post(self,body):
        self.boundary.check_root(self.boundary.root)
        if self.mode=='FAIL_BEFORE':raise w.WatchlistError('DEFINITE_DELIVERY_FAILURE')
        self.requests.append(github_request_document('POST',self.repository,body))
        rows=self.comments();comment=dict(id=len(rows)+1,body=body);rows.append(comment)
        self.path.write_bytes(w.documents.owned(rows));self.posts+=1
        if self.mode=='TIMEOUT_AFTER':raise w.WatchlistError('AMBIGUOUS_DELIVERY')
        if self.mode=='TAMPER_READBACK':
            rows[-1]['body']+=' tampered';self.path.write_bytes(w.documents.owned(rows))
        return comment['id']


class GitHubIssueDelivery:
    def __init__(self,permit,transport):
        require_permit(permit)
        from .watchlist_authority import ProductionPermit
        from .watchlist_platform import GitHubREST
        approved=(type(permit)is OperatingPermit and type(transport)is SyntheticGitHub) or (type(permit)is ProductionPermit and type(transport)is GitHubREST)
        w.require(approved and transport.boundary is permit.boundary,'OFFLINE_DELIVERY_REQUIRED')
        self.permit=permit;self.transport=transport
    def find(self,digest):
        policy=require_permit(self.permit,action='deliver')
        w.require(self.transport.repository==policy['recipient'],'PRIVATE_DESTINATION_REQUIRED')
        b=w.verify(digest,'watchlist-digest-v1')['body']
        w.require(b['policy_id']==self.permit.record['record_id'],'DELIVERY_POLICY_MISMATCH')
        rows=self.transport.comments()
        w.require(len(rows)<=128,'DELIVERY_SCAN_BUDGET')
        marker='<!-- mtglab-digest:'+digest['record_id']+' -->'
        found=[r for r in rows if marker in r.get('body','')]
        w.require(len(found)<=1,'DELIVERY_UNCERTAIN')
        if not found:return None
        expected=marker+'\n'+b['text']
        w.require(found[0]['body']==expected,'DELIVERY_UNCERTAIN')
        from .watchlist_authority import ProductionPermit
        from .watchlist_pilot import PilotAuthority
        if type(self.permit)is ProductionPermit and type(self.permit.authority)is PilotAuthority:
            self.transport.readback(found[0])
        return w.sealed('watchlist-delivery-receipt-v1',dict(digest_id=digest['record_id'],comment_id=found[0]['id'],
            body_sha256=hashlib.sha256(expected.encode()).hexdigest(),recipient=policy['recipient'],
            status='ISSUE_READBACK_CONFIRMED',email_arrival='NOT_ESTABLISHED',scope=policy['scope']))
    def deliver(self,digest,*,uncertain=False):
        found=self.find(digest)
        if found:return found
        w.require(not uncertain,'DELIVERY_UNCERTAIN')
        self.transport.post('<!-- mtglab-digest:'+digest['record_id']+' -->\n'+digest['body']['text'])
        found=self.find(digest)
        w.require(found is not None,'DELIVERY_UNCERTAIN')
        return found


class WatchlistMonitor:
    def __init__(self,store,service,delivery):
        w.require(type(store) is WatchlistStore and type(service) is ScryfallWatchlistService and
            type(delivery) is GitHubIssueDelivery,'NATIVE_COMPONENTS_REQUIRED')
        w.require(store.permit is service.permit is delivery.permit,'POLICY_MISMATCH')
        self.store=store;self.service=service;self.delivery=delivery;self.permit=store.permit

    def _deliver(self,state):
        for did,entry in sorted(state['outbox'].items()):
            digest=self.store.read(entry['record_id'])
            w.require(did==digest['record_id'],'OUTBOX_INTEGRITY')
            if entry['status']=='DELIVERED':
                if getattr(self,'pilot',False):continue # Retained receipt is historical, not a live availability claim.
                receipt=self.delivery.find(digest)
                w.require(receipt is not None and receipt['record_id']==entry['receipt'],'DELIVERY_RECEIPT_DRIFT')
                continue
            if entry['attempts']>=3 and entry['status']!='DELIVERY_UNCERTAIN':continue
            if getattr(self,'pilot',False):
                if self.delivery_remaining==0:break
                self.delivery_remaining-=1
            uncertain=entry['status']=='DELIVERY_UNCERTAIN'
            # Durable intent BEFORE external side effect; a lost response is
            # uncertain on restart, never evidence that posting failed.
            entry.update(status='DELIVERY_UNCERTAIN',attempts=entry['attempts']+1)
            if getattr(self,'pilot',False):entry['dispatch_invocation']=self.permit.authority.invocation
            self.store.commit(state)
            try:
                receipt=self.delivery.deliver(digest,uncertain=uncertain)
            except w.WatchlistError as error:
                entry['status']='FAILED' if error.code=='DEFINITE_DELIVERY_FAILURE' else 'DELIVERY_UNCERTAIN'
                entry['diagnostic']=error.code;self.store.commit(state);continue
            self.store.put(receipt)
            if getattr(self,'pilot',False):self.store.checkpoint.publish()
            entry.update(status='DELIVERED',receipt=receipt['record_id'],diagnostic=None)
            # The exact source records in the confirmed digest advance baseline.
            for sid,rid in digest['body']['advance_baselines'].items():
                new=w.check_observation(self.store.read(rid))
                old=self.store.read(state['material'][sid]) if sid in state['material'] else None
                if old is None or w.time(new['body']['retrieved_at'])>=w.time(old['body']['retrieved_at']):state['material'][sid]=rid
            self.store.commit(state)

    def run(self):
        require_permit(self.permit,action='observe')
        from .watchlist_authority import ProductionPermit
        from .watchlist_pilot import PilotAuthority
        self.pilot=type(self.permit)is ProductionPermit and type(self.permit.authority)is PilotAuthority
        self.delivery_remaining=2
        with self.store.locked():
            state=self.store.state();w.require(bool(state['configs']),'NO_CONFIGURATION')
            config=self.store.read(state['configs'][-1]);policy=require_permit(self.permit,config=config)
            self._deliver(state)
            c=config['body'];clock=self.permit.boundary.clock;started=clock.elapsed
            require_permit(self.permit,config=config)
            today=clock.now.date();window=str(today.toordinal()//c['interval_days'])
            implementation=implementation_identity()
            rid=w.identity('watchlist-run-v1',dict(config=config['record_id'],policy=self.permit.record['record_id'],window=window,implementation=implementation))
            incomplete=any(not previous['complete'] for previous in state['runs'].values())
            now=w.stamp(clock.now)
            if state['last_run']:w.require(w.time(now)>=w.time(state['last_run']),'TIMESTAMP_ORDER')
            if rid in state['runs'] and state['runs'][rid]['complete']:
                self.store.commit(state)
                return dict(run_id=rid,status='REUSED_COMPLETE_RUN',outbox=deepcopy(state['outbox']),live=policy['scope']!='ISOLATED_SYNTHETIC_ONLY')
            if state['last_run'] and (today-w.time(state['last_run']).date()).days<c['interval_days']:
                return dict(status='NO_ACQUISITION_NOT_DUE',config_id=config['record_id'],
                    next_monitoring_on=(w.time(state['last_run']).date()+timedelta(days=c['interval_days'])).isoformat(),
                    outbox=deepcopy(state['outbox']),live=policy['scope']!='ISOLATED_SYNTHETIC_ONLY')
            w.require(rid in state['runs'] or len(state['runs'])<policy.get('max_windows',64),'PILOT_WINDOW_BUDGET')
            run=state['runs'].setdefault(rid,dict(config=config['record_id'],window=window,observations={},attempts={},receipts=[],complete=False))
            health=[]
            if incomplete:health.append('INTERRUPTED_RUN_RETAINED_RESULTS_AVAILABLE')
            if state['last_success']:
                gap=(clock.now-w.time(state['last_success'])).total_seconds()
                if gap>c['interval_days']*86400*1.5:health.append('STALE_COLLECTION')
            gap=(clock.now-w.time(state['last_run'] or c['created_at'])).total_seconds()
            if gap>c['interval_days']*86400+7200:health.append('MISSED_OR_LATE_WINDOW')
            if any(e['status']!='DELIVERED' for e in state['outbox'].values()):health.append('DELIVERY_PENDING_FAILED_OR_UNCERTAIN')
            preceding=[self.store.read(x)['body'] for r in state['runs'].values() for x in r['receipts'][-1:]]
            if preceding and max(preceding,key=lambda r:r['collected_at'])['acquisition_status']!='SUCCESS':
                health.append('PRIOR_ACQUISITION_FAILURE')
            deferred=state['acquisition_restriction'] is not None
            if deferred:health.append('PROVIDER_RESTRICTION_REQUIRES_REVIEW')
            for s in c['subjects']:
                sid=s['subject_id']
                if sid in run['observations']:continue
                require_permit(self.permit,config=config)
                # Reuse a committed same-day result across config revisions.
                prior=next((self.store.read(x) for x in reversed(state['observations'])
                    if self.store.read(x)['body']['subject']==s and self.store.read(x)['body']['retrieved_at'][:10]==now[:10]
                    and self.store.read(x)['body']['policy_id']==c['policy_id']),None)
                if prior is not None:obs=prior
                elif deferred:obs=w.observation(s,state='DEFERRED',retrieved_at=clock.now,policy_id=c['policy_id'])
                else:
                    def begin_attempt():
                        used=run['attempts'].get(sid,0)
                        w.require(used<3,'ATTEMPT_BUDGET')
                        if state['last_request']:
                            clock.sleep(max(0,policy.get('minimum_interval_ms',1000)/1000-(clock.now-w.time(state['last_request'])).total_seconds()))
                        day=w.stamp(clock.now)[:10];n=state['attempts'].get(day,0)
                        w.require(n<policy['max_daily_attempts'],'DAILY_REQUEST_BUDGET');state['attempts'][day]=n+1
                        run['attempts'][sid]=used+1
                        if self.pilot:run.setdefault('reservation_invocations',{})[sid]=self.permit.authority.invocation
                        state['last_request']=w.stamp(clock.now);self.store.commit(state)
                    try:obs=self.service.collect(s,started=started,begin_attempt=begin_attempt)
                    except w.WatchlistError as error:
                        if error.code!='ATTEMPT_BUDGET':raise
                        obs=w.observation(s,state='RETRIEVAL_FAILED',retrieved_at=clock.now,policy_id=c['policy_id'])
                self.store.put(obs)
                if obs['record_id'] not in state['observations']:state['observations'].append(obs['record_id'])
                run['observations'][sid]=obs['record_id']
                if obs['body']['state'] in ('RATE_LIMITED','RESTRICTED'):
                    deferred=True;state['acquisition_restriction']=dict(policy_id=c['policy_id'],state=obs['body']['state'],observed_at=obs['body']['retrieved_at'])
                self.store.commit(state)
            retained=[self.store.read(x) for x in state['observations']]
            priced_history={}
            for item in retained:
                if item['body']['state']=='PRICED':priced_history.setdefault(item['body']['subject']['subject_id'],[]).append(item)
            comparisons=[];advance={};text=['MTG Lab — private market watchlist',
                'Monitoring UTC date: '+now[:10]+' | interval '+str(c['interval_days'])+' day(s)',
                'Evaluated '+now+' | '+str(len(run['observations']))+'/'+str(len(c['subjects']))+' subjects',
                'Provider price-update time: unknown; retrieval is not a provider update.']
            priced=0;valid=0
            for s in c['subjects']:
                sid=s['subject_id'];obs=self.store.read(run['observations'][sid]);b=obs['body']
                # Retained priced evidence from an interrupted earlier window is
                # still a successful observation, even without a completed digest.
                old=next((r for r in reversed(priced_history.get(sid,[])) if r['record_id']!=obs['record_id']
                    and w.time(r['body']['retrieved_at'])<=w.time(b['retrieved_at'])),None)
                baseline=self.store.read(state['material'][sid]) if sid in state['material'] else None
                threshold=c['overrides'].get(sid,c['thresholds'])
                previous=w.compare(obs,old,threshold);material=w.compare(obs,baseline,threshold)
                comparisons.append(dict(subject_id=sid,observation_id=obs['record_id'],previous=previous,material=material,threshold=threshold))
                label=w.mobile_text(b['projection'].get('name',s['provider_printing_id']))
                text.append(label+' | '+s['finish']+'/'+s['language']+' | '+b['state']+' | USD '+str(b['price']))
                if b['state']=='PRICED':
                    priced+=1;state['previous'][sid]=obs['record_id']
                    if baseline is None or material['material']:advance[sid]=obs['record_id']
                    text.append('Previous: '+str(old['body']['price'] if old else None)+'; material baseline: '+str(baseline['body']['price'] if baseline else None))
                    text.append('Changes: '+str(previous.get('absolute_change'))+' USD / '+str(previous.get('percentage_change'))+'%; material '+str(material.get('absolute_change'))+' USD / '+str(material.get('percentage_change'))+'%; significant='+str(material['material']))
                    text.append('Reference dates: '+str(previous.get('reference_time'))+' / '+str(material.get('reference_time')))
                if b['state'] in ('PRICED','NULL_PRICE','ABSENT_PRICE'):valid+=1
                else:
                    prior_success=next((self.store.read(x)['body'] for x in reversed(state['observations'])
                        if self.store.read(x)['body']['subject']==s and self.store.read(x)['body']['state'] in ('PRICED','NULL_PRICE','ABSENT_PRICE')),None)
                    if prior_success is None:text.append('Health: NO_SUCCESSFUL_COLLECTION')
                    elif (clock.now-w.time(prior_success['retrieved_at'])).total_seconds()>c['interval_days']*86400*1.5:
                        text.append('Health: STALE_SUBJECT_COLLECTION; last success '+prior_success['retrieved_at'])
                text.append(b['projection'].get('source_permalink',b['source_url']))
            health.append('PROVIDER_UPDATE_TIME_UNKNOWN')
            acquisition='SUCCESS' if valid==len(c['subjects']) else 'FAILED' if not valid else 'PARTIAL'
            text+=['Acquisition: '+acquisition+' | valid collections '+str(valid)+'/'+str(len(c['subjects']))+' | priced '+str(priced),
                'Health: '+', '.join(health),
                'Source: Scryfall. Informational daily reference prices, not offers or purchase advice.',
                'MTG Lab is not endorsed by Scryfall or Wizards of the Coast. Email arrival is not established by issue readback.']
            body='\n'.join(text);w.require(len(body.encode())<=32768,'DIGEST_BUDGET')
            digest=w.sealed('watchlist-digest-v1',dict(config_id=config['record_id'],configuration_id=c['configuration_id'],
                implementation_id=implementation,policy_id=c['policy_id'],run_id=rid,
                window=window,observations=sorted(run['observations'].values()),comparisons=comparisons,health=health,
                acquisition_status=acquisition,advance_baselines=advance,text=body,scope=policy['scope']))
            self.store.put(digest)
            state['outbox'].setdefault(digest['record_id'],dict(record_id=digest['record_id'],status='PENDING',attempts=0,receipt=None))
            receipt=w.sealed('watchlist-run-receipt-v1',dict(run_id=rid,config_id=config['record_id'],implementation_id=implementation,policy_id=c['policy_id'],
                collected_at=now,acquisition_status=acquisition,priced_subjects=priced,digest_id=digest['record_id'],health=health,
                elapsed_seconds=str(clock.elapsed-started),live=policy['scope']!='ISOLATED_SYNTHETIC_ONLY'))
            self.store.put(receipt);run['receipts'].append(receipt['record_id']);run['complete']=True
            state['last_run']=now
            if acquisition=='SUCCESS':state['last_success']=now
            self.store.commit(state);self._deliver(state)
            return dict(run_id=rid,status=acquisition,digest_id=digest['record_id'],outbox=deepcopy(state['outbox']),live=policy['scope']!='ISOLATED_SYNTHETIC_ONLY')


def parse_subject_form(text):
    w.require(type(text) is str and len(text.encode())<=8192,'CONFIGURATION_BUDGET')
    rows=[]
    for line in text.splitlines():
        if not line.strip():continue
        fields=line.strip().split(',');w.require(len(fields)==3,'SUBJECT_FORM')
        rows.append(w.subject(*[x.strip() for x in fields]))
    w.require(10<=len(rows)<=25 and len({s['subject_id'] for s in rows})==len(rows),'WATCHLIST_COUNT')
    return rows


def main():
    try:live_operation()
    except w.WatchlistError as error:
        print(json.dumps(dict(status='BLOCKED',code=error.code,live_acquisition=False,delivery=False)))
        return 2


if __name__=='__main__':sys.exit(main())
