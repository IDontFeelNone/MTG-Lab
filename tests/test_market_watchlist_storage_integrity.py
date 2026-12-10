"""Native synthetic record substitution and recovery publication regressions."""
from copy import deepcopy
import ast
import inspect
from pathlib import Path
import textwrap
import unittest
from unittest.mock import patch

from market import watchlist as w
from market.watchlist_store import WatchlistStore, implementation_identity
from test_market_watchlist import Fixture, NOW
import storage_integrity_preservation as guard


class StorageIntegrity(unittest.TestCase):
    def setUp(self):
        self.f=Fixture()
        self.addCleanup(self.f.close)

    def substitute(self,requested,replacement):
        actual=self.f.store.put(replacement)
        self.assertNotEqual(requested,actual)
        path=self.f.store.root/'records'/(requested[7:]+'.json')
        path.write_bytes(w.documents.owned(replacement,limit=131072))
        return actual

    def test_valid_record_under_another_filename_refuses_direct_read(self):
        requested=self.f.config['record_id']
        other=w.configuration(self.f.subjects,policy_id=self.f.permit.record['record_id'],now=NOW,
            parent=requested,global_thresholds={'absolute_usd':'9','percentage':'90','mode':'OR'})
        actual=self.substitute(requested,other)
        self.assertEqual(self.f.store.read(actual),other)
        for _ in range(2):
            with self.assertRaisesRegex(w.WatchlistError,'RECORD_ID_MISMATCH'):
                self.f.store.read(requested)
        with self.assertRaisesRegex(w.WatchlistError,'IMMUTABLE_CONFLICT'):
            self.f.store.put(self.f.config)

    def test_configuration_substitution_blocks_state_export_and_monitor(self):
        requested=self.f.config['record_id']
        other=w.configuration(self.f.subjects,policy_id=self.f.permit.record['record_id'],now=NOW,parent=requested)
        self.substitute(requested,other)
        before=(self.f.store.root/'state.json').read_bytes()
        for consumer in (self.f.store.state,self.f.store.export,self.f.monitor.run):
            with self.subTest(consumer=consumer.__name__),self.assertRaisesRegex(w.WatchlistError,'RECORD_ID_MISMATCH'):
                consumer()
        self.assertEqual((self.f.store.root/'state.json').read_bytes(),before)
        self.assertEqual(self.f.http.requests,[])
        self.assertEqual(self.f.remote.posts,0)

    def test_priced_baseline_substitution_refuses_after_restart(self):
        self.f.monitor.run()
        state=self.f.store.state();rid=state['observations'][0]
        old=self.f.store.read(rid)['body']
        substitute=w.observation(old['subject'],state='PRICED',retrieved_at=w.time(old['retrieved_at']),
            policy_id=old['policy_id'],projection={'price':'777'})
        actual=self.substitute(rid,substitute)
        self.assertEqual(self.f.store.read(actual)['body']['price'],'777')
        before=(self.f.store.root/'state.json').read_bytes()
        requests=len(self.f.http.requests);posts=self.f.remote.posts
        self.f.restart()
        for consumer in (lambda:self.f.store.read(rid),self.f.store.state,self.f.store.export,self.f.monitor.run):
            with self.assertRaisesRegex(w.WatchlistError,'RECORD_ID_MISMATCH'):consumer()
        self.assertEqual((self.f.store.root/'state.json').read_bytes(),before)
        self.assertEqual(len(self.f.http.requests),requests)
        self.assertEqual(self.f.remote.posts,posts)

    def empty_store(self):
        self.f.store.root.rename(self.f.boundary.root/'retired-original-synthetic-store')
        return WatchlistStore(self.f.permit)

    def test_invalid_recovery_never_publishes_head_and_valid_retry_recovers(self):
        self.f.monitor.run();archive=self.f.store.export();expected=self.f.store.state()
        requests=len(self.f.http.requests);posts=self.f.remote.posts
        restored=self.empty_store()
        for attack,error in (('material','UNCONFIRMED_MATERIAL_BASELINE'),
                ('version','STATE_SHAPE'),('missing_record','STORE_INTEGRITY')):
            with self.subTest(attack=attack):
                body=deepcopy(archive['body'])
                if attack=='material':body['state']['material']={}
                elif attack=='version':body['state']['version']='unsupported-synthetic-version'
                else:body['state']['observations'].append('sha256:'+'0'*64)
                bad=w.sealed(archive['kind'],body)
                self.assertEqual(w.verify(bad),bad)  # Coherent integrity is insufficient.
                with self.assertRaisesRegex(w.WatchlistError,error):restored.restore(bad)
                self.assertFalse((restored.root/'state.json').exists())
                self.assertFalse((restored.root/'state.next').exists())
                empty=restored.state()
                self.assertEqual(empty['configs'],[])
                self.assertEqual(empty['observations'],[])
                self.assertEqual(empty['material'],{})
                for record in archive['body']['records']:
                    self.assertEqual(restored.read(record['record_id']),record)
        restored.restore(archive)
        self.assertEqual(restored.state(),expected)
        self.f.restart()
        self.assertEqual(self.f.monitor.run()['status'],'REUSED_COMPLETE_RUN')
        self.assertEqual(len(self.f.http.requests),requests)
        self.assertEqual(self.f.remote.posts,posts)

    def test_restore_validates_before_atomic_replace_and_interruption_retries(self):
        self.f.monitor.run();archive=self.f.store.export();expected=self.f.store.state()
        restored=self.empty_store()
        with patch('market.watchlist_store.os.replace',side_effect=OSError('original synthetic interruption')):
            with self.assertRaises(OSError):restored.restore(archive)
        self.assertFalse((restored.root/'state.json').exists())
        self.assertFalse((restored.root/'state.next').exists())
        self.assertEqual(restored.state()['observations'],[])
        restored.restore(archive)
        self.assertEqual(restored.state(),expected)

    def test_existing_valid_head_and_immutable_records_survive_refused_restore(self):
        self.f.monitor.run();archive=self.f.store.export()
        before={p.relative_to(self.f.store.root).as_posix():p.read_bytes()
            for p in self.f.store.root.rglob('*.json')}
        with self.assertRaisesRegex(w.WatchlistError,'RESTORE_REQUIRES_EMPTY_STORE'):
            self.f.store.restore(archive)
        self.assertEqual({p.relative_to(self.f.store.root).as_posix():p.read_bytes()
            for p in self.f.store.root.rglob('*.json')},before)
        self.f.store.state()

    def test_old_implementation_archive_is_not_silently_rebound(self):
        self.f.monitor.run();body=deepcopy(self.f.store.export()['body'])
        body['implementation']=guard.OLD_IMPLEMENTATION
        archive=w.sealed('watchlist-synthetic-recovery-v1',body)
        restored=self.empty_store()
        self.assertNotEqual(implementation_identity(),guard.OLD_IMPLEMENTATION)
        with self.assertRaisesRegex(w.WatchlistError,'RECOVERY_IMPLEMENTATION'):restored.restore(archive)
        self.assertFalse((restored.root/'state.json').exists())
        self.assertEqual(list((restored.root/'records').iterdir()),[])

    def test_state_checks_are_preserved_and_shared_with_restore(self):
        raw=guard.preceding_bytes('src/market/watchlist_store.py',Path(inspect.getfile(WatchlistStore)).read_bytes())
        old=ast.parse(raw)
        before=next(n for n in ast.walk(old) if isinstance(n,ast.FunctionDef) and n.name=='state')
        shared=ast.parse(textwrap.dedent(inspect.getsource(WatchlistStore._validate_state))).body[0]
        # Only the former acquisition prefix moves; all validation expressions remain identical.
        start=next(i for i,n in enumerate(before.body) if isinstance(n,ast.Expr)
            and isinstance(n.value,ast.Call) and n.value.args and isinstance(n.value.args[-1],ast.Constant)
            and n.value.args[-1].value=='STATE_SHAPE')
        self.assertEqual([ast.dump(n) for n in before.body[start:]],
            [ast.dump(n) for n in shared.body[1:]])

    def test_exact_repair_pins_and_all_historical_ledgers_are_unchanged(self):
        ledger=guard.ledger()
        from watchlist_activation_preservation import preceding_bytes,predecessor_runtime,ledger as successor
        self.assertEqual(predecessor_runtime(),ledger['new_implementation'])
        from release_evidence_preservation import implementation_identity as reviewed_identity
        self.assertEqual(reviewed_identity(),successor()['successor_implementation'])
        for name,row in ledger['replacements'].items():
            raw=preceding_bytes(name,(guard.ROOT/name).read_bytes())
            self.assertEqual(guard.pin(raw),row['new'])
            self.assertEqual(guard.pin(guard.preceding_bytes(name,raw)),row['old'])
            for bad in (raw+b'foreign',raw[:-1],None,bytearray(raw)):
                with self.assertRaises(AssertionError):guard.preceding_bytes(name,bad)
        for name,pin in ledger['historical_ledgers'].items():
            self.assertEqual(guard.pin((guard.ROOT/name).read_bytes()),pin,name)
        for name,pin in ledger['additions'].items():
            self.assertEqual(guard.pin(preceding_bytes(name,(guard.ROOT/name).read_bytes())),pin,name)


if __name__=='__main__':unittest.main()
