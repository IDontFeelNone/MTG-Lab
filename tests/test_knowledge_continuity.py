from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from draw_access_preservation import is_addition
import knowledge_preservation as guard
from card_rules_pilot import contract
from private_research import lands, options
from research_knowledge import discovery, cards


class Continuity(unittest.TestCase):
    def test_frozen_source_and_replay(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(set(guard.PINS), {p.relative_to(root).as_posix()
                         for p in (root/'src/research_knowledge').rglob('*.py')})
        old = dict(files={Path(k).name: v for k, v in guard.PINS.items()},
                   predecessor=options._identity(), land=lands.implementation_identity(),
                   routes=sha256(Path(cards.routes.__file__).read_bytes()).hexdigest())
        self.assertEqual(discovery.implementation(),
                         'sha256:0f5621bcfcc3d746065cf5d4e65304ce07800d1fdc68df8a5514e9b7dc8749cc')
        self.assertEqual(contract.identity(discovery.VERSION, old, 'id'),
                         'sha256:bc8457d352c9ed815cf8ffdcfd45c43233089966ca3ba3b4290e8eab83f1fce8')
        for name in guard.PINS:
            source = root / name
            self.assertTrue(is_addition(source))
            with TemporaryDirectory() as tmp:
                wrong = Path(tmp)/name
                wrong.parent.mkdir(parents=True)
                wrong.write_bytes(source.read_bytes()+b' ')
                with self.assertRaises(AssertionError):
                    is_addition(wrong,Path(tmp))
                self.assertFalse(is_addition(wrong.with_name('substitute.py'),Path(tmp)))
