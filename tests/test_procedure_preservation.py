"""Exact PR #275 replay, reversible documents and additive import closure."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from draw_access_preservation import is_addition
import procedure_preservation as guard
import qualification_preservation as prior
import test_state_mana_preservation as checks
import watchlist_preservation as historical


class ProcedurePreservation(unittest.TestCase):
    def test_qualification_cli_replay(self):
        # Recorded on 981bd44 using the public synthetic example and its native CLI.
        request = 'tests/fixtures/mana_qualification_v1/example.json'
        expected = 'sha256:dae2329a023ff14dbfb840c90dca5e86f330e863ddc4647dda40df2c2b43aba7'
        self.assertEqual(hashlib.sha256((guard.ROOT / request).read_bytes()).hexdigest(),
                         'ab1d6892a0ad6ad2baa60b70ddbcf512ae2269fe46de3943680c57957451f1cb')

        def cli(command, *args):
            return subprocess.check_output(
                [sys.executable, '-B', '-m', 'card_intelligence.mana_qualification', command, request, *args],
                cwd=guard.ROOT, env=dict(os.environ, PYTHONPATH='src'), timeout=60)

        report = cli('evaluate')
        self.assertEqual(hashlib.sha256(report).hexdigest(),
                         '6defa5dd7ae966c539d10cccf155a7a0313f2dc870797201feb46e024a225ff7')
        self.assertEqual(json.loads(report)['report_id'], expected)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / 'report.json'
            path.write_bytes(report)
            self.assertEqual(cli('replay', str(path), '--expected-id', expected), report)

    def test_documents(self):
        for name, row in guard.ledger()['documents'].items():
            with self.subTest(name=name):
                raw = guard.planning.preceding(name, guard.ordinary_bytes(guard.ROOT / name))
                self.assertEqual(guard.pin(raw), row['new'])
                old = guard.preceding(name, raw)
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
        for name in guard.DEPENDENCIES | {'src/card_intelligence/procedures/future.py'}:
            self.assertFalse(guard.is_addition(guard.ROOT / name))

    def test_import_closure(self):
        from card_intelligence.mana_qualification import reports as predecessor
        from card_intelligence.procedures import reports

        # The historical qualification guard independently checks every predecessor pin.
        before = predecessor.dependency_inventory()
        self.assertEqual(len(before), 369)
        self.assertEqual(predecessor.implementation_identity(),
                         'sha256:fb72419511da4a0e8d0cbed4661662fe4fd4cab5e8ccd263968d9cb28b55ab7b')
        ledger = guard.ledger()
        for name, row in ledger['dependencies'].items():
            self.assertEqual(guard.pin(guard.ordinary_bytes(guard.ROOT / name)), row, name)
        self.assertEqual(guard.original_identity(),
                         'sha256:899d1ddaff47a8d43c54947898370f978d5edbafc780741b95ac2da6146f5b2c')
        additions = guard.current_additions()
        self.assertEqual({k for k, row in additions.items() if ledger['additions'][k] != row},
                         {'docs/MECHANICAL_PROCEDURES_V1.md',
                          'src/card_intelligence/procedures/allocation.py'})
        extra = {name.removeprefix('src/'): row['sha256']
                 for name, row in (ledger['dependencies'] | additions).items()
                 if name.startswith('src/')}
        self.assertTrue(extra.keys().isdisjoint(before))
        pins = before | extra
        self.assertEqual(len(pins), 384)
        self.assertEqual(reports.dependency_inventory(), pins)
        material = dict(domain='mechanical-procedure-implementation-v1', content=dict(files=pins))
        raw = json.dumps(material, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(reports.implementation_identity(), 'sha256:' + hashlib.sha256(raw).hexdigest())
        checks.Preservation.check_imports(self, extra, pins)
