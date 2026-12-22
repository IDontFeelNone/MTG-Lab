from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from draw_access_preservation import is_addition
import knowledge_preservation as guard
from research_knowledge import discovery


class Continuity(unittest.TestCase):
    def test_frozen_source_and_replay(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(set(guard.PINS), {p.relative_to(root).as_posix()
                         for p in (root/'src/research_knowledge').rglob('*.py')})
        self.assertEqual(discovery.implementation(),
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
