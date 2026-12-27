from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from draw_access_preservation import is_addition
import release_preservation as guard
from release_intelligence.population import implementation, pin
from research_knowledge import discovery


class Binding(unittest.TestCase):
    def test_unchanged_predecessor_and_bound_successor(self):
        root = Path(__file__).resolve().parents[1]
        source = root/'src/release_intelligence'
        self.assertEqual(set(guard.CURRENT),{p.relative_to(root).as_posix()
                                          for p in source.rglob('*.py')})
        self.assertEqual(discovery.implementation(),
                         'sha256:0f5621bcfcc3d746065cf5d4e65304ce07800d1fdc68df8a5514e9b7dc8749cc')
        previous = pin(dict(predecessor=discovery.implementation(),
                            files={Path(k).name:v for k,v in guard.PINS.items()}))
        self.assertEqual(previous,
                         'sha256:b97ca19e094803fc88d4eef05ff5337c2fdac12ad8c9cad649914029336f10d0')
        correction = pin(dict(predecessor=discovery.implementation(),
                              files={Path(k).name:v for k,v in guard.FIRST_CORRECTION.items()}))
        self.assertEqual(correction,
                         'sha256:93cc6ecbd8e7dc27e4bf0e6644912541d983b88f3fd4fad3a82badc7373ea5ed')
        failed = pin(dict(predecessor=discovery.implementation(),
                          files={Path(k).name:v for k,v in guard.FAILED_DIAGNOSTICS.items()}))
        movement = pin(dict(predecessor=discovery.implementation(),
                            files={Path(k).name:v for k,v in guard.MOVEMENT.items()}))
        self.assertEqual(implementation(), 'sha256:8431fe916426006874536e6ee9433de1b333c5183da57c79033de14e7c537026')
        self.assertEqual(movement, 'sha256:5ba705ac9c55cd32fb4849b75fcf664c18260acc759941e4842bebc7fe9d3d33')
        self.assertEqual(failed,
                         'sha256:8712d22624adc77a2862caea41cf6f5f8e4dc532f96d202cd1a740d7385f2de2')
        for name,digest in guard.CURRENT.items():
            path = root/name
            self.assertEqual(sha256(path.read_bytes()).hexdigest(),digest)
            self.assertTrue(is_addition(path))
            with TemporaryDirectory() as directory:
                wrong = Path(directory)/name
                wrong.parent.mkdir(parents=True)
                wrong.write_bytes(path.read_bytes()+b' ')
                with self.assertRaises(AssertionError):
                    is_addition(wrong,Path(directory))
