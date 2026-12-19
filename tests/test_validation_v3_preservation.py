"""PR 279 native replay, historical V2 validation and fail-closed V3 deltas."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import capacity_preservation as guard
from draw_access_preservation import is_addition


class CapacityPreservation(unittest.TestCase):
    def test_families_native_replay(self):
        from card_intelligence.families import reports

        implementation = 'sha256:082969239c3c6b7d7ad70d5bd41623620d67ff7cf01f8256d2c0c2f1983639e7'
        self.assertEqual(len(reports.dependency_inventory()), 407)
        self.assertEqual(reports.implementation_identity(), implementation)
        request = 'tests/fixtures/mechanical_families_v1/pending.json'
        self.assertEqual(hashlib.sha256(guard.ordinary_bytes(guard.ROOT / request)).hexdigest(),
                         '168b849780ba64d46939f32e799e1996a5218138006d84a1cc3468b4b579ae6a')

        def cli(command, *args):
            return subprocess.check_output(
                [sys.executable, '-B', '-m', 'card_intelligence.families', command, request, *args],
                cwd=guard.ROOT, env=dict(os.environ, PYTHONPATH='src'), timeout=60)

        # Exact output and independent replay pin measured before the V3 succession.
        report = cli('evaluate')
        expected = 'sha256:acbbce86bf206ab41b123204fb2f63e19f35a6418558cbb7d162bfda428797d8'
        self.assertEqual(hashlib.sha256(report).hexdigest(),
                         'c78595e9e6745425ca19e866b3ac271fe011d51419dfac559460750e63efe306')
        self.assertEqual(json.loads(report)['implementation_id'], implementation)
        self.assertEqual(json.loads(report)['report_id'], expected)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / 'report.json'
            path.write_bytes(report)
            self.assertEqual(cli('replay', str(path), '--expected-id', expected), report)

    def test_original_publisher_and_isolated_v2(self):
        from production_evidence.admission_validation_v2 import implementation_identity

        self.assertEqual(implementation_identity(),
                         'sha256:0001a8d56e3606873eac20a77dd1a157a9611b7544ffb572785bbfda6ca5d91d')

    def test_exact_named_changes(self):
        for name, row in guard.ledger()['replacements'].items():
            with self.subTest(name=name):
                raw = guard.ordinary_bytes(guard.ROOT / name)
                self.assertEqual(guard.pin(raw), row['new'])
                old = guard.original(name, raw)
                self.assertEqual(guard.pin(old), row['old'])
                self.assertNotEqual(raw, old)
                self.assertEqual(guard.preceding(name, raw), old)
                self.assertEqual(guard.preceding(name, old), old)
                for bad in (old, raw[:-1], raw + b'future', bytearray(raw)):
                    with self.assertRaises(AssertionError):
                        guard.original(name, bad)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'ledger'
            path.write_bytes(guard.LEDGER.read_bytes() + b' ')
            with patch.object(guard, 'LEDGER', path), self.assertRaises(AssertionError):
                guard.ledger()

    def test_only_pinned_additions(self):
        for name in guard.ADDITIONS:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                source = guard.ROOT / name
                self.assertTrue(is_addition(source))
                root = Path(folder)
                path = root / name
                path.parent.mkdir(parents=True)
                path.write_bytes(source.read_bytes() + b'future')
                with self.assertRaises(AssertionError):
                    is_addition(path, root)
                path.write_bytes(source.read_bytes())
                path.chmod(0o755)
                with self.assertRaises(AssertionError):
                    is_addition(path, root)
                path.unlink()
                path.symlink_to(source)
                with self.assertRaises(AssertionError):
                    is_addition(path, root)
        self.assertFalse(guard.is_addition(guard.ROOT / 'src/production_evidence/future.py'))
