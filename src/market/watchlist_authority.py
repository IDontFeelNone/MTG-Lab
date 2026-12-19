"""Market-only platform proof: a workflow identity is never a policy approval."""
from copy import deepcopy
from datetime import datetime,timezone
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

import jwt
from . import watchlist as w

ISSUER='https://token.actions.githubusercontent.com'
AUDIENCE='mtg-lab:private-market-operation'
JWKS=ISSUER+'/.well-known/jwks'
OWNER_ID='310046194'
REPOSITORY='IDontFeelNone/MTG-Lab-Operations'
PUBLIC_REPOSITORY='IDontFeelNone/MTG-Lab'
WORKFLOW='.github/workflows/private-market-watchlist.yml'
POLICY_VERSION='github-market-operating-policy-v1'
REQUIRED_CLAIMS=('iss','aud','sub','iat','nbf','exp','jti','repository','repository_id',
    'repository_owner_id','actor_id','ref','sha','workflow_ref','workflow_sha','run_id','run_attempt','event_name','runner_environment')
_PERMITS={}


def utcnow():return datetime.now(timezone.utc)


def blob_id(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def _sha(v):return type(v) is str and re.fullmatch('[0-9a-f]{40}',v)


def _id(v):return type(v) in (str,int) and re.fullmatch('[1-9][0-9]*',str(v))


def proposal(subjects,*,repository_id,issue,issue_id,release_commit,release_tree,validation_run,
        workflow_commit,workflow_blob,quota,effective_at,expires_at,retention_until,
        recovery_destination,thresholds=None,overrides=None,interval_days=1):
    """Data only. The Owner reviews these exact immutable bytes, not a flag."""
    checked=[w.check_subject(s) for s in subjects]
    w.require(10<=len(checked)<=25 and len({s['subject_id'] for s in checked})==len(checked),'POLICY_SUBJECTS')
    w.require(all(_id(x) for x in (repository_id,issue,issue_id,validation_run)),'PLATFORM_ID')
    w.require(all(_sha(x) for x in (release_commit,release_tree,workflow_commit,workflow_blob)),'RELEASE_ID')
    start,end,retained=map(w.time,(effective_at,expires_at,retention_until))
    w.require(0<(end-start).total_seconds()<=30*86400 and end<=retained and (retained-start).total_seconds()<=366*86400,'POLICY_PERIOD')
    w.require(type(recovery_destination) is str and 1<=len(recovery_destination)<=160 and recovery_destination.isprintable(),'RECOVERY_DESTINATION')
    cfg=w.configuration(checked,policy_id='sha256:'+'0'*64,now=start,interval_days=interval_days,
        global_thresholds=thresholds,overrides=overrides)['body']
    return w.sealed('market-operating-proposal-v1',dict(
        purpose='OBSERVE_PRIVATE_MARKET_ONLY_NO_CANONICAL_ADMISSION',provider='scryfall',method='GET /cards/{id}',
        source_review_id=w.SOURCE_REVIEW,subjects=cfg['subjects'],subject_ids=sorted(s['subject_id']for s in checked),
        permitted_fields=list(w.FIELDS),transient_mixed_decoding=True,quota=deepcopy(quota),
        max_attempts=3,max_daily_attempts=75,minimum_interval_ms=1000,max_windows=30,run_seconds=600,
        interval_days=interval_days,thresholds=cfg['thresholds'],overrides=cfg['overrides'],
        storage=dict(repository=REPOSITORY,repository_id=str(repository_id),branch='market-state'),
        recipient=dict(repository=REPOSITORY,repository_id=str(repository_id),private=True,issue=int(issue),issue_id=int(issue_id),owner_id=OWNER_ID),
        release_commit=release_commit,release_tree=release_tree,validation_run=int(validation_run),
        workflow_commit=workflow_commit,workflow_blob=workflow_blob,
        effective_at=w.stamp(start),expires_at=w.stamp(end),retention_until=w.stamp(retained),
        recovery=dict(scope='MARKET_ONLY_NO_CREDENTIALS_OR_FACTUAL_OR_ORACLE_ASSETS',max_bytes=8*1048576,destination=recovery_destination),
        retention='NO_SILENT_PRUNING_OR_RENEWAL_OWNER_CLOSEOUT_REQUIRED',
        revocation='CLOSED_PR_NEGATIVE_OWNER_REVIEW_OR_SUSPEND_LABEL'))


def check_proposal(record):
    r=w.verify(record,'market-operating-proposal-v1');b=r['body']
    try:
        expected=proposal(b['subjects'],repository_id=b['storage']['repository_id'],issue=b['recipient']['issue'],
            issue_id=b['recipient']['issue_id'],release_commit=b['release_commit'],release_tree=b['release_tree'],
            validation_run=b['validation_run'],workflow_commit=b['workflow_commit'],workflow_blob=b['workflow_blob'],quota=b['quota'],
            effective_at=b['effective_at'],expires_at=b['expires_at'],retention_until=b['retention_until'],
            recovery_destination=b['recovery']['destination'],thresholds=b['thresholds'],overrides=b['overrides'],interval_days=b['interval_days'])
        w.require(r==expected,'PROPOSAL_SHAPE')
    except (KeyError,TypeError,ValueError):raise w.WatchlistError('PROPOSAL_SHAPE')from None
    return r


def quota_checked(q,subjects):
    w.require(type(q) is dict and set(q)=={'kind','source_review_id','document_url','document_sha256','captured_at','method','minimum_interval_ms','max_daily_attempts'},'SOURCE_QUOTA_UNVERIFIED')
    w.require(q['kind']=='OWNER_REVIEWED_CURRENT_OFFICIAL_ENDPOINT_QUOTA' and q['source_review_id']==w.SOURCE_REVIEW
        and q['method']=='GET /cards/{id}' and type(q['document_url'])is str
        and q['document_url'].startswith('https://scryfall.com/docs/')
        and re.fullmatch('[0-9a-f]{64}',q['document_sha256']or''),'SOURCE_QUOTA_UNVERIFIED')
    w.time(q['captured_at'])
    w.require(type(q['minimum_interval_ms'])is int and 1<=q['minimum_interval_ms']<=600000
        and type(q['max_daily_attempts'])is int and len(subjects)<=q['max_daily_attempts']<=1000000,'SOURCE_QUOTA_UNVERIFIED')
    return max(1000,q['minimum_interval_ms']),min(75,q['max_daily_attempts'])


class MarketClock:
    def __init__(self):self.started=time.monotonic()
    @property
    def now(self):return utcnow()
    @property
    def elapsed(self):return time.monotonic()-self.started
    def sleep(self,seconds):
        w.require(type(seconds)in(int,float)and 0<=seconds<=600,'CLOCK_BUDGET');time.sleep(seconds)


class ProductionPermit:
    def __init__(self,*a,**k):raise w.WatchlistError('VERIFIED_PLATFORM_APPROVAL_REQUIRED')
    def check(self,*,root=None,config=None,action='storage'):
        w.require(_PERMITS.get(id(self))is self,'VERIFIED_PLATFORM_APPROVAL_REQUIRED')
        from .watchlist_pilot import PilotAuthority
        if type(self.authority)is PilotAuthority:
            return self.authority.check(self,root=root,config=config,action=action)
        self.boundary.check_root(self.boundary.root if root is None else root)
        current=self.authority.verify()
        w.require(current==self.record,'POLICY_APPROVAL_DRIFT')
        p=current['body'];now=utcnow()
        w.require(w.time(p['effective_at'])<=now<w.time(p['retention_until']),'RETENTION_EXPIRED')
        if action in ('acquire','deliver','observe','configure'):
            w.require(now<w.time(p['expires_at']),'POLICY_EXPIRED')
        if config is not None:
            b=w.check_config(config)['body']
            w.require(b['policy_id']==self.record['record_id']and b['source_review_id']==p['source_review_id'],'POLICY_MISMATCH')
            w.require({s['subject_id']for s in b['subjects']}<=set(p['subject_ids']) and b['interval_days']>=p['interval_days'],'OUT_OF_POLICY')
        return deepcopy(p)


class ProductionBoundary:
    def __init__(self,root):self.root=Path(root).resolve();self.clock=MarketClock()
    def check_root(self,root):
        w.require(Path(root).resolve()==self.root and self.root.is_dir()and(self.root/'.git').exists()
            and not any(p.is_symlink()for p in(self.root,*self.root.parents)),'PRODUCTION_STORE_PATH')
        w.require(self.clock.elapsed<600,'RUN_BUDGET')
        if hasattr(self,'pilot_started'):
            w.require(0<=(utcnow()-w.time(self.pilot_started)).total_seconds()<600,'RUN_BUDGET')


def policy_body(r, policy_pr, head, review):
    """Deterministic identity fields only. Issuance requires current verified admission."""
    b = r['body']
    reviewed = w.time(review['submitted_at'])
    interval,daily=quota_checked(b['quota'],b['subjects'])
    w.require(w.time(b['quota']['captured_at'])<=reviewed,'SOURCE_QUOTA_UNVERIFIED')
    fields=deepcopy(b);fields.update(minimum_interval_ms=interval,max_daily_attempts=daily,
        proposal_id=r['record_id'],approval=dict(pr=policy_pr,review_id=int(review['id']),commit=head,
            owner_id=OWNER_ID,submitted_at=review['submitted_at'],relationship='OWNER_ACCOUNT_APPROVED_EXACT_PROPOSAL_COMMIT_NOT_PHYSICAL_PRESENCE'),
        scope='PRODUCTION_MARKET_ONLY_NO_CANONICAL_AUTHORITY')
    return fields


class GitHubMarketAuthority:
    """Fixed platform verifier; no caller-selected issuer, keys or API callbacks."""
    def __init__(self,token,*,source_root,record_root,policy_pr):
        from .watchlist_platform import PlatformHTTP
        w.require(type(policy_pr)is int and policy_pr>0,'POLICY_PR')
        self.token=token;self.api=PlatformHTTP();self.source_root=Path(source_root).resolve()
        self.boundary=ProductionBoundary(record_root);self.policy_pr=policy_pr
    def subject_claim(self,c):return c['sub']==f'repo:{REPOSITORY}:ref:refs/heads/main'
    def claims(self):
        try:
            keys=self.api.json('GET',JWKS)['keys'];header=jwt.get_unverified_header(self.token)
            w.require(header.get('alg')=='RS256'and type(header.get('kid'))is str,'PLATFORM_SIGNATURE')
            found=[k for k in keys if k.get('kid')==header['kid']];w.require(len(found)==1,'PLATFORM_SIGNATURE')
            key=jwt.PyJWK.from_dict(found[0]).key
            c=jwt.decode(self.token,key,algorithms=['RS256'],issuer=ISSUER,audience=AUDIENCE,
                options={'strict_aud':True,'require':list(REQUIRED_CLAIMS),'verify_exp':False,'verify_iat':False,'verify_nbf':False})
            now=int(utcnow().timestamp())
            w.require(all(type(c[x])is int for x in('iat','nbf','exp'))and c['nbf']<=now<c['exp']
                and now-600<=c['iat']<=now+30 and 0<c['exp']-c['iat']<=600,'PLATFORM_EXPIRED')
            w.require(c['repository']==REPOSITORY and str(c['repository_owner_id'])==OWNER_ID
                and _id(c['repository_id'])and c['ref']=='refs/heads/main'
                and c['workflow_ref']==REPOSITORY+'/'+WORKFLOW+'@refs/heads/main'
                and c['sha']==c['workflow_sha']and _sha(c['sha'])
                and self.subject_claim(c)
                and c['event_name']in('schedule','workflow_dispatch')and c['runner_environment']=='github-hosted'
                and _id(c['run_id'])and type(c['jti'])is str and 1<=int(c['run_attempt'])<=3,'PLATFORM_CONTEXT')
            return c
        except w.WatchlistError:raise
        except Exception:raise w.WatchlistError('PLATFORM_SIGNATURE')from None
    def get(self,path):return self.api.json('GET','https://api.github.com/repos/'+REPOSITORY+path)
    def proposal_record(self,record):return check_proposal(record)
    def verify(self):
        c=self.claims();repo=self.get('')
        w.require(repo.get('private')is True and str(repo.get('id'))==str(c['repository_id'])
            and str(repo.get('owner',{}).get('id'))==OWNER_ID,'PRIVATE_DESTINATION_REQUIRED')
        run=self.get('/actions/runs/'+str(c['run_id']))
        w.require(str(run.get('id'))==str(c['run_id'])and run.get('head_sha')==c['sha']
            and run.get('event')==c['event_name']and str(run.get('run_attempt'))==str(c['run_attempt']),'PLATFORM_RUN_DRIFT')
        pr=self.get('/pulls/'+str(self.policy_pr));head=pr.get('head',{}).get('sha')
        w.require(pr.get('state')=='open'and not pr.get('draft')and pr.get('user',{}).get('type')=='Bot'
            and pr.get('user',{}).get('login')=='github-actions[bot]'
            and str(pr.get('head',{}).get('repo',{}).get('id'))==str(c['repository_id'])
            and pr.get('base',{}).get('ref')=='main'and _sha(head),'OWNER_APPROVAL_REQUIRED')
        w.require(not {'market-suspended','market-revoked'}&{x.get('name')for x in pr.get('labels',[])},'POLICY_REVOKED')
        reviews=self.get('/pulls/'+str(self.policy_pr)+'/reviews?per_page=100')
        w.require(type(reviews)is list and len(reviews)<100,'APPROVAL_SCAN_BUDGET')
        owner=[r for r in reviews if str((r.get('user')or{}).get('id'))==OWNER_ID and r.get('state')in('APPROVED','CHANGES_REQUESTED','DISMISSED')]
        w.require(bool(owner),'OWNER_APPROVAL_REQUIRED');review=max(owner,key=lambda r:int(r['id']))
        w.require(review['state']=='APPROVED'and review.get('commit_id')==head and _id(review.get('id'))
            and (review.get('user')or{}).get('type')=='User','OWNER_APPROVAL_REQUIRED')
        reviewed=w.time(review.get('submitted_at'));w.require(reviewed<=utcnow(),'APPROVAL_TIME')
        events=self.get('/issues/'+str(self.policy_pr)+'/events?per_page=100')
        w.require(type(events)is list and len(events)<100,'APPROVAL_SCAN_BUDGET')
        w.require(not any(x.get('event')in('closed','head_ref_force_pushed')and w.time(x['created_at'])>=reviewed for x in events),'POLICY_REVOKED')
        files=self.get('/pulls/'+str(self.policy_pr)+'/files?per_page=100')
        w.require(type(files)is list and len(files)==2,'PROPOSAL_FILES')
        names=[x.get('filename','')for x in files]
        policies=[n for n in names if re.fullmatch(r'proposals/[0-9a-f]{64}\.json',n)]
        w.require(len(policies)==1 and names.count(policies[0][:-5]+'.md')==1 and all(x.get('status')=='added'for x in files),'PROPOSAL_FILES')
        name=policies[0];item=self.get('/contents/'+name+'?ref='+head)
        try:raw=base64.b64decode(item['content'],validate=False)
        except Exception:raise w.WatchlistError('PROPOSAL_BLOB')from None
        w.require(len(raw)<=32768 and item.get('sha')==blob_id(raw)
            and next(x['sha']for x in files if x['filename']==name)==blob_id(raw),'PROPOSAL_BLOB')
        r=self.proposal_record(json.loads(raw));w.require(raw==w.documents.owned(r)and name=='proposals/'+r['record_id'][7:]+'.json','PROPOSAL_BLOB')
        b=r['body'];w.require(str(b['storage']['repository_id'])==str(c['repository_id'])
            and b['workflow_commit']==c['workflow_sha'],'WORKFLOW_DRIFT')
        wf=self.get('/contents/'+WORKFLOW+'?ref='+c['workflow_sha'])
        w.require(wf.get('sha')==b['workflow_blob'],'WORKFLOW_DRIFT')
        commit=self.get('/git/commits/'+head)
        w.require([x.get('sha')for x in commit.get('parents',[])]==[b['workflow_commit']],'PROPOSAL_COMMIT')
        self.verify_release(b)
        fields = policy_body(r, self.policy_pr, head, review)
        return w.sealed(POLICY_VERSION, fields)
    def verify_release(self,b):
        from .watchlist_store import implementation_identity,implementation_files
        root=self.source_root
        def git(*args,input=None):
            p=subprocess.run(['git','-C',str(root),*args],input=input,capture_output=True,timeout=15)
            w.require(p.returncode==0,'IMPLEMENTATION_RELEASE');return p.stdout
        w.require(git('rev-parse','HEAD').decode().strip()==b['release_commit']
            and git('rev-parse','HEAD^{tree}').decode().strip()==b['release_tree'],'IMPLEMENTATION_RELEASE')
        git('diff','--exit-code','HEAD','--')
        installed=Path(__file__).resolve().parents[1]
        for name in implementation_files():w.require(git('show','HEAD:src/'+name)==(installed/name).read_bytes(),'IMPLEMENTATION_RELEASE')
        import release_validation as evidence
        from .watchlist_platform import ReleaseEvidenceAPI
        try:
            parents=git('show','-s','--format=%P','HEAD').decode().split()
            paths=git('diff','--name-only','--no-renames','-z',parents[0],'HEAD').decode().split('\0')[:-1] if len(parents)==2 else []
            # Batch immutable release blobs locally. Include the complete runner
            # and workflow even when they are outside the installed package.
            import io
            queries=''.join(b['release_commit']+':'+name+'\n' for name in evidence.V3_FILES)
            blobs=io.BytesIO(git('cat-file','--batch',input=queries.encode()))
            def read_blob(name):
                oid,kind,size=blobs.readline().split()
                evidence.require(kind==b'blob' and _sha(oid.decode()),'invalid implementation blob')
                raw=blobs.read(int(size))
                evidence.require(len(raw)==int(size) and blobs.read(1)==b'\n','short implementation blob')
                return raw
            validation_id=evidence.v3_identity(read_blob)
            evidence.require(not blobs.read(),'unexpected implementation blobs')
            self.release_evidence=evidence.release_evidence_v3(
                ReleaseEvidenceAPI(self.api),PUBLIC_REPOSITORY,b['release_commit'],b['release_tree'],
                parents,paths,b['validation_run'],validation_id=validation_id)
        except (evidence.Inconclusive,KeyError,ValueError,TypeError,OSError,AttributeError,IndexError):
            raise w.WatchlistError('RELEASE_NOT_VALIDATED')from None

    def issue(self):
        record=self.verify();permit=object.__new__(ProductionPermit)
        permit.authority=self;permit.boundary=self.boundary;permit.record=record
        _PERMITS[id(permit)]=permit
        return permit
