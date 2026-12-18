"""Verify the PR #277 report, reversible document prefixes and closed transitions inventory."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from draw_access_preservation import is_addition
import transitions_preservation as guard
import planning_preservation as prior
import test_state_mana_preservation as checks
import watchlist_preservation as historical


PLANNING = 'sha256:1b11f0dc47426a6471283ea8a425c4a6d0788e90a6b03366670196be6b06d816'


class TransitionsPreservation(unittest.TestCase):
    def test_planning_cli_replay(self):
        # Captured with the predecessor CLI on 77e1d4a, including the final LF.
        request = 'tests/fixtures/mechanical_planning_v1/joint.json'
        expected = 'sha256:8094be58a42078690fdf72e7563c0008a0d91570096440bfc4715a003500fcc0'
        self.assertEqual(guard.pin(guard.ordinary_bytes(guard.ROOT / request)), dict(
            bytes=1986, sha256='1b521ad5471bf0dee47e0e80a39c531ca70f199078e85550ffcfd422bd8482ba'))

        def cli(command, *args):
            return subprocess.check_output(
                [sys.executable, '-B', '-m', 'card_intelligence.planning', command, request, *args],
                cwd=guard.ROOT, env=dict(os.environ, PYTHONPATH='src'), timeout=60)

        report = cli('evaluate')
        self.assertEqual(guard.pin(report), dict(
            bytes=9817, sha256='8039d5b16b2efdd0829fb2d4852ba4dd8cb4c6e080da22fd9a6017d0e8d38c2e'))
        record = json.loads(report)
        self.assertEqual(record['report_id'], expected)
        self.assertEqual(record['implementation_id'], PLANNING)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / 'report.json'
            path.write_bytes(report)
            self.assertEqual(cli('replay', str(path), '--expected-id', expected), report)

    def test_documents(self):
        for name, row in guard.ledger()['documents'].items():
            with self.subTest(name=name):
                raw = guard.families.preceding(name, guard.ordinary_bytes(guard.ROOT / name))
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
        for name in prior.ADDITIONS | {'src/card_intelligence/transitions/future.py'}:
            self.assertFalse(guard.is_addition(guard.ROOT / name))

    def test_import_closure(self):
        from card_intelligence.transitions import reports
        from card_intelligence.planning import reports as predecessor

        before = predecessor.dependency_inventory()
        self.assertEqual(len(before), 393)
        self.assertEqual(predecessor.implementation_identity(), PLANNING)
        original = {name.removeprefix('src/'): row['sha256']
                    for name, row in guard.ledger()['additions'].items() if name.startswith('src/')}
        frozen = dict(domain='mechanical-transitions-implementation-v1', content=dict(files=before | original))
        raw = json.dumps(frozen, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         'a73a301fffe536e6066928971fe72b2f5ca8d413506e3820bc2e34d6c76ff194')
        isolation = {name.removeprefix('src/'): row['sha256']
                     for name, row in guard.isolation_additions().items() if name.startswith('src/')}
        frozen = dict(domain='mechanical-transitions-implementation-v1', content=dict(files=before | isolation))
        raw = json.dumps(frozen, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         '5817fb98d65bc4d0dce95f95cc76f8235967994ce83ab1e3f28405972a1a8891')
        extra = {name.removeprefix('src/'): row['sha256']
                 for name, row in guard.current_additions().items() if name.startswith('src/')}
        source = guard.ROOT / 'src'
        package = source / 'card_intelligence/transitions'
        self.assertEqual(set(extra), {p.relative_to(source).as_posix() for p in package.rglob('*.py')})
        self.assertTrue(extra.keys().isdisjoint(before))
        pins = before | extra
        self.assertEqual(reports.dependency_inventory(), pins)
        material = dict(domain='mechanical-transitions-implementation-v1', content=dict(files=pins))
        raw = json.dumps(material, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(reports.implementation_identity(), 'sha256:' + hashlib.sha256(raw).hexdigest())
        checks.Preservation.check_imports(self, extra, pins)
