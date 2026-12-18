"""Exact finite successor composition and original native V4 interfaces."""
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import release_evidence_preservation as guard
import capacity_preservation as capacity
from market.watchlist_store import implementation_identity,implementation_files

class ReleasePreservation(unittest.TestCase):
    def test_current_closed_inventory_and_exact_historical_bytes(self):
        d=guard.ledger();self.assertEqual(len(implementation_files()),13)
        recurring = guard.checkout.recurring
        self.assertEqual(implementation_identity(),capacity.ledger()['successor_implementation'])
        self.assertEqual(capacity.native(),recurring.ledger()['successor_implementation'])
        self.assertEqual(recurring.native(),guard.checkout.ledger()['successor_implementation'])
        for name in recurring.NAMES:
            raw = capacity.preceding(name,(guard.ROOT/name).read_bytes())
            pins = recurring.ledger()['replacements'][name]
            self.assertEqual(guard.pin(raw),pins['new'])
            self.assertEqual(guard.pin(recurring.preceding(name,raw)),pins['old'])
            with self.assertRaises(AssertionError):recurring.preceding(name,raw+b'future')
        self.assertEqual(guard.checkout.native(),d['successor_implementation'])
        for name in guard.checkout.NAMES:
            raw=recurring.preceding(name,(guard.ROOT/name).read_bytes())
            self.assertEqual(guard.pin(raw),guard.checkout.ledger()['replacements'][name]['new'])
            with self.assertRaises(AssertionError):guard.checkout.preceding(name,raw+b'future')
        for name,row in d['replacements'].items():
            raw=guard.checkout.preceding(name,(guard.ROOT/name).read_bytes())
            self.assertEqual(guard.pin(raw),row['new'])
            self.assertEqual(guard.pin(guard.preceding_bytes(name,raw)),row['old'])
            for changed in (raw+b'future',raw[:-1],bytearray(raw),None):
                with self.subTest(name=name),self.assertRaises(AssertionError):guard.preceding_bytes(name,changed)
        for name,pin in d['historical_ledgers'].items():self.assertEqual(guard.pin((guard.ROOT/name).read_bytes()),pin)
        for name,pin in d['additions'].items():self.assertTrue(guard.is_addition(guard.ROOT/name))
    def test_original_v4_identity_and_native_interfaces_in_fresh_process(self):
        self.assertEqual(guard.implementation_identity(),'sha256:b82aa6a8699f216a11d420bc7acad9f0b015455619170c8348764ca5b59beeed')
        self.assertEqual(len(guard.implementation_files()),12)
        result=guard.reviewed_native(replay=True)
        self.assertIn('Ran 4 tests',result);self.assertIn('OK',result)
        self.assertIn('"rest": 20',result)
    def test_ledger_and_additions_reject_tampering(self):
        with tempfile.TemporaryDirectory()as tmp:
            p=Path(tmp)/'ledger';p.write_bytes(guard.LEDGER.read_bytes()+b' ')
            with patch.object(guard,'LEDGER',p),self.assertRaises(AssertionError):guard.ledger()
        name='src/release_validation.py'
        with tempfile.TemporaryDirectory()as tmp:
            root=Path(tmp);p=root/name;p.parent.mkdir();p.write_bytes((guard.ROOT/name).read_bytes())
            self.assertTrue(guard.is_addition(p,root));p.write_bytes(p.read_bytes()+b'future')
            with self.assertRaises(AssertionError):guard.is_addition(p,root)

if __name__=='__main__':unittest.main()
