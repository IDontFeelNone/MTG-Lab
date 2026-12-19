"""Small native-Git controls for the disposable expanded catalog's worker views."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import expanded_inputs as inputs


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE)


def make_expanded(root):
    """Exercise input transport only. No publication or admission capability."""
    root.mkdir(parents=True, exist_ok=True)
    git(root, 'init', '--quiet', '--initial-branch=main')
    git(root, 'config', 'user.name', 'SIMULATED_PUBLICATION_TEST_ONLY')
    git(root, 'config', 'user.email', 'fictional@example.invalid')
    (root / '.gitignore').write_text('*.ignored\n')
    state = root / 'data/canonical/state.json'
    state.parent.mkdir(parents=True)
    state.write_text('{"card":{}}')
    (root / 'ordinary').write_bytes(b'seed')
    git(root, 'add', '.')
    git(root, 'commit', '-q', '-m', 'fictional base')
    origin = root / '.git/fictional-origin.git'
    git(root, 'init', '-q', '--bare', str(origin))
    git(root, 'remote', 'add', 'origin', str(origin))
    git(root, 'push', '-q', 'origin', 'HEAD:refs/heads/main')
    state.write_text(json.dumps({'card': {str(i): {} for i in range(654)}}))
    (root / 'proof.ignored').write_bytes(b'required')
    (root / 'receipt').write_bytes(b'untracked')
    return root


class ExpandedInputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = make_expanded(self.tmp / 'writer')
        self.key = inputs.snapshot(self.root)

    def test_native_dirty_view_and_private_remote(self):
        work = inputs.replica(self.root, self.tmp / 'worker', self.key)
        self.assertEqual(inputs.snapshot(work), self.key)
        for command in [('rev-parse', 'HEAD'), ('ls-files', '--stage'),
                        ('status', '--ignored', '--short', '--untracked-files=all')]:
            self.assertEqual(git(self.root, *command), git(work, *command))
        self.assertEqual(git(work, 'remote', 'get-url', '--push', 'origin').decode().strip(),
                         str(work / inputs.ORIGIN))
        for name in ('receipt', 'proof.ignored', 'ordinary', inputs.STATE, '.git/index', '.git/config'):
            if not name.startswith('.git/'):
                self.assertEqual((work / name).read_bytes(), (self.root / name).read_bytes())
            self.assertFalse((work / name).samefile(self.root / name))
        (work / 'ordinary').write_text('changed worker')
        self.assertEqual(inputs.snapshot(self.root), self.key)
        with self.assertRaises(ValueError):
            inputs.snapshot(work)

    def test_substitutions_and_missing_writer_outputs(self):
        state = self.root / inputs.STATE
        data = state.read_bytes()
        # Same count and same byte length can still be a different catalog.
        state.write_bytes(data.replace(b'"653"', b'"999"'))
        self.assertNotEqual(inputs.snapshot(self.root), self.key)
        with self.assertRaises(ValueError):
            inputs.replica(self.root, self.tmp / 'worker', self.key)
        state.write_bytes(git(self.root, 'show', 'HEAD:' + inputs.STATE))
        with self.assertRaises(ValueError):
            inputs.snapshot(self.root)
        state.write_bytes(b'{"card":{"one":{}}}')
        with self.assertRaises(ValueError):
            inputs.snapshot(self.root)
        state.write_bytes(data)
        for name in ('receipt', 'proof.ignored'):
            with self.subTest(name=name):
                path = self.root / name
                raw = path.read_bytes()
                path.unlink()
                self.assertNotEqual(inputs.snapshot(self.root), self.key)
                path.write_bytes(raw)
                self.assertEqual(inputs.snapshot(self.root), self.key)

    def test_reject_indirections_and_bind_executable_modes(self):
        path = self.root / 'receipt'
        path.chmod(0o700)
        self.assertNotEqual(inputs.snapshot(self.root), self.key)
        path.unlink()
        path.symlink_to(self.root / 'ordinary')
        with self.assertRaises(ValueError):
            inputs.snapshot(self.root)
        path.unlink()
        os.link(self.root / 'ordinary', path)
        with self.assertRaises(ValueError):
            inputs.snapshot(self.root)

    def test_bind_git_state_and_exclude_local_metadata_aliases(self):
        origin = self.root / inputs.ORIGIN
        git(origin, 'symbolic-ref', 'HEAD', 'refs/heads/custom')
        key = inputs.snapshot(self.root)
        self.assertNotEqual(key, self.key)
        work = inputs.replica(self.root, self.tmp / 'worker', key)
        self.assertEqual(git(work / inputs.ORIGIN, 'symbolic-ref', 'HEAD'), b'refs/heads/custom\n')
        info = work / '.git/info/exclude'
        info.write_text('receipt\n')
        self.assertNotEqual(inputs.snapshot(work), key)
        index = work / '.git/index'
        index.unlink()
        index.symlink_to(self.root / '.git/index')
        with self.assertRaises(ValueError):
            inputs.snapshot(work)

    def test_reject_index_and_remote_drift(self):
        for name, flags in [(inputs.STATE, ('add', '--')), ('ordinary', ('update-index', '--skip-worktree'))]:
            with self.subTest(name=name):
                git(self.root, *flags, name)
                with self.assertRaises(ValueError):
                    inputs.snapshot(self.root)
                git(self.root, 'read-tree', '--reset', 'HEAD')
                git(self.root, 'update-index', '--no-skip-worktree', name)
                self.assertEqual(inputs.snapshot(self.root), self.key)
        git(self.root, 'config', 'remote.origin.pushurl', 'file:///must-not-be-contacted')
        with self.assertRaises(ValueError):
            inputs.snapshot(self.root)

    def test_reject_change_and_restore_during_replication(self):
        path = self.root / 'receipt'
        raw = path.read_bytes()
        copy = inputs.shutil.copyfile

        def change(source, dest, **options):
            if source == path:
                path.write_bytes(b'changed')
                path.write_bytes(raw)
            return copy(source, dest, **options)

        stamp = inputs.stamp(self.root)
        with patch.object(inputs.shutil, 'copyfile', side_effect=change):
            with self.assertRaises(ValueError):
                inputs.replica(self.root, self.tmp / 'worker', self.key)
        self.assertEqual(inputs.snapshot(self.root), self.key)
        self.assertNotEqual(inputs.stamp(self.root), stamp)
