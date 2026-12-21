"""Reproduce both V3 policy identities against the independently pinned baseline."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from card_intelligence.families import reports
import release_validation as release
import research_preservation as guard
from draw_access_preservation import is_addition
from release_evidence_preservation import preceding_bytes


class Continuity(unittest.TestCase):
    def test_original_and_successor_validation_bytes(self):
        def current(name):
            return (guard.ROOT / name).read_bytes()
        old = release.v3_identity(lambda name: guard.prior(name, current(name)))
        self.assertEqual(old, 'sha256:618224d0fa2b70fbe6316e09ec2b74aec60f99886a913c40af64f118a3203718')
        self.assertEqual(release.v3_identity(current),
                         'sha256:3576d023e26d878ffecb3b1a0c05aa408211f8754538eefb1da01e178c3ca765')
        self.assertTrue(release.high_risk(['requirements.txt']))
        path = 'requirements.txt'
        raw = current(path)
        self.assertEqual(preceding_bytes(path, raw), raw.removesuffix(b'webauthn==2.8.0\n'))
        self.assertNotEqual(guard.prior(path, raw + b'unknown'), guard.prior(path, raw))
        self.assertEqual(reports.implementation_identity(),
                         'sha256:082969239c3c6b7d7ad70d5bd41623620d67ff7cf01f8256d2c0c2f1983639e7')

    def test_exact_research_files_only(self):
        self.assertEqual(set(guard.ledger()['files']), {p.relative_to(guard.ROOT).as_posix()
                         for p in (guard.ROOT/'src/private_research').rglob('*.py')})
        for name in guard.FILES:
            self.assertTrue(is_addition(guard.ROOT / name))
        with TemporaryDirectory() as tmp:
            name = 'src/private_research/owner.py'
            path = Path(tmp)/name
            path.parent.mkdir(parents=True)
            path.write_bytes((guard.ROOT/name).read_bytes()+b'future')
            with self.assertRaises(AssertionError):
                is_addition(path, Path(tmp))
            self.assertFalse(is_addition(path.with_name('other.py'), Path(tmp)))
