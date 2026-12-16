"""Verify the PR #276 report, reversible document prefixes and closed planning inventory."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from draw_access_preservation import is_addition
import planning_preservation as guard
import procedure_preservation as prior
import test_state_mana_preservation as checks
import watchlist_preservation as historical


PROCEDURES = 'sha256:d040d2bf4f2669bc02b9ddcb0dda01b2e136e29a2e76580992d28f380d50ed71'


class PlanningPreservation(unittest.TestCase):
    def test_procedure_cli_replay(self):
        # Captured with the predecessor CLI on ac6b254, including the final LF.
        request = 'tests/fixtures/mechanical_procedures_v1/gather.json'
        expected = 'sha256:6262d37664771c977f4c98925058b0119362a3d5614a5090d91acd47e76650ff'
        self.assertEqual(guard.pin(guard.ordinary_bytes(guard.ROOT / request)), dict(
            bytes=2352, sha256='f6e1214717badb4541043337f593a5d85f920a4ef42bcdb30b39bfd00a522585'))

        def cli(command, *args):
            return subprocess.check_output(
                [sys.executable, '-B', '-m', 'card_intelligence.procedures', command, request, *args],
                cwd=guard.ROOT, env=dict(os.environ, PYTHONPATH='src'), timeout=60)

        report = cli('evaluate')
        self.assertEqual(guard.pin(report), dict(
            bytes=25588, sha256='a53aa3d2dfdf62ff9ff0063383b61a1b8f0cb723e6f41ddcb909dd020c4417ae'))
        record = json.loads(report)
        self.assertEqual(record['report_id'], expected)
        self.assertEqual(record['implementation_id'], PROCEDURES)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / 'report.json'
            path.write_bytes(report)
            self.assertEqual(cli('replay', str(path), '--expected-id', expected), report)

    def test_documents(self):
        for name, row in guard.ledger()['documents'].items():
            with self.subTest(name=name):
                raw = guard.transitions.preceding(name, guard.ordinary_bytes(guard.ROOT / name))
                self.assertEqual(guard.pin(raw), row['new'])
                old = guard.preceding(name, raw)
                self.assertLess(len(old), len(raw))
                self.assertEqual(guard.pin(old), row['old'])
                self.assertEqual(row['old'], prior.ledger()['documents'][name]['new'])
                self.assertEqual(guard.preceding(name, old), old)
                self.assertEqual(historical.preceding_bytes(name, raw), historical.preceding_bytes(name, old))
                for bad in (raw[:-1], raw + b'future', bytes([raw[0] ^ 1]) + raw[1:], bytearray(raw)):
                    with self.assertRaises(AssertionError):
                        historical.preceding_bytes(name, bad)
        with self.assertRaises(AssertionError):
            guard._verified(guard.LEDGER.read_bytes() + b' ')

    def test_additions(self):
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
        for name in prior.ADDITIONS | prior.DEPENDENCIES | {'src/card_intelligence/planning/future.py'}:
            self.assertFalse(guard.is_addition(guard.ROOT / name))

    def test_import_closure(self):
        from card_intelligence.planning import reports
        from card_intelligence.procedures import reports as predecessor

        before = predecessor.dependency_inventory()
        self.assertEqual(len(before), 384)
        self.assertEqual(predecessor.implementation_identity(), PROCEDURES)
        extra = {name.removeprefix('src/'): row['sha256']
                 for name, row in guard.ledger()['additions'].items() if name.startswith('src/')}
        self.assertTrue(extra.keys().isdisjoint(before))
        pins = before | extra
        self.assertEqual(reports.dependency_inventory(), pins)
        material = dict(domain='mechanical-planning-implementation-v1', content=dict(files=pins))
        raw = json.dumps(material, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(reports.implementation_identity(), 'sha256:' + hashlib.sha256(raw).hexdigest())
        checks.Preservation.check_imports(self, extra, pins)
