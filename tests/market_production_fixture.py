"""Original controlled TLS/Git services; only the test redirects network IO.

No production endpoint override, caller-selected key or fixture authority hook is
shipped. JWT signatures, HTTPS requests, JSON handling, Git commits and pushes
are real. Remote response data and clocks are isolated original test evidence.
"""
import base64
from copy import deepcopy
from datetime import datetime,timedelta,timezone
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import tempfile
import threading
from unittest.mock import patch

from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
import jwt

from market import watchlist as w
from market import watchlist_authority as a
from market.watchlist_platform import git_environment
from market.watchlist_store import implementation_files
from test_market_watchlist import subjects,response,NOW

_KEY=rsa.generate_private_key(public_exponent=65537,key_size=2048)
_TLS_KEY=rsa.generate_private_key(public_exponent=65537,key_size=2048)
_NAME=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'Original isolated market TLS fixture')])
_CERT=(x509.CertificateBuilder().subject_name(_NAME).issuer_name(_NAME).public_key(_TLS_KEY.public_key())
    .serial_number(412673).not_valid_before(datetime(2020,1,1)).not_valid_after(datetime(2035,1,1))
    .add_extension(x509.BasicConstraints(ca=True,path_length=None),critical=True)
    .add_extension(x509.SubjectAlternativeName([x509.DNSName(n)for n in('github.com','api.github.com','api.scryfall.com','token.actions.githubusercontent.com')]),critical=False)
    .sign(_TLS_KEY,hashes.SHA256()))


_CERT_DER = _CERT.public_bytes(serialization.Encoding.DER)


class _FixtureSocket(ssl.SSLSocket):
    def do_handshake(self, block=False):
        super().do_handshake(block)
        # OpenSSL may discover additional directory roots lazily. Even a
        # normally valid same-host certificate cannot replace this peer.
        if self.getpeercert(binary_form=True) != _CERT_DER:
            self.close()
            raise ssl.SSLCertVerificationError('unexpected loopback certificate')


def git(root,*args):
    p=subprocess.run(['git','-C',str(root),*args],capture_output=True,check=True)
    return p.stdout.decode().strip()


class ControlledProduction:
    def __init__(self,count=10):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.patches=[]
        self.now=NOW;self.elapsed=0.;self.subjects=subjects(count);self.records=self.root/'records';self.records.mkdir()
        self.remote=self.root/'remote.git';self.source=self.root/'source';self.source.mkdir()
        package=Path(a.__file__).resolve().parents[1]
        for name in implementation_files():
            p=self.source/'src'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((package/name).read_bytes())
        from release_validation import V3_FILES
        for name in V3_FILES:
            p=self.source/name;p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes((package.parent/name).read_bytes())
        git(self.source,'init','-b','main');git(self.source,'add','.')
        git(self.source,'-c','user.name=Original Fixture','-c','user.email=fixture@example.invalid','commit','-m','Original offline release')
        self.release=git(self.source,'rev-parse','HEAD');self.tree=git(self.source,'rev-parse','HEAD^{tree}')
        git(self.root,'init','--bare',str(self.remote));git(self.records,'init','-b','market-state')
        (self.records/'README').write_text('Original isolated records; no actual private observations.\n')
        git(self.records,'add','README');git(self.records,'-c','user.name=Original Fixture','-c','user.email=fixture@example.invalid','commit','-m','Original records')
        git(self.records,'remote','add','origin',str(self.remote));git(self.records,'push','origin','HEAD:refs/heads/market-state')
        git(self.records,'remote','set-url','origin','https://github.com/'+a.REPOSITORY+'.git')
        self.workflow='1'*40;self.workflow_blob='2'*40;self.proposal_head='3'*40
        self.policy=a.proposal(self.subjects,repository_id=12345,issue=1,issue_id=7654,
            release_commit=self.release,release_tree=self.tree,validation_run=777,workflow_commit=self.workflow,workflow_blob=self.workflow_blob,
            quota={'kind':'OWNER_REVIEWED_CURRENT_OFFICIAL_ENDPOINT_QUOTA','source_review_id':w.SOURCE_REVIEW,
                'document_url':'https://scryfall.com/docs/api#rate-limits-and-good-citizenship','document_sha256':'8'*64,
                'captured_at':w.stamp(self.now-timedelta(minutes=1)),'method':'GET /cards/{id}',
                'minimum_interval_ms':1000,'max_daily_attempts':75},
            effective_at=w.stamp(self.now),expires_at=w.stamp(self.now+timedelta(days=30)),
            retention_until=w.stamp(self.now+timedelta(days=60)),recovery_destination='Original synthetic Owner Files fixture')
        self.review={'id':6,'user':{'id':int(a.OWNER_ID),'type':'User'},'state':'APPROVED','commit_id':self.proposal_head,'submitted_at':w.stamp(self.now)}
        self.repo={'private':True,'id':12345,'owner':{'id':int(a.OWNER_ID)}}
        self.pr={'state':'open','draft':False,'user':{'type':'Bot','login':'github-actions[bot]'},'labels':[],
            'head':{'sha':self.proposal_head,'repo':{'id':12345}},'base':{'ref':'main','sha':self.workflow}}
        self.events=[];self.comments=[];self.posts=0;self.requests=[];self.provider={s['provider_printing_id']:response(s)for s in self.subjects}
        self.post_mode='OK';self.overrides={};self.network_errors=[];self.github_budget=None
        cert=self.root/'certificate.pem';key=self.root/'key.pem'
        cert.write_bytes(_CERT.public_bytes(serialization.Encoding.PEM));key.write_bytes(_TLS_KEY.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        # Trust only this isolated service. Supplying both Git CA settings
        # avoids libcurl scanning the host CA directory on every connection.
        empty_ca=self.root/'empty-ca'
        empty_ca.mkdir()
        outer=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):self.respond('GET')
            def do_POST(self):self.respond('POST')
            def respond(self,method):
                try:
                    raw=self.rfile.read(int(self.headers.get('Content-Length','0')))
                    host=self.headers.get('Host');outer.requests.append((method,host,self.path,dict(self.headers)))
                    status,body=outer.route(method,host,self.path,raw)
                    if status=='DROP':self.connection.shutdown(socket.SHUT_RDWR);return
                    raw=body if type(body)is bytes else json.dumps(body).encode()
                    self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)))
                    quota={'x-ratelimit-remaining':'999','x-ratelimit-reset':str(int(outer.now.timestamp())+3600)}if host=='api.github.com'else{}
                    quota.update(getattr(outer,'response_headers',{}))
                    for name,value in quota.items():self.send_header(name,value)
                    self.end_headers()
                    self.wfile.write(raw)
                except (BrokenPipeError,ConnectionResetError):pass
                except Exception as e:outer.network_errors.append(type(e).__name__)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2;ctx.load_cert_chain(cert,key)
        self.server.socket=ctx.wrap_socket(self.server.socket,server_side=True)
        self.thread=threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':0.02},daemon=True);self.thread.start()
        original_connect=http.client.HTTPSConnection.connect;original_context=ssl.create_default_context
        def routed_connect(connection):
            connection._create_connection=lambda address,timeout,*a,**k:socket.create_connection(('127.0.0.1',outer.server.server_port),timeout)
            return original_connect(connection)
        def fixture_context(*args,**kwargs):
            context = original_context(*args, cafile=str(cert), **kwargs)
            if context.cert_store_stats()['x509'] != 1:
                # cafile adds to existing trust. On CPython, bypass a Python
                # constructor that preloads roots without touching global SSL.
                clean = ssl._SSLContext.__new__(type(context), ssl.PROTOCOL_TLS_CLIENT)
                clean.verify_flags = context.verify_flags
                clean.load_verify_locations(cafile=str(cert))
                context = clean
            if (context.cert_store_stats()['x509'] != 1
                    or context.get_ca_certs(binary_form=True) != [_CERT_DER]
                    or context.verify_mode != ssl.CERT_REQUIRED or not context.check_hostname):
                raise ssl.SSLError('fixture trust could not be isolated')
            context.sslsocket_class = _FixtureSocket
            return context
        from market_checkout_transport import GitLoopback
        self.git_service = GitLoopback(self.remote, ctx)
        def env():
            value = git_environment()
            value.update(https_proxy='http://127.0.0.1:' + str(self.git_service.server.server_port),
                         GIT_SSL_CAINFO=str(cert), GIT_SSL_CAPATH=str(empty_ca))
            return value
        self.start(patch.dict(os.environ,{'GITHUB_TOKEN':'original-isolated-token'}))
        self.start(patch('http.client.HTTPSConnection.connect',routed_connect));self.start(patch('ssl.create_default_context',fixture_context))
        self.start(patch('market.watchlist_platform.git_environment',env))
        self.start(patch('market.watchlist_authority.utcnow',lambda:self.now))
        self.start(patch.object(a.MarketClock,'__init__',lambda clock:setattr(clock,'started',self.elapsed)))
        self.start(patch.object(a.MarketClock,'elapsed',property(lambda clock:self.elapsed-clock.started)))
        self.start(patch.object(a.MarketClock,'sleep',lambda clock,seconds:self.sleep(seconds)))
    def start(self,p):self.patches.append(p);return p.start()
    def sleep(self,seconds):self.now+=timedelta(seconds=seconds);self.elapsed+=seconds
    def claims(self):
        t=int(self.now.timestamp())
        return dict(iss=a.ISSUER,aud=a.AUDIENCE,sub='repo:'+a.REPOSITORY+':ref:refs/heads/main',iat=t,nbf=t,exp=t+600,jti='original-'+str(t),
            repository=a.REPOSITORY,repository_id='12345',repository_owner_id=a.OWNER_ID,actor_id=a.OWNER_ID,ref='refs/heads/main',
            sha=self.workflow,workflow_ref=a.REPOSITORY+'/'+a.WORKFLOW+'@refs/heads/main',workflow_sha=self.workflow,
            run_id='123',run_attempt='1',event_name='workflow_dispatch',runner_environment='github-hosted')
    def token(self,claims=None,key=None):return jwt.encode(self.claims()if claims is None else claims,key or _KEY,algorithm='RS256',headers={'kid':'original-test-key'})
    def authority(self,token=None):
        return a.GitHubMarketAuthority(self.token()if token is None else token,source_root=self.source,record_root=self.records,policy_pr=4)
    def route(self,method,host,path,raw):
        if (method,host,path)in self.overrides:return self.overrides[(method,host,path)]
        if host=='token.actions.githubusercontent.com':return 200,{'keys':[dict(json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(_KEY.public_key())),kid='original-test-key')]}
        if host=='api.scryfall.com':return self.provider[path.split('/')[-1]][:2]
        assert host=='api.github.com'
        if self.github_budget is not None and sum(h=='api.github.com'for _,h,_,_ in self.requests)>self.github_budget:return 403,{'message':'Original synthetic exhausted API quota'}
        prefix='/repos/'+a.REPOSITORY
        suffix=path[len(prefix):]if path.startswith(prefix)else None
        if suffix=='':return 200,self.repo
        if suffix=='/actions/runs/123':return 200,{'id':123,'head_sha':self.workflow,'event':'workflow_dispatch','run_attempt':1}
        if suffix=='/pulls/4':return 200,self.pr
        if suffix=='/pulls/4/reviews?per_page=100':return 200,[self.review]
        if suffix=='/issues/4/events?per_page=100':return 200,self.events
        name='proposals/'+self.policy['record_id'][7:]+'.json'
        content=w.documents.owned(self.policy);sha=a.blob_id(content)
        if suffix=='/pulls/4/files?per_page=100':return 200,[{'filename':name,'status':'added','sha':sha},{'filename':name[:-5]+'.md','status':'added','sha':'5'*40}]
        if suffix=='/contents/'+name+'?ref='+self.proposal_head:return 200,{'sha':sha,'content':base64.b64encode(content).decode()}
        if suffix=='/contents/'+a.WORKFLOW+'?ref='+self.workflow:return 200,{'sha':self.workflow_blob}
        if suffix=='/git/commits/'+self.proposal_head:return 200,{'parents':[{'sha':self.workflow}]}
        public='/repos/'+a.PUBLIC_REPOSITORY
        if path.startswith(public):
            from release_evidence_fixture import direct
            from test_release_v3 import v3_rows
            rows=v3_rows(direct(self.release,self.tree))
            release_path=path[len(public):]
            if release_path in rows:
                value=rows[release_path]
                return 200,value.encode()if isinstance(value,str)else value
        if path=='/repos/'+a.PUBLIC_REPOSITORY+'/actions/runs/777':return 200,{'head_sha':self.release,'conclusion':'success','status':'completed','event':'push','path':'.github/workflows/python-validation.yml'}
        if path=='/repos/'+a.PUBLIC_REPOSITORY+'/actions/runs/777/jobs':return 200,{'jobs':[{'conclusion':'success','steps':[
            {'name':'Run python -m unittest discover -s tests -p "test_*.py" -v','conclusion':'success'},
            {'name':'Real publication validation against disposable writer expansion','conclusion':'success'}]}]}
        if suffix=='/issues/1':return 200,{'id':7654,'state':'open'}
        if suffix and suffix.startswith('/issues/1/comments?'):
            page=int(path.rsplit('page=',1)[1]);return 200,self.comments[(page-1)*50:page*50]
        if suffix=='/issues/1/comments'and method=='POST':
            if self.post_mode=='FAIL':return 403,{}
            self.posts+=1;comment={'id':self.posts,'body':json.loads(raw)['body']};self.comments.append(comment)
            if self.post_mode=='DROP':return 'DROP',None
            if self.post_mode=='TAMPER':comment['body']+=' foreign'
            return 201,comment
        if suffix and suffix.startswith('/issues/comments/'):return 200,next(c for c in self.comments if c['id']==int(path.rsplit('/',1)[1]))
        return 404,{'message':'Original synthetic missing route'}
    def close(self):
        for p in reversed(self.patches):p.stop()
        self.git_service.close()
        self.server.shutdown();self.server.server_close();self.thread.join(timeout=3);self.tmp.cleanup()
