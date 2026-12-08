"""Exact-ID selection shared by native isolated and verified production transports."""
from copy import deepcopy
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import re
import ssl
import tempfile
import time as clocks

from . import watchlist as w

RESPONSE_BYTES=65536
MAX_ATTEMPTS=3
RUN_SECONDS=600


class SyntheticClock:
    def __init__(self,now): self.now=w.time(w.stamp(now));self.elapsed=0.0
    def sleep(self,seconds):
        w.require(type(seconds) in (int,float) and 0<=seconds<=600,'CLOCK_BUDGET')
        self.now+=timedelta(seconds=seconds);self.elapsed+=seconds


class IsolatedMarketBoundary:
    """Actual temporary-directory lifetime capability, explicitly nonproduction.

    Production issuance is intentionally unavailable. Neither configuration,
    serialized policy nor caller credentials can manufacture live authority.
    """
    def __init__(self,temporary,clock):
        w.require(type(temporary) is tempfile.TemporaryDirectory and temporary._finalizer.alive,'ISOLATED_BOUNDARY')
        w.require(type(clock) is SyntheticClock,'ISOLATED_CLOCK')
        self.temporary=temporary;self.root=Path(temporary.name).resolve();self.clock=clock;self.revoked=False
        self._policies={}

    def authorize(self,subjects,*,days=7,interval_days=1):
        self.check_root(self.root)
        w.require(type(days) is int and 1<=days<=30,'POLICY_PERIOD')
        checked=[w.check_subject(s) for s in subjects]
        w.require(10<=len(checked)<=25 and len({s['subject_id'] for s in checked})==len(checked),'POLICY_SUBJECTS')
        w.require(type(interval_days) is int and 1<=interval_days<=7,'INTERVAL')
        record=w.sealed('isolated-market-operating-policy-v1',dict(scope='ISOLATED_SYNTHETIC_ONLY',
            provider='scryfall',method='GET /cards/{id}',source_review_id=w.SOURCE_REVIEW,
            subject_ids=sorted(s['subject_id'] for s in checked),permitted_fields=list(w.FIELDS),
            transient_mixed_decoding=True,requests_per_second=1,max_attempts=3,max_daily_attempts=75,
            endpoint_quota='SYNTHETIC_ONLY_LIVE_QUOTA_UNVERIFIED',interval_days=interval_days,
            storage='TEMPORARY_BOUNDARY_ONLY',recipient=dict(repository='isolated/operations',private=True,issue=1),
            retention='NO_DELETION_SYNTHETIC_PILOT',recovery='SYNTHETIC_RECORDS_ONLY',
            effective_at=w.stamp(self.clock.now),expires_at=w.stamp(self.clock.now+timedelta(days=days)),
            revocation='NATIVE_BOUNDARY_REVOCATION_OR_TEMPORARY_LIFETIME_END'))
        permit=object.__new__(OperatingPermit)
        permit.boundary=self;permit.record=deepcopy(record)
        self._policies[record['record_id']]=deepcopy(record)
        return permit

    def check_root(self,root):
        w.require(self.temporary._finalizer.alive and self.root==Path(self.temporary.name).resolve()
            and self.root.is_dir() and Path(root).resolve()==self.root,'ISOLATED_BOUNDARY')
        w.require(not self.revoked,'POLICY_REVOKED')


class OperatingPermit:
    def __init__(self,*args,**kwargs):raise w.WatchlistError('NATIVE_PERMIT_REQUIRED')
    def check(self,*,root=None,config=None):
        b=self.boundary;b.check_root(b.root if root is None else root)
        w.require(type(b) is IsolatedMarketBoundary and b._policies.get(self.record['record_id'])==self.record,'POLICY_INTEGRITY')
        p=self.record['body'];now=b.clock.now
        w.require(w.time(p['effective_at'])<=now<w.time(p['expires_at']),'POLICY_EXPIRED')
        if config is not None:
            c=w.check_config(config)['body']
            w.require(c['policy_id']==self.record['record_id'] and c['source_review_id']==p['source_review_id'],'POLICY_MISMATCH')
            w.require({s['subject_id'] for s in c['subjects']}<=set(p['subject_ids']) and c['interval_days']>=p['interval_days'],'OUT_OF_POLICY')
        return deepcopy(p)


def require_permit(permit,**kwargs):
    if type(permit) is OperatingPermit:
        kwargs.pop('action',None)
        return permit.check(**kwargs)
    from .watchlist_authority import ProductionPermit
    w.require(type(permit) is ProductionPermit,'NATIVE_PERMIT_REQUIRED')
    return permit.check(**kwargs)


class SyntheticHTTP:
    """Only static original fixture responses; no callbacks, sockets or delegation."""
    def __init__(self,boundary,responses):
        w.require(type(boundary) is IsolatedMarketBoundary,'ISOLATED_BOUNDARY')
        self.boundary=boundary;self.responses=deepcopy(responses);self.requests=[]
    def request(self,request):
        self.boundary.check_root(self.boundary.root);self.requests.append(deepcopy(request))
        queue=self.responses.get(request['subject']['provider_printing_id'],[])
        if not queue:return (503,b'',{})
        response=queue.pop(0) if len(queue)>1 else queue[0]
        return deepcopy(response)


def request_document(s):
    s=w.check_subject(s)
    context=ssl.create_default_context();context.minimum_version=ssl.TLSVersion.TLSv1_2
    return dict(method='GET',url='https://api.scryfall.com/cards/'+s['provider_printing_id'],
        headers={'User-Agent':'MTGLab-Watchlist/1.0 (+https://github.com/IDontFeelNone/MTG-Lab)',
                 'Accept':'application/json'},subject=s,tls_minimum=context.minimum_version.name,
        response_byte_limit=RESPONSE_BYTES)


def _decode(raw):
    w.require(type(raw) is bytes and len(raw)<=RESPONSE_BYTES,'RESPONSE_BUDGET')
    def pairs(items):
        result={}
        for key,value in items:
            w.require(key not in result,'MALFORMED_RESPONSE');result[key]=value
        return result
    try:
        value=json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,
            parse_constant=lambda _: (_ for _ in ()).throw(w.WatchlistError('MALFORMED_RESPONSE')))
        w.require(type(value) is dict,'MALFORMED_RESPONSE')
        return value
    except (ValueError,UnicodeError,RecursionError):raise w.WatchlistError('MALFORMED_RESPONSE') from None


def minimize(raw,s,now,policy_id):
    """Only explicit selected fields survive. Never expose decoder/source errors."""
    s=w.check_subject(s)
    digest=hashlib.sha256(raw).hexdigest() if type(raw) is bytes and len(raw)<=RESPONSE_BYTES else None
    try:
        d=_decode(raw)
        w.require(d.get('object')=='card' and d.get('id')==s['provider_printing_id'],'IDENTITY_MISMATCH')
        w.require(d.get('lang')==s['language'],'LANGUAGE_MISMATCH')
        w.require(type(d.get('finishes')) is list and s['finish'] in d['finishes'],'UNSUPPORTED_FINISH')
        projection={}
        for key in ('name','set','collector_number'):
            value=d.get(key)
            if type(value) is str and len(value)<=120 and value.isprintable():projection[key]=value
        uri=d.get('scryfall_uri')
        if type(uri) is str and len(uri)<=160 and re.fullmatch(r'https://scryfall\.com/card/[A-Za-z0-9._%~/-]+',uri):
            projection['source_permalink']=uri
        prices=d.get('prices');field=w.PRICE_FIELDS[s['finish']]
        state='ABSENT_PRICE' if type(prices) is not dict or field not in prices else 'NULL_PRICE' if prices[field] is None else 'PRICED'
        if state=='PRICED':
            try:projection['price']=w.money(prices[field])
            except w.WatchlistError:state='MALFORMED_PRICE'
        projection.setdefault('price',None)
    except w.WatchlistError as error:
        state=error.code if error.code in w.OBSERVATION_STATES else 'MALFORMED_RESPONSE';projection={}
    return w.observation(s,state=state,retrieved_at=now,policy_id=policy_id,source_digest=digest,projection=projection)


class ScryfallWatchlistService:
    def __init__(self,permit,transport):
        require_permit(permit)
        from .watchlist_authority import ProductionPermit
        from .watchlist_platform import ScryfallHTTPS
        approved=(type(permit)is OperatingPermit and type(transport)is SyntheticHTTP) or (type(permit)is ProductionPermit and type(transport)is ScryfallHTTPS)
        w.require(approved and transport.boundary is permit.boundary,'OFFLINE_TRANSPORT_REQUIRED')
        self.permit=permit;self.transport=transport;self.last_request=None
    def collect(self,s,*,started,begin_attempt):
        # begin_attempt is the store-owned request-budget commit, never authority.
        policy=require_permit(self.permit,action='acquire');s=w.check_subject(s)
        w.require(s['subject_id'] in policy['subject_ids'],'OUT_OF_POLICY')
        clock=self.permit.boundary.clock
        for attempt in range(MAX_ATTEMPTS):
            require_permit(self.permit,action='acquire')
            if self.last_request is not None:clock.sleep(max(0,policy.get('minimum_interval_ms',1000)/1000-(clock.elapsed-self.last_request)))
            w.require(clock.elapsed-started<RUN_SECONDS,'RUN_BUDGET')
            begin_attempt();self.last_request=clock.elapsed
            require_permit(self.permit,action='acquire')
            w.require(clock.elapsed-started<RUN_SECONDS,'RUN_BUDGET')
            try:status,raw,headers=self.transport.request(request_document(s))
            except w.WatchlistError:raise
            except Exception:raise w.WatchlistError('TRANSPORT_FIXTURE_FAILURE') from None
            require_permit(self.permit,action='acquire')
            w.require(clock.elapsed-started<RUN_SECONDS,'RUN_BUDGET')
            if status==429:return w.observation(s,state='RATE_LIMITED',retrieved_at=clock.now,policy_id=self.permit.record['record_id'])
            if status in (401,403):return w.observation(s,state='RESTRICTED',retrieved_at=clock.now,policy_id=self.permit.record['record_id'])
            if status in (408,500,502,503,504) and attempt+1<MAX_ATTEMPTS:
                clock.sleep(2**attempt);continue
            if status!=200:return w.observation(s,state='RETRIEVAL_FAILED',retrieved_at=clock.now,policy_id=self.permit.record['record_id'])
            content_type=headers.get('Content-Type','application/json') if type(headers) is dict else ''
            if content_type.split(';')[0].strip()!='application/json':return w.observation(s,state='MALFORMED_RESPONSE',retrieved_at=clock.now,policy_id=self.permit.record['record_id'])
            return minimize(raw,s,clock.now,self.permit.record['record_id'])
        raise w.WatchlistError('ATTEMPT_BUDGET')


def live_operation(*args,**kwargs):
    """Historical entry point remains disabled; production needs verified context."""
    raise w.WatchlistError('LIVE_DISABLED_REQUIRES_SEPARATE_OPERATING_AUTHORITY')
