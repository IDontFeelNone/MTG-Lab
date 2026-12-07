"""Real isolated persistence, outbox reconciliation and original offline vertical."""
from copy import deepcopy
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from market import watchlist as w
from market.watchlist_store import WatchlistStore,implementation_identity
from market.watchlist_run import SyntheticGitHub,GitHubIssueDelivery
from test_market_watchlist import Fixture,response,EXCLUDED,NOW


class Lifecycle(unittest.TestCase):
    def setUp(self):self.f=Fixture();self.addCleanup(self.f.close)
    def digest(self,result):return self.f.store.read(result['digest_id'])['body']

    def test_complete_vertical_retains_only_market_projection_and_readback(self):
        r=self.f.monitor.run();self.assertEqual(r['status'],'SUCCESS')
        s=self.f.store.state();self.assertEqual(len(s['observations']),10)
        self.assertEqual(len(s['material']),10);self.assertEqual(self.f.remote.posts,1)
        d=self.digest(r);self.assertIn('Scryfall',d['text']);self.assertIn('not offers',d['text'])
        for p in self.f.boundary.root.rglob('*'):
            if p.is_file():self.assertNotIn(EXCLUDED,p.read_text(),str(p))
        archive=self.f.store.export();self.assertNotIn(EXCLUDED,json.dumps(archive))
        self.assertEqual(archive['body']['implementation'],implementation_identity())
        entry=s['outbox'][r['digest_id']];receipt=self.f.store.read(entry['receipt'])['body']
        self.assertEqual(receipt['status'],'ISSUE_READBACK_CONFIRMED');self.assertEqual(receipt['email_arrival'],'NOT_ESTABLISHED')
        for rid in s['observations']:self.assertIsNone(self.f.store.read(rid)['body']['canonical_link'])

    def test_existing_reviewed_link_and_unmapped_subjects_do_not_mutate_canonical(self):
        from test_card_repository import _card,_printing,_source,_write
        from repository.canonical import CanonicalRepository
        from market import ExternalIdentifierMapping,ExternalMappingRepository,MappingSet,MarketObservationRepository
        root=self.f.boundary.root/'synthetic-games'
        _write(root,'magic/game.json',{'id':'magic','name':'Original synthetic game'})
        _write(root,'magic/cards/magic.example/card.json',_card())
        _write(root,'magic/printings/magic.tst.1.en/printing.json',_printing())
        _write(root,'magic/sources/official-source.json',_source())
        canonical=CanonicalRepository('magic',games_root=root)
        before={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*.json')}
        s=self.f.subjects[0];mapping=ExternalIdentifierMapping('magic.tst.1.en','scryfall',s['provider_printing_id'],
            finish=s['finish'],language=s['language'],mapping_status='active',provenance={'review':'original isolated reviewed fixture'})
        mappings=ExternalMappingRepository(self.f.boundary.root/'existing-mappings',canonical)
        mappings.import_document(MappingSet('synthetic-v1',(mapping,),{'scope':'isolated test'}).to_dict())
        self.assertEqual(mappings.resolve('magic.tst.1.en','scryfall',version='synthetic-v1',
            finish=s['finish'],language=s['language']).provider_product_id,s['provider_printing_id'])
        self.f.monitor.run()
        self.assertEqual({str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*.json')},before)
        self.assertEqual(MarketObservationRepository(self.f.boundary.root/'canonical-market').observations(),())
        self.assertTrue(all(self.f.store.read(r)['body']['canonical_link'] is None for r in self.f.store.state()['observations']))

    def test_retry_attempts_remain_bounded_across_interrupted_request(self):
        original=self.f.http.request;calls=[0]
        def interrupt(request):
            calls[0]+=1
            if calls[0]<=3:raise RuntimeError('original synthetic interrupted transport')
            return original(request)
        for attempt in range(3):
            self.f.restart()
            with patch.object(self.f.http,'request',side_effect=interrupt),self.assertRaises(w.WatchlistError):self.f.monitor.run()
        self.f.restart();r=self.f.monitor.run()
        self.assertEqual(r['status'],'PARTIAL');self.assertEqual(calls[0],3)
        self.assertEqual(sum(self.f.store.state()['attempts'].values()),12)

    def test_25_subject_bound_and_subject_removal_keep_history(self):
        f=Fixture(count=25);self.addCleanup(f.close);f.monitor.run()
        self.assertEqual(len(f.http.requests),25)
        old=f.store.state()['observations'][:];f.next()
        cfg=w.configuration(f.subjects[:10],policy_id=f.permit.record['record_id'],now=f.clock.now,
            parent=f.config['record_id']);f.store.configure(cfg);f.monitor.run()
        self.assertTrue(set(old)<=set(f.store.state()['observations']))

    def test_every_configured_interval_uses_last_monitoring_date(self):
        for days in range(1,8):
            with self.subTest(days=days):
                f=Fixture()
                try:
                    cfg=w.configuration(f.subjects,policy_id=f.permit.record['record_id'],now=f.clock.now,
                        parent=f.config['record_id'],interval_days=days)
                    f.store.configure(cfg);f.monitor.run();f.next(days=days-1);f.monitor.run()
                    self.assertEqual(len(f.http.requests),10)
                    f.next(days=1);self.assertEqual(f.monitor.run()['status'],'SUCCESS')
                    self.assertEqual(len(f.http.requests),20)
                finally:f.close()

    def test_week_boundary_and_revision_cannot_bypass_policy_cadence(self):
        self.f.permit=self.f.boundary.authorize(self.f.subjects,days=30,interval_days=7)
        cfg=w.configuration(self.f.subjects,policy_id=self.f.permit.record['record_id'],now=self.f.clock.now,
            parent=self.f.config['record_id'],interval_days=7)
        self.f.restart();self.f.store.configure(cfg);self.f.monitor.run();self.f.next(days=2)
        revised=w.configuration(self.f.subjects,policy_id=self.f.permit.record['record_id'],now=self.f.clock.now,
            parent=cfg['record_id'],interval_days=7,global_thresholds={'absolute_usd':'2','percentage':'20','mode':'OR'})
        self.f.store.configure(revised);self.f.restart();r=self.f.monitor.run()
        self.assertEqual(r['status'],'NO_ACQUISITION_NOT_DUE');self.assertEqual(len(self.f.http.requests),10)

    def test_no_duplicate_on_same_window_restart_and_retained_success_reuse(self):
        self.f.monitor.run();requests=len(self.f.http.requests);self.f.restart()
        self.assertEqual(self.f.monitor.run()['status'],'REUSED_COMPLETE_RUN')
        self.assertEqual(len(self.f.http.requests),requests);self.assertEqual(self.f.remote.posts,1)

    def test_cumulative_changes_previous_vs_material_and_nonmaterial_retained(self):
        self.f.monitor.run();baseline=deepcopy(self.f.store.state()['material'])
        self.f.next('10.50');r=self.f.monitor.run();self.assertEqual(self.f.store.state()['material'],baseline)
        self.assertTrue(all(not x['material']['material'] for x in self.digest(r)['comparisons']))
        self.f.next('11');r=self.f.monitor.run();d=self.digest(r)
        self.assertTrue(all(x['material']['material'] and not x['previous']['material'] for x in d['comparisons']))
        self.assertEqual(len(self.f.store.state()['observations']),30)
        self.assertNotEqual(self.f.store.state()['material'],baseline)

    def test_missing_observations_preserve_both_priced_baselines(self):
        self.f.monitor.run();before=self.f.store.state();self.f.next(None)
        self.f.monitor.run();after=self.f.store.state()
        self.assertEqual(after['previous'],before['previous']);self.assertEqual(after['material'],before['material'])
        self.assertEqual(len(after['observations']),20)

    def test_threshold_revision_preserves_baseline_and_removed_history(self):
        self.f.monitor.run();before=self.f.store.state();self.f.next('10.50')
        t={'absolute_usd':'0.1','percentage':'1','mode':'OR'}
        cfg=w.configuration(self.f.subjects,policy_id=self.f.permit.record['record_id'],now=self.f.clock.now,
            parent=self.f.config['record_id'],global_thresholds=t)
        self.f.store.configure(cfg);r=self.f.monitor.run()
        self.assertTrue(all(x['material']['reference']==before['material'][x['subject_id']] for x in self.digest(r)['comparisons']))
        self.assertTrue(all(x['material']['material'] for x in self.digest(r)['comparisons']))
        self.assertTrue(set(before['observations'])<=set(self.f.store.state()['observations']))

    def test_per_subject_override_changes_only_matching_subject(self):
        self.f.monitor.run();self.f.next('10.50');sid=self.f.subjects[0]['subject_id']
        cfg=w.configuration(self.f.subjects,policy_id=self.f.permit.record['record_id'],now=self.f.clock.now,
            parent=self.f.config['record_id'],overrides={sid:{'absolute_usd':'0.1','percentage':'1','mode':'OR'}})
        self.f.store.configure(cfg);d=self.digest(self.f.monitor.run())
        self.assertEqual([x['subject_id'] for x in d['comparisons'] if x['material']['material']],[sid])

    def test_429_defers_remaining_without_retries_and_preserves_diagnostic(self):
        first=sorted(self.f.subjects,key=lambda s:s['subject_id'])[0]
        self.f.http.responses[first['provider_printing_id']]=[(429,b'NO_RETAIN',{})]
        d=self.digest(self.f.monitor.run());self.assertEqual(len(self.f.http.requests),1)
        states=[self.f.store.read(r)['body']['state'] for r in d['observations']]
        self.assertEqual(states.count('RATE_LIMITED'),1);self.assertEqual(states.count('DEFERRED'),9)
        self.assertEqual(d['acquisition_status'],'FAILED')
        self.assertIn('valid collections 0/10',d['text']);self.assertIn('Evaluated',d['text'])
        self.assertEqual(d['implementation_id'],implementation_identity())

    def test_restricted_response_stops_and_permanent_failure_does_not_retry(self):
        first=sorted(self.f.subjects,key=lambda s:s['subject_id'])[0]
        self.f.http.responses[first['provider_printing_id']]=[(403,b'PRIVATE_BODY',{})]
        self.f.monitor.run();self.assertEqual(len(self.f.http.requests),1)
        self.f.next();self.f.monitor.run();self.assertEqual(len(self.f.http.requests),1)
        other=Fixture();self.addCleanup(other.close)
        other.http.responses[first['provider_printing_id']]=[(404,b'NO_RETAIN',{})]
        r=other.monitor.run();self.assertEqual(r['status'],'PARTIAL');self.assertEqual(len(other.http.requests),10)

    def test_429_restart_does_not_automatically_retry_provider_restriction(self):
        first=sorted(self.f.subjects,key=lambda s:s['subject_id'])[0]
        self.f.http.responses[first['provider_printing_id']]=[(429,b'',{})]
        self.f.monitor.run();self.f.next();self.f.restart();d=self.digest(self.f.monitor.run())
        self.assertEqual(len(self.f.http.requests),1);self.assertIn('PROVIDER_RESTRICTION_REQUIRES_REVIEW',d['health'])

    def test_transient_retry_bound_rate_spacing_and_request_receipts(self):
        first=sorted(self.f.subjects,key=lambda s:s['subject_id'])[0]
        self.f.http.responses[first['provider_printing_id']]=[(503,b'',{}),(408,b'',{}),response(first)]
        self.f.monitor.run();self.assertEqual(len(self.f.http.requests),12)
        self.assertEqual(sum(self.f.store.state()['attempts'].values()),12)
        self.assertGreaterEqual(self.f.clock.elapsed,11)
        self.f.next();self.f.http.responses[first['provider_printing_id']]=[(503,b'',{})]
        self.f.monitor.run();self.assertEqual(len(self.f.http.requests),24)

    def test_no_overlapping_run_and_run_resource_budget_refuses(self):
        with self.f.store.locked(),self.assertRaisesRegex(w.WatchlistError,'RUN_ALREADY_ACTIVE'):self.f.monitor.run()
        original=self.f.service.collect
        def slow(*a,**kw):self.f.clock.sleep(600);return original(*a,**kw)
        with patch.object(self.f.service,'collect',side_effect=slow),self.assertRaisesRegex(w.WatchlistError,'RUN_BUDGET'):self.f.monitor.run()
        self.assertEqual(len(self.f.http.requests),0)

    def test_failed_delivery_never_advances_material_until_confirmed(self):
        self.f.remote.mode='FAIL_BEFORE';r=self.f.monitor.run();s=self.f.store.state()
        self.assertEqual(s['material'],{});self.assertEqual(s['outbox'][r['digest_id']]['status'],'FAILED')
        self.f.remote.mode='OK';self.f.restart();self.f.monitor.run()
        self.assertEqual(len(self.f.store.state()['material']),10);self.assertEqual(self.f.remote.posts,1)

    def test_ambiguous_post_reconciles_readback_without_blind_resend(self):
        self.f.remote.mode='TIMEOUT_AFTER';r=self.f.monitor.run();s=self.f.store.state()
        self.assertEqual(s['material'],{});self.assertEqual(s['outbox'][r['digest_id']]['status'],'DELIVERY_UNCERTAIN')
        self.assertEqual(self.f.remote.posts,1);self.f.remote.mode='OK';self.f.restart();self.f.monitor.run()
        self.assertEqual(self.f.remote.posts,1);self.assertEqual(len(self.f.store.state()['material']),10)

    def test_uncertain_intent_without_remote_match_does_not_post(self):
        self.f.remote.mode='FAIL_BEFORE';r=self.f.monitor.run();state=self.f.store.state()
        state['outbox'][r['digest_id']]['status']='DELIVERY_UNCERTAIN';self.f.store.commit(state)
        self.f.remote.mode='OK';self.f.restart();self.f.monitor.run()
        self.assertEqual(self.f.remote.posts,0);self.assertFalse(self.f.store.state()['material'])

    def test_wrong_private_destination_and_tampered_readback_refuse(self):
        self.f.remote.repository['private']=False;r=self.f.monitor.run()
        self.assertEqual(self.f.remote.posts,0);self.assertFalse(self.f.store.state()['material'])
        self.assertEqual(self.f.store.state()['outbox'][r['digest_id']]['status'],'DELIVERY_UNCERTAIN')
        self.f.remote.repository['private']=True
        # New isolated fixture tests content mismatch after a successful side effect.
        other=Fixture(mode='TAMPER_READBACK');self.addCleanup(other.close);other.monitor.run()
        self.assertEqual(other.remote.posts,1);self.assertFalse(other.store.state()['material'])

    def test_health_late_stale_failure_and_provider_update_unknown(self):
        self.f.monitor.run();self.f.next(days=3);self.f.prices('10')
        first=sorted(self.f.subjects,key=lambda s:s['subject_id'])[0]
        self.f.http.responses[first['provider_printing_id']]=[(404,b'',{})]
        d=self.digest(self.f.monitor.run())
        for code in ('STALE_COLLECTION','MISSED_OR_LATE_WINDOW','PROVIDER_UPDATE_TIME_UNKNOWN'):self.assertIn(code,d['health'])
        self.f.next();d=self.digest(self.f.monitor.run());self.assertIn('PRIOR_ACQUISITION_FAILURE',d['health'])

    def test_record_integrity_immutable_and_interrupted_atomic_head(self):
        self.f.monitor.run();s=self.f.store.state();rid=s['observations'][0]
        path=self.f.store.root/'records'/(rid[7:]+'.json');old=path.read_bytes();path.write_bytes(old+b' ')
        with self.assertRaises(w.WatchlistError):self.f.store.state()
        path.write_bytes(old);before=(self.f.store.root/'state.json').read_bytes()
        with patch('market.watchlist_store.os.replace',side_effect=OSError('synthetic interruption')):
            with self.assertRaises(OSError):self.f.store.commit(s)
        self.assertEqual((self.f.store.root/'state.json').read_bytes(),before);self.f.restart();self.f.store.state()

    def test_interrupted_record_install_can_recover_without_partial_record(self):
        original=self.f.store.put
        with patch('market.watchlist_store.os.link',side_effect=OSError('isolated write interruption')):
            with self.assertRaises(OSError):self.f.monitor.run()
        self.assertEqual(self.f.store.state()['observations'],[])
        self.f.restart();self.f.monitor.run();self.assertEqual(len(self.f.store.state()['observations']),10)

    def test_store_and_delivery_symlink_or_path_substitution_refuse(self):
        self.f.store.root=self.f.boundary.root/'other'
        with self.assertRaisesRegex(w.WatchlistError,'STORE_PATH'):self.f.store.state()
        self.f.restart();self.f.remote.path=self.f.boundary.root/'other.json'
        self.f.monitor.run();self.assertFalse(self.f.store.state()['material'])

    def test_zero_baseline_or_policy_and_missing_in_actual_lifecycle(self):
        f=Fixture(price='0');self.addCleanup(f.close);f.monitor.run();f.next('2')
        cfg=w.configuration(f.subjects,policy_id=f.permit.record['record_id'],now=f.clock.now,parent=f.config['record_id'],
            global_thresholds={'absolute_usd':'1','percentage':'10','mode':'OR'})
        f.store.configure(cfg);r=f.monitor.run();d=f.store.read(r['digest_id'])['body']
        self.assertTrue(all(x['material']['state']=='ZERO_BASELINE' and x['material']['material'] for x in d['comparisons']))
        self.assertTrue(all(x['material']['percentage_change'] is None for x in d['comparisons']))

    def test_interrupted_acquisition_reuses_committed_subjects(self):
        original=self.f.service.collect;calls=[0]
        def interrupt(*a,**kw):
            calls[0]+=1
            if calls[0]==4:raise w.WatchlistError('SYNTHETIC_INTERRUPTION')
            return original(*a,**kw)
        with patch.object(self.f.service,'collect',side_effect=interrupt),self.assertRaises(w.WatchlistError):self.f.monitor.run()
        self.assertEqual(len(self.f.store.state()['observations']),3)
        self.f.restart();self.f.monitor.run();self.assertEqual(len(self.f.http.requests),10)

    def test_next_day_recovery_compares_retained_partial_priced_observations(self):
        original=self.f.service.collect;calls=[0]
        def interrupt(*a,**kw):
            calls[0]+=1
            if calls[0]==4:raise w.WatchlistError('SYNTHETIC_INTERRUPTION')
            return original(*a,**kw)
        with patch.object(self.f.service,'collect',side_effect=interrupt),self.assertRaises(w.WatchlistError):self.f.monitor.run()
        retained=self.f.store.state()['observations'][:];self.f.next('11');self.f.restart()
        d=self.digest(self.f.monitor.run())
        references={x['previous']['reference'] for x in d['comparisons']}
        self.assertTrue(set(retained)<=references)
        self.assertTrue(all(x['previous']['absolute_change']=='1' for x in d['comparisons'] if x['previous']['reference'] in retained))
        self.assertTrue(all(x['material']['state']=='INITIAL_BASELINE' for x in d['comparisons']))

    def test_closing_policy_revocation_refuses_response_retention(self):
        original=self.f.http.request
        def revoke(*a):
            result=original(*a);self.f.boundary.revoked=True;return result
        with patch.object(self.f.http,'request',side_effect=revoke),self.assertRaisesRegex(w.WatchlistError,'POLICY_REVOKED'):self.f.monitor.run()
        self.f.boundary.revoked=False;self.assertEqual(self.f.store.state()['observations'],[])

    def test_export_restore_independent_local_fixture_and_delivery_reconciliation(self):
        self.f.monitor.run();archive=self.f.store.export();before=self.f.store.state()
        self.f.store.root.rename(self.f.boundary.root/'retired-synthetic-store')
        restored=WatchlistStore(self.f.permit);restored.restore(archive)
        self.assertEqual(restored.state(),before);self.f.restart();self.f.monitor.run();self.assertEqual(self.f.remote.posts,1)
        bad=deepcopy(archive);bad['body']['implementation']='sha256:'+'0'*64;bad=w.sealed(bad['kind'],bad['body'])
        with self.assertRaisesRegex(w.WatchlistError,'RECOVERY_IMPLEMENTATION'):restored.restore(bad)

    def test_coherently_rehashed_unconfirmed_baseline_and_delivery_drift_refuse(self):
        self.f.monitor.run();s=self.f.store.state();self.f.next('10.50');self.f.monitor.run();s=self.f.store.state()
        s['material']=deepcopy(s['previous']);self.f.store.commit(s)
        with self.assertRaisesRegex(w.WatchlistError,'UNCONFIRMED_MATERIAL_BASELINE'):self.f.store.state()


if __name__=='__main__':unittest.main()
