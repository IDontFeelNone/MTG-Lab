"""Preserve PR #278's native report, four document prefixes and import boundary."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from draw_access_preservation import is_addition
import families_preservation as guard
import test_state_mana_preservation as checks
import transitions_preservation as prior
import watchlist_preservation as historical


TRANSITIONS = 'sha256:27dbedf09893321c8694fec60ce59a20220b0be63113338106cceb961827562e'


class FamiliesPreservation(unittest.TestCase):
    def test_transitions_cli_replay(self):
        # Exact bytes including the terminal LF from the merged c803ae8 CLI.
        request = 'tests/fixtures/mechanical_transitions_v1/cascade.json'
        expected = 'sha256:c895790ed72ce24ace2ce95d2733995fd11761a0d7baf489c3135db97c1d6788'
        self.assertEqual(guard.pin(guard.ordinary_bytes(guard.ROOT / request)), dict(
            bytes=1048, sha256='8e85e99a160a5b5280bc2cd60b1b9eca84e0c122b7d49435c7a5f767d383378a'))

        def cli(command, *args):
            return subprocess.check_output(
                [sys.executable, '-B', '-m', 'card_intelligence.transitions', command, request, *args],
                cwd=guard.ROOT, env=dict(os.environ, PYTHONPATH='src'), timeout=60)

        report = cli('evaluate')
        self.assertEqual(guard.pin(report), dict(
            bytes=4549, sha256='83d412867635829f179f10d0d2f7efef7517ba9bfa5556ab48999e6f8b4319ea'))
        record = json.loads(report)
        self.assertEqual(record['report_id'], expected)
        self.assertEqual(record['implementation_id'], TRANSITIONS)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / 'report.json'
            path.write_bytes(report)
            self.assertEqual(cli('replay', str(path), '--expected-id', expected), report)

    def test_documents(self):
        for name, row in guard.ledger()['documents'].items():
            with self.subTest(name=name):
                raw = guard.ordinary_bytes(guard.ROOT / name)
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
        for name in prior.ADDITIONS | {'src/card_intelligence/families/future.py'}:
            self.assertFalse(guard.is_addition(guard.ROOT / name))

    def test_import_closure(self):
        from card_intelligence.families import reports
        from card_intelligence.transitions import reports as predecessor

        before = predecessor.dependency_inventory()
        self.assertEqual(len(before), 401)
        self.assertEqual(predecessor.implementation_identity(), TRANSITIONS)
        extra = {name.removeprefix('src/'): row['sha256']
                 for name, row in guard.ledger()['additions'].items() if name.startswith('src/')}
        source = guard.ROOT / 'src'
        package = source / 'card_intelligence/families'
        self.assertEqual(set(extra), {p.relative_to(source).as_posix() for p in package.rglob('*.py')})
        self.assertTrue(extra.keys().isdisjoint(before))
        pins = before | extra
        self.assertEqual(reports.dependency_inventory(), pins)
        material = dict(domain='mechanical-families-implementation-v1', content=dict(files=pins))
        raw = json.dumps(material, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(reports.implementation_identity(), 'sha256:' + hashlib.sha256(raw).hexdigest())
        checks.Preservation.check_imports(self, extra, pins)
