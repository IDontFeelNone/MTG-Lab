"""Check finite document inverses and additive source boundaries through prior guards."""
import ast
import hashlib
from importlib.util import resolve_name
import json
from pathlib import Path
import tempfile
import unittest

from draw_access_preservation import is_addition
import state_mana_preservation as guard
import watchlist_preservation as previous


class Preservation(unittest.TestCase):
    def test_documents(self):
        for name, row in guard.ledger()['documents'].items():
            with self.subTest(name=name):
                raw = guard.qualification.preceding(name, (guard.ROOT / name).read_bytes())
                self.assertEqual(guard.pin(raw), row['new'])
                old = guard.preceding(name, raw)
                self.assertEqual(guard.pin(old), row['old'])
                self.assertEqual(guard.preceding(name, old), old)
                self.assertEqual(previous.preceding_bytes(name, raw), previous.preceding_bytes(name, old))
                for bad in (raw[:-1], raw + b'future', bytes([raw[0] ^ 1]) + raw[1:], bytearray(raw)):
                    with self.assertRaises(AssertionError):
                        previous.preceding_bytes(name, bad)
        data = guard.ledger()
        data['documents']['VISION.md']['new'] = guard.pin(b'forged successor')
        with self.assertRaises(AssertionError):
            guard._verified((json.dumps(data, indent=2, sort_keys=True) + '\n').encode())

    def test_additions(self):
        historical = {'src/' + name for name in previous.ledger()['production']}
        self.assertTrue(guard.ADDITIONS.isdisjoint(historical))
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
        self.assertFalse(guard.is_addition(guard.ROOT / 'src/card_intelligence/state_mana/future.py'))

    def test_import_closure(self):
        from card_intelligence.state_mana import reports

        added = {name.removeprefix('src/'): row['sha256']
                 for name, row in guard.ledger()['additions'].items() if name.startswith('src/')}
        pins = previous.ledger()['production'] | added
        self.assertEqual(len(pins), 361)
        self.assertEqual(reports.dependency_inventory(), pins)
        material = dict(domain='state-mana-implementation-v1', content=dict(files=pins))
        raw = json.dumps(material, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(reports.implementation_identity(), 'sha256:' + hashlib.sha256(raw).hexdigest())

        self.check_imports(added, pins)

    def check_imports(self, added, pins):
        # Walk local imports without importing the CLI or executing any source.
        root = guard.ROOT / 'src'
        pending, visited = set(added), set()
        while pending:
            name = pending.pop()
            self.assertIn(name, pins)
            visited.add(name)
            package = '.'.join(Path(name).parent.parts)
            imports = set()
            for node in ast.walk(ast.parse((root / name).read_bytes())):
                if isinstance(node, ast.Import):
                    imports.update(item.name for item in node.names)
                elif isinstance(node, ast.ImportFrom):
                    base = resolve_name('.' * node.level + (node.module or ''), package)
                    imports.add(base)
                    imports.update(base + '.' + item.name for item in node.names if item.name != '*')
            for module in imports:
                parts = module.split('.')
                paths = {'/'.join(parts[:i]) + '/__init__.py' for i in range(1, len(parts) + 1)}
                paths.add('/'.join(parts) + '.py')
                pending.update(path for path in paths - visited if (root / path).is_file())
