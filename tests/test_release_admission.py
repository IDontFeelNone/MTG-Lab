"""Original fixtures, independent simulated authority and real isolated native writes."""
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from canonical_import.mtgjson_factual import identity, stable
from owner_fixture import Authenticator, reopen
from private_research import cohorts
from private_research.owner import OwnerError
from query import CanonicalQueryEngine
from release_intelligence import admission as a
from research_knowledge.policy import Refused
from test_knowledge_population import row, as_data
from test_release_companion import pair


class Admission(unittest.TestCase):
    def setUp(self):
        self.addCleanup(os.umask, os.umask(0o077))
        self.custody = self.directory()
        self.destination = self.directory()
        self.root = Path(self.destination.name)
        self.control = Path(self.custody.name) / 'permit.json'
        self.signer = Ed25519PrivateKey.generate()
        self.auth = Authenticator()
        self.gate = self.auth.gate(self.directory())
        self.auth.enroll(self.gate)

    def directory(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        return temp

    def sign(self, profile):
        signature = self.signer.sign(a.review_message(profile))
        self.control.write_text(stable(dict(profile=profile, signature=signature.hex())))
        self.options['expected_profile_id'] = identity(profile)

    def fixture(self, rows=None, batch_size=2):
        self.rows = rows or [dict(pair(11), oracle_text='incidental-canary'),
                             row(2, 20), pair(10), row(3, 30)]
        raw = as_data(self.rows)
        digest = sha256(raw).hexdigest()
        self.input = self.control.parent / digest
        self.input.write_bytes(raw)
        now = int(time.time())
        self.options = dict(issuer=self.signer.public_key().public_bytes_raw(),
                            expires=now+600, batch_size=batch_size)
        self.profile = a.fixture_profile('2026-01-01', digest, len(raw),
                                         valid_from=now-60, expires=now+1200)
        self.sign(self.profile)

    def prepare(self, *args):
        self.fixture(*args)
        self.schedule = a.plan(self.custody, self.destination, **self.options)
        self.scope = self.schedule.scope
        self.ids = [child['manifest_id'] for child in self.scope['children']]
        self.grant = self.auth.approve(self.gate, self.scope)

    def append(self, index=0, parent=None, **kwargs):
        return a.commit(self.schedule, self.gate, self.grant, expected_parent=parent,
                        expected_manifest_id=self.ids[index], **kwargs)

    def read(self, head, rollback=None):
        return a.view(self.schedule, self.gate, self.grant, expected_head=head, rollback_to=rollback)

    def test_cross_grant_provider_chain(self):
        self.prepare([row(i,i) for i in range(1,10)],1)
        head = None
        for i in range(8):
            head = self.append(i,head)
        previous = self.grant
        second = a.continue_plan(self.schedule,self.gate,previous,expected_head=head)
        self.assertEqual(second.scope['quotas'], dict(children=1,cards=1,printings=1))
        grant = self.auth.approve(self.gate,second.scope)
        self.gate = reopen(self.gate, self.gate.checkpoint)
        restored = a.reopen(self.custody,self.destination,self.gate,grant,
                            expected_head=head,chain=((previous,head),),**self.options)
        final = a.commit(restored,self.gate,grant,expected_parent=head,
                         expected_manifest_id=second.scope['children'][0]['manifest_id'])
        self.assertEqual(len(a.view(restored,self.gate,grant,expected_head=final).entities),18)
        self.assertEqual(len(a.view(restored,self.gate,grant,
                                   expected_head=final,rollback_to=head).entities),16)
        with self.assertRaises(Refused):
            a.continue_plan(restored,self.gate,grant,expected_head=final)
        self.gate.revoke(previous)
        with self.assertRaises(OwnerError):
            a.view(restored,self.gate,grant,expected_head=final)

    def test_cumulative_native_readback_with_faces_and_whole_siblings(self):
        self.prepare()
        self.assertEqual(self.scope['quotas'], dict(children=2, cards=3, printings=4))
        first = self.append()
        self.gate = reopen(self.gate, self.gate.checkpoint)
        second = self.append(1, first)
        self.gate = reopen(self.gate, self.gate.checkpoint)
        with self.assertRaisesRegex(Refused, 'FRESH_DESTINATION_REQUIRED'):
            a.plan(self.custody, self.destination, **self.options)
        with self.assertRaisesRegex(Refused, 'STALE_PARENT'):
            a.reopen(self.custody, self.destination, self.gate, self.grant,
                     expected_head=first, **self.options)
        self.schedule = a.reopen(self.custody, self.destination, self.gate, self.grant,
                                 expected_head=second, **self.options)
        current = self.read(second)
        self.assertEqual(len(current.entities), 7)
        earlier = self.read(second, first)
        self.assertEqual(len(earlier.entities), 3)
        card = 'card.scryfall.' + self.rows[0]['oracle_id']
        self.assertEqual(earlier.entity(card).canonical_values['faces'],
                         [dict(name='Dawn'), dict(name='Night')])
        printings = {p.canonical_identity for p in current.printings(card)}
        self.assertEqual(printings, {'printing.scryfall.' + self.rows[i]['id'] for i in (0, 2)})
        # Re-read typed files through the existing engine, independently of the new view.
        data = self.root / self.ids[0][7:] / 'data'
        engine = CanonicalQueryEngine('magic', games_root=data/'canonical/games', data_root=data)
        self.assertEqual(engine.entity(card).as_dict(), earlier.entity(card).as_dict())
        assertions = engine.entity(card).provenance_summary['evidence_assertions']
        self.assertEqual({a['path'] for a in assertions},
                         {'/id', '/game', '/name', '/normalized_name', '/layout', '/faces'})
        for assertion in assertions:
            self.assertIn(self.profile['sha256'], assertion['notes'])
            self.assertIn(self.profile['release'], assertion['notes'])
            for i in (0, 2):
                self.assertIn(self.rows[i]['id'], assertion['notes'])
        for path in self.root.rglob('*'):
            if path.is_file():
                self.assertNotIn(b'incidental-canary', path.read_bytes())
        with self.assertRaisesRegex(Refused, 'QUOTA_EXHAUSTED'):
            self.append(1, second)
        with self.assertRaisesRegex(Refused, 'STALE_PARENT'):
            self.append(1, first)
        self.assertEqual(self.gate.read_pin(self.grant, self.scope), second)

    def test_late_slot_collision_oversize_duplicate_unlinked_and_cross_kind(self):
        rows = [row(1, 1), row(2, 2), row(3, 3), row(4, 4), row(5, 5),
                row(4, 6), row(5, 7), row(5, 8), row(6, 9),
                dict(row(7, 10), oracle_id=None), row(8, 11), row(9, 12),
                dict(row(2, 13), collector_number='１'), row(3, 3),
                dict(row(9, 14), id=row(8, 11)['oracle_id'])]
        self.prepare(rows)
        self.assertEqual(self.scope['quotas'], dict(children=2, cards=2, printings=3))
        self.assertEqual(self.scope['census']['unlinked_rows'], 1)
        self.assertEqual(self.scope['census']['quarantined_groups'], 5)
        self.assertEqual(self.scope['oversize_groups'], 1)
        first = self.append()
        second = self.append(1, first)
        current = self.read(second)
        self.assertEqual({e.canonical_values['name'] for e in current.entities if e.entity_type == 'card'},
                         {'Beacon 4', 'Beacon 6'})
        self.assertEqual(len(current.printings('card.scryfall.' + row(4, 4)['oracle_id'])), 2)
        self.fixture(rows[::-1])
        reversed_order = a.plan(self.custody, self.directory(), **self.options)
        self.assertEqual(reversed_order.scope['quotas'], self.scope['quotas'])
        self.assertEqual(reversed_order.scope['census'], self.scope['census'])
        self.assertNotEqual(reversed_order.scope['children'], self.scope['children'])

    def test_eight_children_cap_no_offset_and_no_split(self):
        self.prepare([row(i, i) for i in range(1, 202)], 25)
        self.assertEqual(self.scope['quotas'], dict(children=8, cards=200, printings=200))
        self.assertEqual(self.scope['deferred_groups'], 1)
        with self.assertRaisesRegex(Refused, 'WRONG_CHILD'):
            self.append(7)
        for size in (True, 0, 26):
            with self.assertRaisesRegex(Refused, 'INVALID_LIMIT'):
                a.plan(self.custody, self.destination, **dict(self.options, batch_size=size))
        self.fixture([row(1, i) for i in range(1, 27)], 25)
        with self.assertRaisesRegex(Refused, 'NO_WHOLE_GROUPS'):
            a.plan(self.custody, self.destination, **self.options)
        self.assertFalse(any(self.root.iterdir()))

    def test_cross_release_wrong_provider_and_counts_only_scope_refuse(self):
        self.prepare()
        old = self.scope['source_pin']
        for altered in (dict(self.profile, provider='mtgjson'),
                        dict(self.profile, profile='standing-study-v2'),
                        dict(self.profile, revoked=True),
                        dict(self.profile, fields=['name']),
                        dict(self.profile, operations=['private-counts-only'])):
            self.sign(altered)
            with self.assertRaisesRegex(Refused, 'SOURCE_PROFILE'):
                a.plan(self.custody, self.destination, **self.options)
        self.sign(dict(self.profile, release='2026-01-02'))
        revised = a.plan(self.custody, self.destination, **self.options)
        self.assertNotEqual(old, revised.scope['source_pin'])
        self.assertNotEqual(self.ids[0], revised.scope['children'][0]['manifest_id'])
        with self.assertRaisesRegex(Refused, 'SOURCE_PIN'):
            self.append()
        with self.assertRaises(OwnerError):
            a.view(revised, self.gate, self.grant, expected_head=None)
        self.sign(self.profile)
        with self.assertRaisesRegex(Refused, 'SOURCE_AUTHORITY'):
            a.plan(self.custody, self.destination, **dict(self.options, issuer=bytes(32)))
        self.input.write_bytes(self.input.read_bytes().replace(b'canary', b'CANARY'))
        with self.assertRaisesRegex(Refused, 'SOURCE_IDENTITY'):
            self.append()
        self.assertFalse(any(self.root.iterdir()))

    def test_scope_substitution_and_wrong_provider_grants_both_directions(self):
        self.prepare()
        with self.assertRaises(ValueError):
            cohorts.commit(self.schedule, self.gate, self.grant, expected_parent=None,
                           expected_manifest_id=self.ids[0])
        actual = self.grant
        self.grant = self.auth.approve(self.gate, dict(self.scope, policy='normal-layout-factual-mapping-v1'))
        with self.assertRaises(OwnerError):
            self.append()
        self.grant = actual
        self.schedule = replace(self.schedule, _destination=self.directory())
        with self.assertRaisesRegex(Refused, 'DESTINATION_DRIFT'):
            self.append()
        self.schedule = replace(self.schedule, _destination=self.destination)
        # Even a real signature over a misleading display must not select a wider child.
        for altered in (dict(self.scope, fields=['name']), dict(self.scope, quotas={'cards': 1}),
                        dict(self.scope, children=self.scope['children'][1:])):
            self.schedule = replace(self.schedule, _scope=stable(altered))
            self.grant = self.auth.approve(self.gate, altered)
            with self.assertRaisesRegex(Refused, 'REVIEW_SUBSTITUTION'):
                self.append()
        self.assertFalse(any(self.root.iterdir()))

    def test_unsafe_input_output_disposable_lifetime_and_wrong_authority(self):
        self.prepare()
        with self.assertRaisesRegex(Refused, 'HOST_REQUIRED'):
            a.view(self.schedule, self.scope, self.grant, expected_head=None)
        with self.assertRaisesRegex(Refused, 'DISPOSABLE_ROOT_REQUIRED'):
            a.plan(self.custody, self.root, **self.options)
        with self.assertRaisesRegex(Refused, 'INDEPENDENT_ROOTS'):
            a.plan(self.custody, self.custody, **self.options)
        self.input.chmod(0o644)
        with self.assertRaisesRegex(Refused, 'UNSAFE_PRIVATE_INPUT'):
            self.append()
        self.input.chmod(0o600)
        (self.root / 'unexpected').symlink_to(self.input)
        with self.assertRaisesRegex(Refused, 'UNSAFE_INVENTORY'):
            self.append()
        self.destination.cleanup()
        with self.assertRaises((ValueError, OSError)):
            self.append()

    def test_revocation_during_projection_and_no_independent_read_after_revocation(self):
        self.prepare()
        first = self.append()
        original = a.TypedCanonicalProjectionEngine.project

        def revoke(projection, timestamp):
            result = original(projection, timestamp)
            self.gate.revoke(self.grant)
            return result

        with patch.object(a.TypedCanonicalProjectionEngine, 'project', revoke), self.assertRaises(OwnerError):
            self.append(1, first)
        self.assertFalse((self.root / self.ids[1][7:]).exists())
        self.assertTrue((self.root / self.ids[0][7:]).is_dir())
        self.gate = reopen(self.gate, self.gate.checkpoint)
        with self.assertRaises(OwnerError):
            self.read(first)
        with self.assertRaises(OwnerError):
            self.append(1, first, resume=True)

    def test_expiry_and_custodian_revocation(self):
        self.prepare()
        with patch('time.time', return_value=self.scope['expires']), self.assertRaises(OwnerError):
            self.append()
        with patch('time.time', return_value=self.profile['expires']), self.assertRaisesRegex(
                Refused, 'SOURCE_EXPIRED'):
            a.plan(self.custody, self.destination, **self.options)
        self.gate = reopen(self.gate, self.gate.checkpoint)
        self.sign(dict(self.profile, revoked=True))
        with self.assertRaisesRegex(Refused, 'SOURCE_PIN'):
            self.append()
        self.assertFalse(any(self.root.iterdir()))

    def test_stage_failure_never_spends_and_explicit_resume_preserves_failure(self):
        self.prepare()
        with patch.object(a.TypedCanonicalProjectionEngine, 'project', side_effect=OSError), \
                self.assertRaises(OSError):
            self.append()
        self.assertIsNone(self.gate.read_pin(self.grant, self.scope))
        self.assertFalse(self.read(None).entities)
        with self.assertRaisesRegex(Refused, 'RECOVERY_REQUIRED'):
            self.append()
        prior = self.gate.checkpoint
        self.gate = reopen(self.gate, prior)
        self.schedule = a.reopen(self.custody, self.destination, self.gate, self.grant,
                                 expected_head=None, **self.options)
        first = self.append(resume=True)
        self.assertEqual(len(self.read(first).entities), 3)
        self.assertTrue((self.root / ('.interrupted-' + self.ids[0][7:])).is_dir())
        with self.assertRaises(OwnerError):
            reopen(self.gate, prior)

    def test_failed_cas_keeps_ancestor_does_not_adopt_orphan_or_fork(self):
        self.prepare()
        competitor = self.auth.approve(self.gate, self.scope)
        first = self.append()
        with self.assertRaises(OwnerError):
            a.view(self.schedule, self.gate, competitor, expected_head=None)
        with patch.object(self.gate, 'advance', side_effect=OSError), self.assertRaises(OSError):
            self.append(1, first)
        self.gate = reopen(self.gate, self.gate.checkpoint)
        self.assertEqual(len(self.read(first).entities), 3)
        orphan = self.root / self.ids[1][7:] / 'publication.json'
        orphan.write_bytes(b'corrupt-orphan')
        with self.assertRaisesRegex(Refused, 'RECOVERY_REQUIRED'):
            self.append(1, first)
        second = self.append(1, first, resume=True)
        self.assertEqual(len(self.read(second).entities), 7)
        preserved = self.root / ('.interrupted-' + self.ids[1][7:]) / 'publication.json'
        self.assertEqual(preserved.read_bytes(), b'corrupt-orphan')

    def test_tampered_ancestor_and_rehashed_receipt_fail_before_spending(self):
        self.prepare()
        first = self.append()
        generation = self.root / self.ids[0][7:]
        path = next(generation.rglob('card.json'))
        changed = json.loads(path.read_bytes())
        changed['faces'].reverse()
        path.write_text(stable(changed))
        marker = generation / 'publication.json'
        receipt = json.loads(marker.read_bytes())
        receipt['files'][path.relative_to(generation).as_posix()] = dict(
            bytes=path.stat().st_size, sha256=sha256(path.read_bytes()).hexdigest())
        marker.write_text(stable(receipt) + '\n')
        with self.assertRaisesRegex(Refused, 'TYPED_CORRESPONDENCE'):
            self.read(first)
        with self.assertRaisesRegex(Refused, 'TYPED_CORRESPONDENCE'):
            self.append(1, first)
        self.assertEqual(self.gate.read_pin(self.grant, self.scope), first)

    def test_stale_copy_of_revoked_profile_cannot_replace_live_store(self):
        self.prepare()
        stale = self.directory()
        for path in (self.control, self.input):
            (Path(stale.name)/path.name).write_bytes(path.read_bytes())
        original = self.options.copy()
        self.sign(dict(self.profile,revoked=True))
        with self.assertRaises(OwnerError):
            a.reopen(stale, self.destination, self.gate, self.grant,
                     expected_head=None, **original)
        self.schedule = replace(self.schedule, _custody=stale)
        with self.assertRaisesRegex(Refused,'CUSTODY_DRIFT'):
            self.append()
        self.assertFalse(list(self.root.iterdir()))
