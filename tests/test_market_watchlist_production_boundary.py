"""Independent offline authority/transport diagnostics, not activation evidence."""
from copy import deepcopy
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import time
import unittest
from uuid import UUID

from cryptography.hazmat.primitives.asymmetric import rsa

from market import watchlist as w
from market import watchlist_authority as a
from market.watchlist_operation import run_verified
from market.watchlist_platform import PlatformHTTP,ScryfallHTTPS
from market.watchlist_service import request_document
from market.watchlist_store import WatchlistStore,production_recovery,RECOVERY_BYTES
from market_production_fixture import ControlledProduction,git
from test_market_watchlist import Fixture,EXCLUDED


class ProductionBoundaryDiagnostics(unittest.TestCase):
    def fixture(self,count=10):
        f=ControlledProduction(count);self.addCleanup(f.close);return f

    def test_signed_workflow_without_exact_owner_review_cannot_issue_policy(self):
        f=self.fixture()
        for user,state,commit in ((None,'APPROVED',f.proposal_head),
                ({'id':42,'type':'User'},'APPROVED',f.proposal_head),
                ({'id':int(a.OWNER_ID),'type':'User'},'COMMENTED',f.proposal_head),
                ({'id':int(a.OWNER_ID),'type':'User'},'APPROVED','9'*40)):
            f.review.update(user=user,state=state,commit_id=commit)
            with self.subTest(state=state,commit=commit),self.assertRaisesRegex(w.WatchlistError,'OWNER_APPROVAL_REQUIRED'):
                f.authority().issue()
        self.assertEqual(f.posts,0)
        self.assertFalse(any(h=='api.scryfall.com'for _,h,_,_ in f.requests))

    def test_signature_issuer_audience_repository_workflow_release_and_expiry_refuse(self):
        f=self.fixture()
        changes=({'iss':'https://example.invalid'}, {'aud':'mtg-lab:canonical-admission'},
            {'repository':'IDontFeelNone/another-repo'}, {'workflow_sha':'9'*40},
            {'exp':int(f.now.timestamp())}, {'runner_environment':'self-hosted'})
        for change in changes:
            c=f.claims();c.update(change)
            with self.subTest(change=change),self.assertRaises(w.WatchlistError):f.authority(f.token(c)).issue()
        foreign=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        with self.assertRaisesRegex(w.WatchlistError,'PLATFORM_SIGNATURE'):f.authority(f.token(key=foreign)).issue()
        f.overrides[('GET','api.github.com','/repos/'+a.PUBLIC_REPOSITORY+'/actions/runs/777')]=(200,{'head_sha':'9'*40})
        with self.assertRaisesRegex(w.WatchlistError,'RELEASE_NOT_VALIDATED'):f.authority().issue()

    def test_owner_review_drift_and_destination_changes_are_freshly_revalidated(self):
        f=self.fixture();permit=f.authority().issue()
        for attack in ('review','private','repository','suspend','closed'):
            old=(deepcopy(f.review),deepcopy(f.repo),deepcopy(f.pr))
            if attack=='review':f.review['state']='CHANGES_REQUESTED'
            if attack=='private':f.repo['private']=False
            if attack=='repository':f.repo['id']=99999
            if attack=='suspend':f.pr['labels']=[{'name':'market-suspended'}]
            if attack=='closed':f.pr['state']='closed'
            with self.subTest(attack=attack),self.assertRaises(w.WatchlistError):permit.check()
            f.review,f.repo,f.pr=old
        permit.check()
        self.assertFalse(any(h=='api.scryfall.com'for _,h,_,_ in f.requests))

    def test_missing_quota_and_caller_approval_strings_do_not_authorize(self):
        f=self.fixture();body=deepcopy(f.policy['body']);body['quota']={};f.policy=w.sealed(f.policy['kind'],body)
        with self.assertRaisesRegex(w.WatchlistError,'SOURCE_QUOTA_UNVERIFIED'):f.authority().issue()
        for value in ('APPROVED',json.dumps(f.policy)):
            with self.assertRaises(w.WatchlistError):f.authority(value).issue()
        with self.assertRaises(w.WatchlistError):a.ProductionPermit('APPROVED')
        self.assertEqual(f.posts,0)

    def test_production_transport_destination_bounds_and_excluded_field_minimization(self):
        f=self.fixture();permit=f.authority().issue();transport=ScryfallHTTPS(permit)
        request=request_document(f.subjects[0]);bad=deepcopy(request);bad['url']='https://example.invalid/cards/x'
        with self.assertRaisesRegex(w.WatchlistError,'TRANSPORT_DESTINATION'):transport.request(bad)
        for url in ('http://api.scryfall.com/cards/x','https://api.scryfall.com:443/cards/x','https://api.github.com@evil.invalid/x'):
            with self.subTest(url=url),self.assertRaises(w.WatchlistError):PlatformHTTP().request('GET',url)
        result=run_verified(f.authority());self.assertEqual(result['status'],'SUCCESS');self.assertEqual(f.posts,1)
        for path in f.records.rglob('*'):
            if path.is_file()and'.git'not in path.parts:self.assertNotIn(EXCLUDED.encode(),path.read_bytes())
        self.assertNotIn(EXCLUDED,json.dumps(f.comments));self.assertEqual(f.network_errors,[])
        for _,host,_,headers in f.requests:
            self.assertIn('MTGLab-Watchlist',headers.get('User-Agent',''))
            if host!='api.github.com':self.assertNotIn('Authorization',headers)
        self.assertEqual(git(f.remote,'rev-parse','market-state'),git(f.records,'rev-parse','HEAD'))

    def test_native_quota_exhaustion_blocks_before_external_notification(self):
        f=self.fixture();f.github_budget=1000
        with self.assertRaises(w.WatchlistError):run_verified(f.authority())
        self.assertEqual(f.posts,0)
        self.assertGreater(sum(h=='api.github.com'for _,h,_,_ in f.requests),1000)
        head=json.loads((f.records/'operations/state.json').read_bytes())['body']
        self.assertLess(len(head['observations']),len(f.subjects))
        self.assertEqual(head['material'],{})
        self.assertEqual(head['outbox'],{})
        # An incomplete attempt is not a successful run or permission to resend.
        self.assertTrue(any(not r['complete']for r in head['runs'].values()))


class ProductionRecoveryDiagnostics(unittest.TestCase):
    def test_full_25_subject_30_cycle_v2_recovery_and_invalid_head_refusal(self):
        f=Fixture(count=25);self.addCleanup(f.close)
        for day in range(30):
            if day:f.next(str(10+day))
            self.assertEqual(f.monitor.run()['status'],'SUCCESS')
        archive=f.store.export_production();raw=w.documents.owned(archive,limit=RECOVERY_BYTES)
        self.assertGreater(len(raw),1048576);self.assertLess(len(raw),RECOVERY_BYTES)
        self.assertEqual(len(archive['body']['records']),841)
        self.assertEqual(len(archive['body']['state']['observations']),750)
        expected=f.store.state();f.store.root.rename(f.boundary.root/'old-store');store=WatchlistStore(f.permit)
        body=deepcopy(archive['body']);body['state']['material']={}
        with self.assertRaisesRegex(w.WatchlistError,'UNCONFIRMED_MATERIAL_BASELINE'):store.restore_production(production_recovery(body))
        self.assertFalse((store.root/'state.json').exists())
        store.restore_production(archive);self.assertEqual(store.state(),expected)
        self.assertNotIn(EXCLUDED,raw.decode())
        self.assertEqual(archive['kind'],'watchlist-production-recovery-v2')
        # This is native isolated recovery evidence, not a live operational export.
