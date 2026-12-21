"""Cross-grant challenges using bounded, entirely authored disposable populations."""
import os
import tempfile
import time
import unittest
from unittest.mock import patch

from canonical_import.mtgjson_factual import FactualAdmissionError
from factual_admission_fixture import Fixture, card_key, document, row
from owner_fixture import Authenticator, reopen
from private_research import cohorts as c
from private_research.owner import OwnerError
from repository import factual_snapshot as native


class Sequence(unittest.TestCase):
    def directory(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return directory

    def prepare(self, count, batch):
        self.addCleanup(os.umask, os.umask(0o077))
        data = document()
        del data['data']['FJB']
        data['data']['FJA']['cards'] = [row(j, j, f'Vector {j}', j) for j in range(1, count+1)]
        self.source = Fixture(self.directory().name, source_document=data, baseline=False)
        self.a = self.source.assess()
        self.root = self.directory()
        self.auth = Authenticator()
        self.gate = self.auth.gate(self.directory())
        self.auth.enroll(self.gate)
        self.options = dict(expected_assessment_id=self.a.report['assessment_id'],
                            expires=int(time.time())+1200, batch_size=batch)
        self.first = c.plan(self.a, self.root, **self.options)

    def test_201_planning(self):
        self.prepare(201, 25)
        self.assertEqual(self.first.scope['quotas'], dict(children=8, cards=200, printings=200))
        self.assertEqual(self.first.scope['deferred_groups'], 1)
        self.assertEqual([key for group in self.first._groups for key in group],
                         [card_key(i) for i in range(1, 201)])
        # A new location has no independently authenticated predecessor.
        fresh = c.plan(self.a, self.directory(), **self.options)
        self.assertEqual(self.first._groups, fresh._groups)
        with self.assertRaises(ValueError):
            c.plan(self.a, self.root, **self.options, gate=self.gate,
                   predecessors=(('unknown', 'sha256:'+'0'*64, self.options['expires']),))

    def test_two_signed_sequences(self):
        self.prepare(9, 1)
        old = self.auth.approve(self.gate, self.first.scope)
        pins = []
        parent = None
        for child in self.first.scope['children']:
            parent = c.commit(self.first, self.gate, old, expected_parent=parent,
                              expected_manifest_id=child['manifest_id'])
            pins.append(parent)
        self.assertEqual(len(set(pins)), 8)
        self.gate = reopen(self.gate, self.gate.checkpoint)
        previous = c.view(self.first, self.gate, old, expected_head=parent)
        self.assertEqual(len(previous.entities), 16)
        first_expiry = self.options['expires']
        options = dict(self.options, expires=first_expiry+10)
        chain = ((old, parent, first_expiry),)

        def compile_after(links=chain, **changes):
            return c.plan(self.a, self.root, gate=self.gate, predecessors=links,
                          **dict(options, **changes))

        for link in (((old, pins[-2], first_expiry),), chain*2, ((old, parent, first_expiry+1),)):
            with self.assertRaises(ValueError):
                compile_after(link)
        with self.assertRaises(ValueError):
            compile_after(batch_size=2)
        ancestor = self.first._temporary.name + '/' + pins[1][7:]
        os.rename(ancestor, ancestor + '.held')
        with self.assertRaisesRegex(ValueError, 'ancestor'):
            compile_after()
        os.rename(ancestor + '.held', ancestor)
        second = compile_after()
        self.assertEqual(second._groups, ((card_key(9),),))
        self.assertEqual(second.scope['deferred_groups'], 0)
        self.assertEqual(second.scope['continuation']['head'], parent)
        last = second.scope['children'][0]['manifest_id']
        current, rival = (self.auth.approve(self.gate, second.scope) for _ in range(2))

        def append(grant=current, head=parent, manifest=last, **kw):
            return c.commit(second, self.gate, grant, expected_parent=head,
                            expected_manifest_id=manifest, **kw)

        for grant, pin in ((old, parent), (current, None), (current, pins[0])):
            with self.assertRaises(ValueError):
                append(grant, pin)
        with self.assertRaises(ValueError):
            append(manifest=self.first.scope['children'][0]['manifest_id'])
        with patch.object(c, 'CHILD_RESERVE', c.MAX_ENTRIES):
            with self.assertRaisesRegex(ValueError, 'insufficient inventory'):
                append()
        with patch.object(native.CanonicalPromotionEngine, 'promote', side_effect=InterruptedError):
            with self.assertRaises(FactualAdmissionError):
                append()
        self.assertEqual(self.gate.read_pin(current, second.scope), parent)
        with self.assertRaisesRegex(FactualAdmissionError, 'uncommitted'):
            append()
        final = append(resume=True)
        self.gate = reopen(self.gate, self.gate.checkpoint)
        self.a = self.source.assess('clean')
        second = compile_after()
        full = c.view(second, self.gate, current, expected_head=final)
        self.assertEqual(len(full.entities), 18)
        for j in range(1, 10):
            self.assertEqual(len(full.printings(card_key(j))), 1)
        historic = c.view(second, self.gate, current, expected_head=final, rollback_to=parent)
        self.assertEqual((historic.pin, historic.snapshot), (parent, previous.snapshot))
        self.assertEqual(self.gate.read_pin(current, second.scope), final)
        for grant, pin in ((rival, parent), (current, parent), (current, final)):
            with self.assertRaises(ValueError):
                append(grant, pin)
        with self.assertRaises(OwnerError):
            self.gate.require(old, self.first.scope)
        with patch('private_research.owner.time.time', return_value=first_expiry):
            with self.assertRaises(OwnerError):
                self.gate.require(current, second.scope)
        self.gate = reopen(self.gate, self.gate.checkpoint)
        self.gate.revoke(old)
        with self.assertRaises(OwnerError):
            self.gate.require(current, second.scope)
