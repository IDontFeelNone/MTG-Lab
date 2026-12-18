"""Independent positive/adversarial release graphs and native authority paths."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
import release_validation as ci
from release_evidence_fixture import Graph,writer,log,REPO
from market import watchlist as w

class EvidenceGraphs(unittest.TestCase):
    def test_merged_pr269_post_merge_reuse_regression(self):
        from pathlib import Path
        data=json.loads((Path(__file__).parent/'fixtures/release_evidence_v1/pr269.json').read_text())
        g=Graph();g.rows=data['rows']
        result=ci.release_evidence(g,REPO,data['commit'],data['tree'],data['parents'],data['paths'],data['run_id'],
                                  validation_id=writer()['validation_budget']['implementation_id'])
        self.assertTrue(result['reused'])
        self.assertEqual((result['run_id'],result['job_id']),(48450037865,148823609673))
        self.assertEqual((result['evidence']['run_id'],result['evidence']['run_attempt'],result['evidence']['job_id']),
                         (48386300375,2,148643434047))
        self.assertEqual(result['evidence']['validation']['writer']['published_head'],
                         '8e3e096a278cf752b2e84bbc32d0d0469fd7e8f4')
    def test_direct_and_reused_release_bind_exact_independent_facts(self):
        for reuse in (False,True):
            g=Graph(reuse=reuse);r=g.verify()
            self.assertEqual((r['release_commit'],r['release_tree'],r['run_id'],r['run_attempt'],r['job_id'],r['reused']),
                             (g.commit,g.tree,777,1,778,reuse))
            self.assertEqual(r['evidence']['validation']['writer'],writer())
            self.assertEqual(len(g.calls),10 if reuse else 4)
            if reuse:self.assertEqual((r['evidence']['run_id'],r['evidence']['run_attempt'],r['evidence']['job_id']),(20,2,30))
    def test_rejects_substitution_failure_incompleteness_and_ineligible_reuse(self):
        def change_scope(g,mutate):
            key='/actions/jobs/778/logs';lines=g.rows[key].splitlines();scope=json.loads(lines[2].split('Z ',1)[1]);mutate(scope)
            g.rows[key]=log(g.commit,scope)
        attacks={
            'failed release':lambda g:g.rows['/actions/runs/777'].update(conclusion='failure'),
            'wrong release run':lambda g:g.rows['/actions/runs/777'].update(id=778),
            'wrong release SHA':lambda g:g.rows['/actions/runs/777'].update(head_sha='9'*40),
            'wrong release branch':lambda g:g.rows['/actions/runs/777'].update(head_branch='other'),
            'release job wrong attempt':lambda g:g.rows['/actions/runs/777/attempts/1/jobs?per_page=100']['jobs'][0].update(run_attempt=2),
            'release job wrong run':lambda g:g.rows['/actions/runs/777/attempts/1/jobs?per_page=100']['jobs'][0].update(run_id=888),
            'incomplete response':lambda g:g.rows['/actions/runs/777/attempts/1/jobs?per_page=100'].update(total_count=2),
            'release tree':lambda g:change_scope(g,lambda s:s.update(tree='9'*40)),
            'unsupported schema':lambda g:change_scope(g,lambda s:s.update(schema_version='future')),
            'untrusted claim':lambda g:change_scope(g,lambda s:s['evidence'].update(job_id=31)),
            'missing claim':lambda g:change_scope(g,lambda s:s.pop('evidence')),
            'high risk':lambda g:g.paths.append('src/production_evidence/automatic_updates.py'),
            'octopus':lambda g:g.parents.append('9'*40),
            'original job wrong attempt':lambda g:g.rows['/actions/runs/20/attempts/2/jobs?per_page=100']['jobs'][0].update(run_attempt=1),
            'original job wrong run':lambda g:g.rows['/actions/runs/20/attempts/2/jobs?per_page=100']['jobs'][0].update(run_id=21),
            'original tree':lambda g:g.rows['/git/commits/'+'4'*40]['tree'].update(sha='9'*40),
            'original parents':lambda g:g.rows['/git/commits/'+'4'*40].update(parents=[]),
            'stale original':lambda g:g.rows['/actions/runs/20/attempts/2/jobs?per_page=100']['jobs'][0].update(completed_at='2026-12-02T00:00:00Z'),
            'unavailable original':lambda g:g.rows.update({'/actions/jobs/30/logs':OSError('unavailable')}),
            'truncated original log':lambda g:g.rows.update({'/actions/jobs/30/logs':'partial'}),
            'missing merged PR':lambda g:g.rows.update({'/commits/'+g.commit+'/pulls?per_page=100':[]}),
            'newer failed original':lambda g:g.rows['/actions/workflows/python-validation.yml/runs?event=pull_request&head_sha='+g.parents[1]+'&per_page=100'].update(total_count=2,workflow_runs=[g.rows['/actions/runs/20'],dict(g.rows['/actions/runs/20'],id=21,conclusion='failure')]),
        }
        for name,attack in attacks.items():
            with self.subTest(attack=name):
                g=Graph(reuse=True);attack(g)
                with self.assertRaises((ci.Inconclusive,KeyError,OSError,ValueError)):g.verify()
    def test_publication_nested_and_compatibility_fail_closed_on_both_paths(self):
        attacks=[lambda r:r.update(actual_writer_card_count=653),lambda r:r.update(readback_head='9'*40),
            lambda r:r.pop('readback_head'),lambda r:r['validation'].update(exit_status=1),
            lambda r:r['nested_discovery'].update(tests=1),lambda r:r['nested_discovery'].update(log_sha256='b'*64),
            lambda r:r['validation_budget'].update(policy='future'),lambda r:r['validation_budget'].update(deadline_seconds=8000),
            lambda r:r['validation_budget'].update(implementation_id='sha256:'+'b'*64),
            lambda r:r['nested_discovery'].update(elapsed_seconds=7200),lambda r:r['nested_discovery'].update(elapsed_seconds=float('nan'))]
        for reuse in (False,True):
            for i,attack in enumerate(attacks):
                with self.subTest(reuse=reuse,attack=i):
                    g=Graph(reuse=reuse);receipt=writer();attack(receipt)
                    if reuse:g.rows['/actions/jobs/30/logs']=log('4'*40,receipt=receipt)
                    else:g.rows['/actions/jobs/778/logs']=log(g.commit,dict(schema_version='ci-validation-scope-v1',full=True,commit=g.commit,tree=g.tree),receipt)
                    with self.assertRaises((ci.Inconclusive,KeyError,ValueError)):g.verify()
    def test_skips_alone_never_grant_release_and_rerun_races_refuse(self):
        g=Graph();g.rows['/actions/runs/777/attempts/1/jobs?per_page=100']['jobs'][0]['steps'][1]['conclusion']='skipped'
        with self.assertRaises(ci.Inconclusive):g.verify()
        for path in ('/actions/runs/777','/actions/runs/20'):
            g=Graph(reuse=True);original=g.get;seen=0
            def racing(p,*,text=False):
                nonlocal seen
                result=original(p,text=text)
                if p==path:
                    seen+=1
                    if seen>1 or path.endswith('/20'):result['run_attempt']=99
                return result
            with patch.object(g,'get',side_effect=racing),self.assertRaises((ci.Inconclusive,KeyError)):g.verify()


def install_reuse(f):
    """Actual disposable Git release; hosted responses are explicit test doubles."""
    from market_production_fixture import git
    base=f.release
    def commit(message,*parents):
        return git(f.source,'-c','user.name=Isolated Release','-c','user.email=fixture@example.invalid','commit-tree',f.tree,
                   *[v for p in parents for v in ('-p',p)],'-m',message)
    head=commit('independent head',base);release=commit('independent merge',base,head)
    git(f.source,'reset','--hard',release);f.release=release
    g=Graph(commit=release,tree=f.tree,reuse=True)
    from test_release_v3 import v3_rows
    g.rows=v3_rows(g.rows)
    old=g.parents;g.parents=[base,head]
    pr=g.rows['/commits/'+release+'/pulls?per_page=100'][0];pr['base']['sha']=base;pr['head']['sha']=head
    g.rows['/actions/runs/20']['head_sha']=head
    key='/actions/workflows/python-validation.yml/runs?event=pull_request&head_sha='
    g.rows[key+head+'&per_page=100']=g.rows.pop(key+old[1]+'&per_page=100')
    g.rows['/git/commits/'+'4'*40]['parents']=[dict(sha=p)for p in g.parents]
    f.policy=w.sealed(f.policy['kind'],dict(f.policy['body'],release_commit=release))
    for path,value in g.rows.items():f.overrides[('GET','api.github.com','/repos/'+REPO+path)]=(200,value.encode()if isinstance(value,str)else value)
    return g

class NativeReleasePaths(unittest.TestCase):
    def test_reused_release_passes_real_monitor_admission_and_delivery(self):
        from test_market_watchlist_pilot import PilotFixture
        from market.watchlist_operation import run_verified
        f=PilotFixture();self.addCleanup(f.close);install_reuse(f)
        authority=f.authority();result=run_verified(authority)
        self.assertEqual(result['status'],'SUCCESS');self.assertEqual(f.posts,1)
        self.assertTrue(authority.release_evidence['reused'])
        public=[p for m,h,p,_ in f.requests if h=='api.github.com' and p.startswith('/repos/'+REPO+'/')]
        self.assertEqual(len(public),10);self.assertGreaterEqual(f.charged(),len(public))
        self.assertEqual(sum(x['path']=='/release-validation-evidence' for x in authority.ledger.calls),2)
        self.assertEqual(len(authority.ledger.calls),sum(h=='api.github.com'for _,h,_,_ in f.requests))
    def test_reused_release_passes_real_bot_proposal_creation_without_acquisition(self):
        from test_market_watchlist_revision import ProposalFixture
        f=ProposalFixture();self.addCleanup(f.close);install_reuse(f)
        result=f.propose();self.assertEqual(result['authority'],'NONE_PENDING_OWNER_REVIEW')
        self.assertEqual(len(f.created),6);self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)
    def test_installed_bytes_dirty_checkout_and_proposal_capacity_stay_required(self):
        from test_market_watchlist_pilot import PilotFixture
        from test_market_watchlist_revision import ProposalFixture
        f=PilotFixture();self.addCleanup(f.close)
        p=f.source/'src/release_validation.py';p.write_bytes(p.read_bytes()+b'\n# changed\n')
        with self.assertRaisesRegex(w.WatchlistError,'IMPLEMENTATION_RELEASE'):f.authority().issue()
        self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)
    def test_proposal_reserves_capacity_before_mutations(self):
        from test_market_watchlist_revision import ProposalFixture
        f=ProposalFixture();self.addCleanup(f.close);f.response_headers={'x-ratelimit-remaining':'31'}
        with self.assertRaisesRegex(w.WatchlistError,'PROPOSAL_QUOTA_UNAVAILABLE'):f.propose()
        self.assertEqual(f.created,[])
    def test_incomplete_release_refuses_before_provider_or_digest_or_proposal_mutation(self):
        from test_market_watchlist_revision import ProposalFixture
        from market.watchlist_operation import run_verified
        from test_market_watchlist_pilot import PilotFixture
        for caller in ('monitor','propose'):
            f=ProposalFixture() if caller=='propose' else PilotFixture()
            try:
                install_reuse(f);f.overrides[('GET','api.github.com','/repos/'+REPO+'/actions/jobs/30/logs')]=(200,b'incomplete')
                with self.assertRaisesRegex(w.WatchlistError,'RELEASE_NOT_VALIDATED'):
                    f.propose() if caller=='propose' else run_verified(f.authority())
                self.assertEqual(getattr(f,'created',[]),[]);self.assertEqual(f.provider_attempts,{});self.assertEqual(f.posts,0)
            finally:f.close()

class EvidenceTransport(unittest.TestCase):
    def test_log_requests_identify_the_watchlist_and_standalone_ci_on_the_wire(self):
        import ssl
        import urllib.request
        from market.watchlist_platform import PlatformHTTP, ReleaseEvidenceAPI
        from market_production_fixture import ControlledProduction

        fixture = ControlledProduction()
        self.addCleanup(fixture.close)
        path = '/actions/jobs/778/logs'
        endpoint = '/repos/' + REPO + path
        fixture.overrides[('GET', 'api.github.com', endpoint)] = (200, b'fixture log')
        watchlist = ReleaseEvidenceAPI(PlatformHTTP())
        standalone = ci.GitHub(REPO, 'isolated', handlers=(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()),
        ))
        for client in (watchlist, standalone):
            self.assertEqual(client.get(path, text=True), 'fixture log')
        self.assertEqual(
            [headers['User-Agent'] for method, host, url, headers in fixture.requests
             if (method, host, url) == ('GET', 'api.github.com', endpoint)],
            ['MTGLab-Watchlist/2.0 (+https://github.com/IDontFeelNone/MTG-Lab)',
             'MTG-Lab-CI-verifier'],
        )

    def test_redirects_strip_credentials_and_count_against_one_shared_budget(self):
        import urllib.request
        calls=[];redirect=ci.SafeRedirect(calls.append)
        req=urllib.request.Request('https://api.github.com/repos/'+REPO+'/actions/jobs/778/logs',headers={'Authorization':'Bearer isolated'})
        for url in ('https://logs.blob.core.windows.net/one','https://logs.actions.githubusercontent.com/two'):
            req=redirect.redirect_request(req,None,302,'redirect',{},url)
            self.assertIsNone(req.get_header('Authorization'))
        self.assertEqual(len(calls),2)
        with self.assertRaises(ci.Inconclusive):redirect.redirect_request(req,None,302,'redirect',{},'https://logs.blob.core.windows.net/three')
        from market.watchlist_platform import ReleaseEvidenceAPI
        from types import SimpleNamespace
        charged=[];api=ReleaseEvidenceAPI(SimpleNamespace(budget=SimpleNamespace(reserve=lambda *args:charged.append(args))))
        for _ in range(14):api.charge('https://api.github.com/log')
        with self.assertRaises(ci.Inconclusive):api.charge('https://api.github.com/log')
        self.assertEqual(len(charged),14)
        with self.assertRaises(ci.Inconclusive):api.get('/actions/jobs/0/logs',text=True)
    def test_redirect_and_final_rate_restrictions_stop_before_further_requests(self):
        from market.watchlist_platform import ReleaseEvidenceAPI
        from types import SimpleNamespace
        import urllib.request
        restricted=[];api=ReleaseEvidenceAPI(SimpleNamespace(budget=SimpleNamespace(restrict=lambda *x:restricted.append(x))))
        for status in (401,403,429,302):
            with self.assertRaisesRegex(w.WatchlistError,'GITHUB_RESTRICTION_DEFER'):
                api.response(status,{'x-ratelimit-remaining':'0','x-ratelimit-reset':'1'})
        self.assertEqual(len(restricted),4)
        calls=[];redirect=ci.SafeRedirect(calls.append,api.response)
        with self.assertRaises(w.WatchlistError):
            redirect.redirect_request(urllib.request.Request('https://api.github.com/log'),None,302,'redirect',
                {'x-ratelimit-remaining':'0'},'https://logs.blob.core.windows.net/log')
        self.assertEqual(calls,[])
    def test_log_response_bytes_are_bounded_and_unavailability_is_not_success(self):
        from unittest.mock import MagicMock
        client=ci.GitHub(REPO,'isolated',max_bytes=1048576)
        response=MagicMock();response.__enter__.return_value.read.return_value=b'x'*1048577
        with patch.object(client.opener,'open',return_value=response),self.assertRaises(ci.Inconclusive):client.get('/actions/jobs/778/logs',text=True)
        for value in ({},[],None):
            g=Graph();g.rows['/actions/runs/777']=value
            with self.assertRaises((ci.Inconclusive,AttributeError)):g.verify()

if __name__=='__main__':unittest.main(verbosity=2)
