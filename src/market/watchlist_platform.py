"""Fixed-destination HTTPS and private Git barriers for market operations only."""
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import time
from urllib.parse import urlsplit

from . import watchlist as w

API='https://api.github.com'
UA='MTGLab-Watchlist/2.0 (+https://github.com/IDontFeelNone/MTG-Lab)'


class PlatformHTTP:
    """No redirects or caller-selected credentials, CA, destination or TLS policy."""
    def request(self,method,url,*,body=None,limit=1048576):
        effect=getattr(self,'effect',None)
        if effect is not None:del self.effect
        u=urlsplit(url)
        w.require(u.scheme=='https' and u.hostname in ('api.github.com','api.scryfall.com','token.actions.githubusercontent.com')
            and not u.username and not u.password and u.port is None and not u.fragment,'TRANSPORT_DESTINATION')
        w.require(method in ('GET','POST') and (method=='GET' or u.hostname=='api.github.com'),'TRANSPORT_METHOD')
        w.require(type(limit)is int and 1<=limit<=1048576,'RESPONSE_BUDGET')
        headers={'User-Agent':UA,'Accept':'application/json'}
        if u.hostname=='api.github.com':
            token=os.environ.get('GITHUB_TOKEN','')
            w.require(bool(token) and len(token)<=8192 and token.isascii() and token.isprintable(),'PLATFORM_CREDENTIAL_REQUIRED')
            headers.update(Authorization='Bearer '+token,Accept='application/vnd.github+json',**{'X-GitHub-Api-Version':'2022-11-28'})
        payload=None
        if body is not None:
            payload=w.documents.owned(body,limit=65536);headers['Content-Type']='application/json'
        context=ssl.create_default_context();context.minimum_version=ssl.TLSVersion.TLSv1_2
        budget=getattr(self,'budget',None)
        if u.hostname=='api.github.com'and budget is not None:budget.reserve(method,u.path)
        conn=http.client.HTTPSConnection(u.hostname,timeout=10,context=context)
        started=time.monotonic()
        try:
            if effect is not None:
                permit,evidence,action,target,content=effect
                w.require(url==target and method==('GET'if action=='acquire'else'POST'),'PILOT_EFFECT_BINDING')
                if action=='deliver':w.require(content==body,'PILOT_EFFECT_BINDING')
                # No REST/Git reservation or pacing may occur after this final
                # local expiry/integrity and single-use check, before sending.
                permit.authority.consume_effect(permit,evidence,action,target,content)
            conn.request(method,u.path+('?' +u.query if u.query else ''),payload,headers)
            response=conn.getresponse();chunks=[];size=0
            while True:
                w.require(time.monotonic()-started<30,'TRANSPORT_DEADLINE')
                part=response.read(min(8192,limit+1-size));size+=len(part)
                w.require(size<=limit,'RESPONSE_BUDGET')
                if not part:break
                chunks.append(part)
            headers={key:response.getheader(key,'')for key in('Content-Type','x-ratelimit-remaining','x-ratelimit-reset','retry-after')}
            self.response_headers=dict(headers)
            if budget is not None and u.hostname=='api.github.com'and (response.status in(401,403,429)or headers['x-ratelimit-remaining']=='0'):
                budget.restrict(response.status,headers)
                raise w.WatchlistError('GITHUB_RESTRICTION_DEFER')
            return response.status,b''.join(chunks),headers
        except w.WatchlistError:raise
        except Exception:raise w.WatchlistError('HTTPS_REQUEST_UNCERTAIN' if method=='POST' else 'HTTPS_REQUEST_FAILED')from None
        finally:conn.close()
    def json(self,method,url,body=None):
        status,raw,headers=self.request(method,url,body=body)
        w.require(200<=status<300,'PLATFORM_HTTP_'+str(status))
        w.require(headers['Content-Type'].split(';')[0]=='application/json','PLATFORM_RESPONSE')
        def pairs(rows):
            result={}
            for k,v in rows:
                w.require(k not in result,'PLATFORM_RESPONSE');result[k]=v
            return result
        try:
            value=json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,
                parse_constant=lambda _:w.require(False,'PLATFORM_RESPONSE'))
            w.documents.owned(value,limit=1048576)
            return value
        except (ValueError,UnicodeError,RecursionError):raise w.WatchlistError('PLATFORM_RESPONSE')from None


class ReleaseEvidenceAPI:
    """Bounded public validation reads; every API read and redirect stays charged.

    JSON uses the existing fixed-host transport. Only exact public job-log paths
    use CI's redirect verifier; bearer credentials never follow storage redirects.
    """
    def __init__(self, http):
        self.http, self.requests = http, 0

    def charge(self, url):
        from release_validation import MAX_RELEASE_REQUESTS, require
        self.requests += 1
        require(self.requests <= MAX_RELEASE_REQUESTS, 'release request budget exceeded')
        budget = getattr(self.http, 'budget', None)
        if budget is not None:
            budget.reserve('GET', '/release-validation-evidence')

    def response(self, status, headers):
        budget = getattr(self.http, 'budget', None)
        values = {k:headers.get(k,'') for k in ('x-ratelimit-remaining','x-ratelimit-reset','retry-after')}
        if budget is not None and (status in (401,403,429) or values['x-ratelimit-remaining']=='0'):
            budget.restrict(status, values)
            raise w.WatchlistError('GITHUB_RESTRICTION_DEFER')

    def get(self, path, *, text=False):
        import release_validation as evidence
        from .watchlist_authority import PUBLIC_REPOSITORY
        url=API+'/repos/'+PUBLIC_REPOSITORY+path
        if not text:
            # PlatformHTTP charges through its attached RequestLedger.
            self.requests += 1
            evidence.require(self.requests <= evidence.MAX_RELEASE_REQUESTS, 'release request budget exceeded')
            return self.http.json('GET',url)
        evidence.require(re.fullmatch(r'/actions/jobs/[1-9][0-9]*/logs',path) is not None,
                         'only exact public job logs permitted')
        token=os.environ.get('GITHUB_TOKEN','')
        w.require(0<len(token)<=8192 and token.isascii() and token.isprintable(),'PLATFORM_CREDENTIAL_REQUIRED')
        # Match PlatformHTTP's direct, fixed-destination TLS behavior.
        import urllib.request
        context=ssl.create_default_context();context.minimum_version=ssl.TLSVersion.TLSv1_2
        client=evidence.GitHub(PUBLIC_REPOSITORY,token,before_request=self.charge,
            response=self.response,max_requests=3,max_bytes=1048576,user_agent=UA,
            handlers=(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=context)))
        return client.get(path,text=True)


class ScryfallHTTPS:
    def __init__(self,permit):
        from .watchlist_authority import ProductionPermit
        w.require(type(permit)is ProductionPermit,'PRODUCTION_PERMIT_REQUIRED')
        permit.check(action='acquire');self.permit=permit;self.boundary=permit.boundary;self.http=PlatformHTTP()
    def request(self,request):
        from .watchlist_service import request_document,RESPONSE_BYTES
        p=self.permit.check(action='acquire');s=w.check_subject(request.get('subject'))
        w.require(request==request_document(s) and s['subject_id']in p['subject_ids'],'TRANSPORT_DESTINATION')
        from .watchlist_pilot import PilotAuthority
        if type(self.permit.authority)is PilotAuthority:
            context=self.permit.authority.before_effect(self.permit,'acquire',request['url'],request)
            self.http.effect=(self.permit,context,'acquire',request['url'],request)
        result=self.http.request('GET',request['url'],limit=RESPONSE_BYTES)
        self.permit.check(action='acquire')
        return result


class GitHubREST:
    def __init__(self,permit):
        from .watchlist_authority import ProductionPermit
        w.require(type(permit)is ProductionPermit,'PRODUCTION_PERMIT_REQUIRED')
        self.permit=permit;self.boundary=permit.boundary;self.repository=permit.record['body']['recipient'];self.http=PlatformHTTP()
        if hasattr(permit.authority,'ledger'):self.http.budget=permit.authority.ledger
    def destination(self):
        p=self.permit.check(action='deliver');r=p['recipient'];w.require(r==self.repository,'PRIVATE_DESTINATION_REQUIRED')
        repo=self.http.json('GET',API+'/repos/'+r['repository'])
        w.require(repo.get('private')is True and str(repo.get('id'))==r['repository_id'],'PRIVATE_DESTINATION_REQUIRED')
        issue=self.http.json('GET',API+'/repos/'+r['repository']+'/issues/'+str(r['issue']))
        w.require(issue.get('id')==r['issue_id'] and 'pull_request'not in issue and issue.get('state')=='open','DELIVERY_DESTINATION')
        return API+'/repos/'+r['repository']+'/issues/'+str(r['issue'])+'/comments'
    def comments(self):
        url=self.destination();rows=[]
        for page in range(1,4):
            part=self.http.json('GET',url+'?per_page=50&page='+str(page))
            w.require(type(part)is list,'DELIVERY_READ_FAILED')
            rows.extend(part);w.require(len(rows)<=128,'DELIVERY_SCAN_BUDGET')
            if len(part)<50:break
        else:raise w.WatchlistError('DELIVERY_SCAN_BUDGET')
        checked=[]
        for row in rows:
            w.require(type(row)is dict and type(row.get('id'))is int and row['id']>0
                and type(row.get('body'))is str and len(row['body'].encode())<=32768,'DELIVERY_READ_FAILED')
            # A separate endpoint read, not trust in a previous POST response.
            if '<!-- mtglab-digest:' in row['body']:
                from .watchlist_pilot import PilotAuthority
                if type(self.permit.authority)is not PilotAuthority:self.readback(row)
            checked.append({'id':row['id'],'body':row['body']})
        self.permit.check(action='deliver');return checked
    def readback(self,row):
        current=self.http.json('GET',API+'/repos/'+self.repository['repository']+'/issues/comments/'+str(row['id']))
        w.require(current.get('id')==row['id']and current.get('body')==row['body'],'DELIVERY_UNCERTAIN')
    def post(self,body):
        w.require(type(body)is str and len(body.encode())<=32768,'DIGEST_BUDGET')
        url=self.destination()
        from .watchlist_pilot import PilotAuthority
        if type(self.permit.authority)is PilotAuthority:
            context=self.permit.authority.before_effect(self.permit,'deliver',url,{'body':body})
            self.http.effect=(self.permit,context,'deliver',url,{'body':body})
        try:status,raw,headers=self.http.request('POST',url,body={'body':body})
        except w.WatchlistError:raise w.WatchlistError('AMBIGUOUS_DELIVERY')from None
        if status in (400,401,403,404,410,422,429):raise w.WatchlistError('DEFINITE_DELIVERY_FAILURE')
        w.require(status==201,'AMBIGUOUS_DELIVERY')
        # The body of this response never establishes delivery; find() reads back.
        return None


RECORD_REF = 'refs/heads/market-state'


def git_environment():
    """The record checkout has no persistent credentials or ambient Git configuration."""
    return dict(PATH=os.defpath, LC_ALL='C', GIT_CONFIG_NOSYSTEM='1',
                GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0',
                GIT_ALLOW_PROTOCOL='https', GIT_NO_REPLACE_OBJECTS='1')


def record_destinations(root, run):
    """Accept only the local configuration of an ordinary private records checkout."""
    from .watchlist_authority import REPOSITORY
    base = 'https://github.com/' + REPOSITORY
    urls = {base.encode(), (base + '.git').encode()}
    # Checkout v4 leaves ordinary local config after removing its token.
    # Read the exact stored bytes. Includes, worktree configuration, URL
    # rewrites, helpers, proxies and custom remote programs are outside this contract.
    gitdir = Path(root) / '.git'
    w.require(gitdir.is_dir() and not gitdir.is_symlink() and not (gitdir / 'commondir').exists()
              and not (gitdir / 'config').is_symlink(), 'GIT_DESTINATION_DRIFT')
    local = run(['config', '--local', '--no-includes', '--null', '--list'])
    config = {}
    for entry in local.stdout.split(b'\0')[:-1]:
        key, _, value = entry.partition(b'\n')
        config.setdefault(key, []).append(value)
    ordinary = {b'core.repositoryformatversion', b'core.bare', b'core.filemode',
                b'core.logallrefupdates', b'gc.auto', b'remote.origin.url',
                b'remote.origin.pushurl', b'remote.origin.fetch', b'remote.origin.tagopt',
                b'branch.market-state.remote', b'branch.market-state.merge'}
    origin = config.get(b'remote.origin.url', [])
    pushes = config.get(b'remote.origin.pushurl', origin)
    w.require(local.returncode == 0 and local.stdout.endswith(b'\0')
              and config.keys() <= ordinary and len(origin) == len(pushes) == 1
              and origin[0] in urls and pushes[0] in urls, 'GIT_DESTINATION_DRIFT')
    return origin[0], pushes[0]


def record_git(root, args):
    """Check the checkout before resolving a credential-bearing read or write."""
    env = git_environment()
    command = ['git', '-C', str(root), '-c', 'core.hooksPath=' + os.devnull]

    def run(arguments):
        return subprocess.run([*command, *arguments], env=env, capture_output=True, timeout=30)

    origin, push = record_destinations(root, run)
    if args[0] in ('ls-remote', 'push'):
        branch = run(['symbolic-ref', '--quiet', 'HEAD'])
        w.require(branch.returncode == 0 and branch.stdout == RECORD_REF.encode() + b'\n',
                  'GIT_DESTINATION_DRIFT')
        # Use the validated literal directly. A push uses exactly the expected
        # parent of the new commit as its lease (including branch deletion races).
        destination = (push if args[0] == 'push' else origin).decode('ascii')
        if args[0] == 'push':
            _, parent, target = args
            w.require(re.fullmatch('[0-9a-f]{40}', parent) and re.fullmatch('[0-9a-f]{40}', target),
                      'GIT_REVISION_CONFLICT')
            commit = run(['cat-file', 'commit', target])
            headers = commit.stdout.partition(b'\n\n')[0].splitlines()
            w.require(commit.returncode == 0 and [h for h in headers if h.startswith(b'parent ')] ==
                      [b'parent ' + parent.encode('ascii')], 'GIT_REVISION_CONFLICT')
            args = ['push', '--force-with-lease=' + RECORD_REF + ':' + parent,
                    destination, target + ':' + RECORD_REF]
        else:
            args = ['ls-remote', '--exit-code', '--refs', destination, RECORD_REF]
        token = os.environ.get('GITHUB_TOKEN', '')
        w.require(0 < len(token) <= 8192 and token.isascii() and token.isprintable(),
                  'PLATFORM_CREDENTIAL_REQUIRED')
        auth = base64.b64encode(('x-access-token:' + token).encode()).decode()
        env.update(GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='http.' + destination + '.extraheader',
                   GIT_CONFIG_VALUE_0='AUTHORIZATION: basic ' + auth)
        command.extend(['-c', 'http.followRedirects=false', '-c', 'credential.helper='])
    return run(args)


class PrivateGitCheckpoint:
    """Non-force, compare-parent checkpoints; uncertainty blocks dependent IO."""
    def __init__(self,permit):
        from .watchlist_authority import ProductionPermit
        w.require(type(permit)is ProductionPermit,'PRODUCTION_PERMIT_REQUIRED')
        self.permit=permit;self.root=permit.boundary.root;self.expected=None
        self.reconcile(initial=True)
    def git(self,*args,allow_failure=False):
        try:
            p=record_git(self.root,args)
        except (OSError, subprocess.SubprocessError):raise w.WatchlistError('GIT_OPERATION_UNCERTAIN')from None
        w.require(allow_failure or p.returncode==0,'GIT_CHECKPOINT_FAILED')
        return p.returncode,p.stdout.decode('utf-8','strict').rstrip('\n')
    def remote(self):
        p=self.permit.check();s=p['storage'];r=self.permit.authority.get('')
        w.require(r.get('private')is True and str(r.get('id'))==s['repository_id'],'PRIVATE_DESTINATION_REQUIRED')
        code,out=self.git('ls-remote',allow_failure=True)
        w.require(code==0 and re.fullmatch('[0-9a-f]{40}\trefs/heads/'+s['branch'],out),'GIT_REMOTE_REVISION')
        return out.split()[0]
    def reconcile(self,initial=False):
        remote=self.remote();head=self.git('rev-parse','HEAD')[1]
        if initial:
            w.require(remote==head and not self.git('status','--porcelain','--untracked-files=all')[1],'GIT_REVISION_CONFLICT')
            self.expected=head
        else:
            w.require(remote in (self.expected,head),'GIT_REVISION_CONFLICT')
            if remote==head:self.expected=head
        return remote
    def publish(self):
        if hasattr(self.permit.authority,'ledger'):
            # Budget commits must not interleave with this checkpoint's
            # expected-parent/push/readback sequence (two metadata reads).
            self.permit.authority.ledger.ensure(2)
        remote=self.reconcile();head=self.git('rev-parse','HEAD')[1]
        if head!=self.expected:
            # Only a previously uncertain checkpoint may be ahead of the remote.
            w.require(self.git('rev-parse','HEAD^')[1]==self.expected,'GIT_REVISION_CONFLICT')
        else:
            changed=[x for x in self.git('status','--porcelain','--untracked-files=all')[1].splitlines()if x[3:]!='operations/run.lock']
            w.require(all(len(x)>3 and x[3:].startswith('operations/')and not x[3:].endswith('run.lock')for x in changed),'GIT_UNAPPROVED_PATH')
            if not changed:return
            self.git('add','--','operations/records','operations/state.json')
            self.git('-c','user.name=MTG Lab Market Monitor','-c','user.email=market-monitor@users.noreply.github.com',
                'commit','-m','Checkpoint bounded market operation')
            head=self.git('rev-parse','HEAD')[1]
        code,_=self.git('push',self.expected,head,allow_failure=True)
        # A failed client result is ambiguous: only an exact remote read resolves it.
        try:observed=self.remote()
        except w.WatchlistError:raise w.WatchlistError('GIT_PUSH_UNCERTAIN')from None
        if observed==head:self.expected=head;return
        w.require(observed==self.expected,'GIT_REVISION_CONFLICT')
        raise w.WatchlistError('GIT_PUSH_UNCERTAIN')
