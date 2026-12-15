"""Protect historical identities and exercise the new boundary with the original guards."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from draw_access_preservation import is_addition
import qualification_preservation as guard
import state_mana_preservation as prior
import test_state_mana_preservation as checks
import watchlist_preservation as historical


class QualificationPreservation(unittest.TestCase):
    def test_predecessor_replay(self):
        from card_intelligence.state_mana import reports

        # Recorded separately on 784ccd0 using the original synthetic example.
        self.assertEqual(reports.implementation_identity(),
                         'sha256:4e3e97c3f9f97e9cec714a5d07d301a255a2c1c20e76416eb144456aea2e9c4f')
        expected = 'sha256:87fdccc518617ac173e6601706786b70d28a7ed590b68a4cd53e5bc3b29698d6'
        request = 'tests/fixtures/state_mana_v1/example.json'

        def cli(module, *args):
            return subprocess.check_output(
                [sys.executable, '-B', '-m', 'card_intelligence.' + module, *args],
                cwd=guard.ROOT, env=dict(os.environ, PYTHONPATH='src'), timeout=60)

        report = cli('state_mana', 'evaluate', request)
        self.assertEqual(hashlib.sha256(report).hexdigest(),
                         '9c9f0a7fe72b0c9d1867c7c277d318fd7709302980ee8d0d99f9e6b0d5f29e00')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / 'report.json'
            path.write_bytes(report)
            for module in ('state_mana', 'mana_qualification'):
                with self.subTest(module=module):
                    self.assertEqual(cli(module, 'replay', request, str(path), '--expected-id', expected), report)

    def test_documents(self):
        for name, row in guard.ledger()['documents'].items():
            with self.subTest(name=name):
                raw = (guard.ROOT / name).read_bytes()
                self.assertEqual(guard.pin(raw), row['new'])
                old = guard.preceding(name, raw)
                self.assertEqual(guard.pin(old), row['old'])
                self.assertEqual(row['old'], prior.ledger()['documents'][name]['new'])
                self.assertEqual(historical.preceding_bytes(name, raw), historical.preceding_bytes(name, old))
                for bad in (raw[:-1], raw+b'future', bytes([raw[0] ^ 1])+raw[1:], bytearray(raw)):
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
        self.assertFalse(guard.is_addition(guard.ROOT / 'src/card_intelligence/mana_qualification/future.py'))

    def test_closure(self):
        from card_intelligence.mana_qualification import reports
        from card_intelligence.state_mana import reports as old

        def source_pins(ledger):
            return {name.removeprefix('src/'): row['sha256']
                    for name, row in ledger['additions'].items() if name.startswith('src/')}

        before = historical.ledger()['production'] | source_pins(prior.ledger())
        self.assertEqual(len(before), 361)
        self.assertEqual(old.dependency_inventory(), before)
        added = source_pins(guard.ledger())
        self.assertTrue(added.keys().isdisjoint(before))
        pins = before | added
        self.assertEqual(len(pins), 369)
        self.assertEqual(reports.dependency_inventory(), pins)
        material = dict(domain='mana-qualification-implementation-v1', content=dict(files=pins))
        raw = json.dumps(material, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(reports.implementation_identity(), 'sha256:' + hashlib.sha256(raw).hexdigest())
        checks.Preservation.check_imports(self, added, pins)
