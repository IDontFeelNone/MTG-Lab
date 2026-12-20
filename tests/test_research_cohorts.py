"""Original derivative -> one live review -> several isolated native generations."""
from dataclasses import replace
from pathlib import Path
import os
import tempfile
import time
import unittest
from unittest.mock import patch

from canonical_import.mtgjson_factual import FactualAdmissionError, prepare_cohort, stable
from factual_admission_fixture import Fixture, card_key, document, print_key, row
from owner_fixture import approved, reopen
from private_research import cohorts as c
from private_research.owner import OwnerError
from repository import factual_snapshot as native


def population(n):
    doc = document()
    for i, code in enumerate(('FJA', 'FJB')):
        doc['data'][code]['cards'] = [
            row(100*i+j, j, f'Ink Reel {j}', j) for j in range(1, n+1)]
    return doc


class Standing(unittest.TestCase):
    def setUp(self):
        # The single-threaded fixture host must create private files from the
        # first write, even under the default CI mask. Restore after cleanup.
        self.addCleanup(os.umask, os.umask(0o077))

    def directory(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        return d

    def prepare(self, doc=None, batch=2):
        self.fx = Fixture(self.directory().name, source_document=doc or population(2),
                          baseline=False)
        self.assessment = self.fx.assess()
        self.destination = self.directory()
        self.root = Path(self.destination.name)
        self.options = dict(expected_assessment_id=self.assessment.report['assessment_id'],
                            expires=int(time.time())+600, batch_size=batch)
        self.plan = c.plan(self.assessment, self.destination, **self.options)
        self.scope = self.plan.scope
        self.ids = [child['manifest_id'] for child in self.scope['children']]
        self.gate, self.grant = approved(self.directory(), self.scope)

    def append(self, index=0, parent=None, **options):
        return c.commit(self.plan, self.gate, self.grant, expected_parent=parent,
                        expected_manifest_id=self.ids[index], **options)

    def pin(self):
        return self.gate.read_pin(self.grant, self.scope)

    def query(self, head, rollback=None):
        return c.view(self.plan, self.gate, self.grant, expected_head=head,
                      rollback_to=rollback)

    def test_one_review_two_independent_snapshots_and_clean_rebuild(self):
        self.prepare(population(14), 14)
        self.assertEqual(self.scope['quotas'], dict(children=2, cards=14, printings=28))
        with self.assertRaises(FactualAdmissionError) as single:
            prepare_cohort(self.assessment, [card_key(n) for n in range(1, 15)],
                           expected_assessment_id=self.options['expected_assessment_id'])
        self.assertEqual(single.exception.code, 'RESOURCE_BUDGET')
        self.fx.source.unlink()  # No archive read can be needed at commit or query.
        first = self.append()
        self.gate = reopen(self.gate, self.gate.checkpoint)
        second = self.append(1, first)
        # Drop process-local plan and census. Repeat exact preparation without reapproval.
        self.gate = reopen(self.gate, self.gate.checkpoint)
        self.plan = c.plan(self.fx.assess('clean'), self.destination, **self.options)
        full = self.query(second)
        self.assertEqual(len(full.entities), 42)
        for j in range(1, 15):
            self.assertEqual(full.entity(card_key(j)).canonical_values['name'], f'Ink Reel {j}')
            self.assertEqual({p.canonical_identity for p in full.printings(card_key(j))},
                             {print_key(j), print_key(100+j)})
        previous = self.query(second, first)
        self.assertEqual(previous.pin, first)
        self.assertEqual(len(previous.entities), 21)
        self.assertEqual({e.canonical_identity for e in previous.entities},
                         {key(n) for key in (card_key, print_key, lambda x: print_key(100+x))
                          for n in range(1, 8)})
        with self.assertRaises(FactualAdmissionError):
            self.query(second, 'sha256:' + '0'*64)
        for stale in (None, first, second):
            with self.assertRaises(FactualAdmissionError):
                self.append(1, stale)
        self.assertEqual(self.pin(), second)

    def test_cross_child_collision_holds_both_groups_and_dependents(self):
        doc = population(3)
        doc['data']['FJA']['cards'][0]['uuid'] = card_key(2)
        self.prepare(doc)
        self.assertEqual(self.scope['holds']['CROSS_GROUP_IDENTITY_COLLISION'], 2)
        self.assertEqual(self.scope['holds']['held_printings'], 4)
        self.assertEqual(self.scope['quotas'], dict(children=1, cards=1, printings=2))
        self.assertEqual(len(self.query(self.append()).printings(card_key(3))), 2)

    def test_scope_substitution_concurrency_and_stale_evidence(self):
        self.prepare()
        with c._exclusive(self.plan, self.gate, self.grant, None):
            with self.assertRaises(FactualAdmissionError) as busy:
                self.append()
            self.assertEqual(busy.exception.code, 'BUSY')
        with self.assertRaises(FactualAdmissionError):
            self.append(1)
        altered = self.plan.scope
        altered['quotas']['printings'] = 1
        self.plan = replace(self.plan, _scope=stable(altered))
        with self.assertRaises(OwnerError):
            self.append()
        # Even an authentic signature over a misleading scope cannot authorize the child.
        self.gate, self.grant = approved(self.directory(), altered)
        with self.assertRaises(FactualAdmissionError):
            self.append()
        self.assertFalse(any(self.root.iterdir()))

    def test_changed_prestate_and_unsupported_source(self):
        self.prepare()
        with patch.object(c, '_guard', side_effect=AssertionError('late denial')):
            with self.assertRaises(FactualAdmissionError):
                c.plan(replace(self.assessment, _seal=None), self.destination, **self.options)
        fake = replace(self.assessment._profile, material='MIXED_MTGJSON_RELEASE')
        denied = replace(self.assessment, _profile=fake)
        with patch.object(c.FactualAssessment, 'verify', side_effect=AssertionError('late denial')):
            with self.assertRaises(ValueError):
                c.plan(denied, self.destination, **self.options)
        state = self.fx.base / 'canonical/state.json'
        state.write_text(stable(dict(card=dict(new=dict(entity_type='card',
                         values=dict(name='Added Card'), superseded_status=False)))))
        with self.assertRaises(FactualAdmissionError) as stale:
            self.append()
        self.assertEqual(stale.exception.code, 'STALE_PRESTATE')
        self.assertIsNone(self.pin())

    def test_interruption_preserved_then_fresh_child(self):
        self.prepare()
        with patch.object(native.CanonicalPromotionEngine, 'promote', side_effect=InterruptedError):
            with self.assertRaises(FactualAdmissionError):
                self.append()
        self.assertIsNone(self.pin())
        with self.assertRaises(FactualAdmissionError) as recovery:
            self.append()
        self.assertEqual(recovery.exception.code, 'RECOVERY_REQUIRED')
        first = self.append(resume=True)
        self.assertEqual(self.pin(), first)
        self.assertEqual(len(list(self.root.glob('interrupted-*'))), 1)
        # Restoring the operator tree cannot turn its previous index into a current head.
        (self.root / first[7:]).unlink()
        for old in (None, first):
            with self.assertRaises(FactualAdmissionError):
                self.append(1, old)
        self.assertEqual(self.pin(), first)

    def test_failed_durability_and_revocation_at_commit(self):
        self.prepare()
        first = self.append()
        target = self.root / 'snapshots' / self.ids[1][7:]
        sync = native._sync_parent

        def fail(path):
            if target.exists() and path == self.root:
                raise OSError('failed durability')
            sync(path)

        with patch.object(native, '_sync_parent', side_effect=fail):
            with self.assertRaises(FactualAdmissionError):
                self.append(1, first)
        self.assertEqual(self.pin(), first)
        self.assertTrue(target.exists())
        with self.assertRaises(FactualAdmissionError):
            self.append(1, first)
        advance = self.gate.advance

        def revoke(*args):
            self.gate.revoke(self.grant)
            advance(*args)

        with patch.object(self.gate, 'advance', side_effect=revoke):
            with self.assertRaises(OwnerError):
                self.append(1, first, resume=True)
        with self.assertRaises(OwnerError):
            self.query(first)
        self.assertEqual(len(list(self.root.glob('interrupted-*'))), 1)

    def test_alias_quarantine_across_anticipated_children(self):
        doc = population(3)
        doc['data']['FJA']['cards'][1]['identifiers']['scryfallId'] = (
            doc['data']['FJB']['cards'][0]['identifiers']['scryfallId'])
        self.prepare(doc)
        self.assertEqual(self.scope['holds']['STRICT_ALIAS_COLLISION'], 2)
        self.assertEqual(self.scope['holds']['held_printings'], 4)
        self.assertEqual(self.scope['quotas']['cards'], 1)

    def test_nonprivate_derivative_refused_before_consumption(self):
        self.prepare()
        exposed = self.assessment.root / 'index.sqlite3'
        self.assertFalse(exposed.stat().st_mode & 0o077)
        exposed.chmod(0o640)
        with self.assertRaisesRegex(FactualAdmissionError, 'private mode required'):
            self.append()
        self.assertIsNone(self.pin())
        self.assertFalse(list(self.root.iterdir()))

    def test_hardlinks_refused_before_private_file_reads(self):
        self.prepare()
        first = self.append()
        original = Path.read_bytes
        targets = [self.root / 'sequence', self.root / first[7:], self.root / 'snapshots' /
                   self.ids[0][7:] / 'publication.json', self.assessment.root / 'index.sqlite3']
        outside = Path(self.directory().name) / 'alias'
        for path in targets:
            with self.subTest(target=path.name):
                outside.hardlink_to(path)
                def check(p):
                    self.assertNotEqual(p, path)
                    return original(p)
                with patch.object(Path, 'read_bytes', check), self.assertRaises(FactualAdmissionError):
                    self.query(first)
                outside.unlink()


if __name__ == '__main__':
    # Fixed fixture runner. Never accepts an operator path, credential or source.
    import json
    import resource
    os.umask(0o077)
    start = time.perf_counter()
    destination, owner = tempfile.TemporaryDirectory(), tempfile.TemporaryDirectory()
    with tempfile.TemporaryDirectory() as work, destination, owner:
        data = Fixture(work, source_document=population(14), baseline=False)
        assessment = data.assess()
        schedule = c.plan(assessment, destination, batch_size=14, expires=int(time.time())+600,
                          expected_assessment_id=assessment.report['assessment_id'])
        gate, grant = approved(owner, schedule.scope)
        summary = dict(eligibility=assessment.report['counts'], isolated_owner_assertions=1,
                       authorization_scope='isolated-test', generations=[])
        pin = None
        for child in schedule.scope['children']:
            before = time.perf_counter()
            pin = c.commit(schedule, gate, grant, expected_parent=pin,
                           expected_manifest_id=child['manifest_id'])
            elapsed = time.perf_counter()-before
            gate = reopen(gate, gate.checkpoint)
            projected = c.view(schedule, gate, grant, expected_head=pin)
            cards = sum(e.entity_type == 'card' for e in projected.entities)
            summary['generations'].append(dict(cards=cards, printings=len(projected.entities)-cards,
                commit_s=elapsed, commit_reopen_and_query_s=time.perf_counter()-before))
        summary.update(total_s=time.perf_counter()-start,
                       max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                       protected_bytes=sum(p.stat().st_size for d in (destination, owner)
                                           for p in Path(d.name).rglob('*') if p.is_file()))
    print(json.dumps(summary, indent=2))
