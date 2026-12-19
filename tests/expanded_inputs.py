"""Input correspondence for the isolated publication rehearsal only.

The publisher owns authorization, writer integrity and the pre/post Git checks.
Here the verified uncommitted view is bound to every fresh discovery. Only
the disposable local origin's absolute location varies between worker roots.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess


STATE = 'data/canonical/state.json'
ORIGIN = '.git/fictional-origin.git'
USER = 'SIMULATED_PUBLICATION_TEST_ONLY'
EMAIL = 'fictional@example.invalid'


def _git(root, *args):
    env = dict(PATH=os.environ['PATH'], GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
               GIT_NO_REPLACE_OBJECTS='1', GIT_OPTIONAL_LOCKS='0', GIT_ALLOW_PROTOCOL='file')
    proc = subprocess.run(['git', '-C', str(root), *args], env=env, capture_output=True, timeout=60)
    if proc.returncode:
        raise ValueError('expanded input Git check failed')
    return proc.stdout


def _check(predicate):
    if not predicate:
        raise ValueError('expanded validation input mismatch')


def _fingerprint(value):
    return hashlib.sha256(json.dumps(value, separators=(',', ':')).encode()).hexdigest()


def _entries(root):
    """Enumerate the filesystem independently of Git ignore and index flags."""
    _check(root == root.resolve() and root.is_dir())
    pending = [root]
    while pending:
        parent = pending.pop()
        for path in sorted(parent.iterdir()):
            if path == root / '.git':
                continue
            info = path.lstat()
            _check(path.name != '.git' and not info.st_mode & 0o7000)
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
            else:
                _check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
            yield path, info


def stamp(root: Path) -> str:
    """Additional same-root change detector, never used to establish equality."""
    return _fingerprint([(path.relative_to(root).as_posix(), s.st_dev, s.st_ino, s.st_mode,
                          s.st_size, s.st_ctime_ns) for path, s in _entries(root)])


def _metadata(root):
    # Rebuild only the narrowly specified disposable repository. Never import
    # credentials, hooks, remotes, logs, caches or absolute Git indirections.
    origin = root / ORIGIN
    index_path = root / '.git/index'
    _check(not index_path.is_symlink() and index_path.stat().st_nlink == 1)
    excludes = []
    for path in (root / '.git', origin):
        _check(path.is_dir() and not path.is_symlink())
        for name in ('objects/info/alternates', 'objects/info/http-alternates', 'commondir',
                     'info/grafts', 'info/attributes', 'shallow'):
            _check(not os.path.lexists(path / name))
        for name in ('HEAD', 'config', 'objects', 'objects/info', 'refs', 'info', 'info/exclude',
                     'hooks', 'packed-refs'):
            _check(not (path / name).is_symlink())
        exclude = path / 'info/exclude'
        excludes.append(hashlib.sha256(exclude.read_bytes()).hexdigest() if exclude.exists() else None)
        _check(all(hook.name.endswith('.sample') for hook in (path / 'hooks').glob('*')))
        expected = ['core.repositoryformatversion\n0', 'core.filemode\ntrue']
        if path == origin:
            expected.append('core.bare\ntrue')
        else:
            expected.extend(['core.bare\nfalse', 'core.logallrefupdates\ntrue', 'user.name\n' + USER,
                             'user.email\n' + EMAIL, 'remote.origin.url\n' + str(origin),
                             'remote.origin.fetch\n+refs/heads/*:refs/remotes/origin/*'])
        config = _git(path, 'config', '--local', '--no-includes', '-z', '--list').decode()
        _check(sorted(config.split('\0')) == sorted(expected + ['']))
    head = _git(root, 'rev-parse', '--verify', 'HEAD').strip()
    _check(_git(root, 'symbolic-ref', 'HEAD') == b'refs/heads/main\n')
    main = head + b' refs/heads/main\n'
    _check(_git(origin, 'show-ref') == main)
    _check(_git(root, 'show-ref') == main + head + b' refs/remotes/origin/main\n')
    index = _git(root, 'ls-files', '--stage', '-v', '-z')
    _check(all(row.startswith((b'H 100644 ', b'H 100755 ')) for row in index.split(b'\0')[:-1]))
    _git(root, 'diff', '--cached', '--exit-code', '--quiet', 'HEAD', '--')
    _check(_git(root, 'diff', '--no-renames', '--name-only', '-z', 'HEAD', '--') == STATE.encode() + b'\0')
    return [head.decode(), _git(origin, 'symbolic-ref', 'HEAD').decode(), excludes,
            hashlib.sha256(index).hexdigest(),
            _git(root, 'ls-files', '--others', '--exclude-standard', '-z').decode(),
            _git(root, 'ls-files', '--others', '--ignored', '--exclude-standard', '-z').decode()]


def snapshot(root: Path) -> str:
    """Hash all paths, modes and bytes, including untracked and ignored inputs."""
    before = stamp(root)
    git = _metadata(root)
    rows = []
    for path, info in _entries(root):
        name = path.relative_to(root).as_posix()
        digest = None
        if stat.S_ISREG(info.st_mode):
            with path.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        rows.append((name, info.st_mode, digest))
    cards = json.loads((root / STATE).read_bytes())['card']
    _check(type(cards) is dict and len(cards) == 654)
    _check(stamp(root) == before)
    return _fingerprint([git, rows])


def replica(root: Path, directory: Path, identity: str) -> Path:
    """Private worktree with the same clean index and exact dirty materialization."""
    _check(not directory.resolve().is_relative_to(root))
    work = directory / 'checkout'
    work.mkdir(parents=True, mode=0o700)
    before = stamp(root)
    _check(snapshot(root) == identity)
    # Transfer only reachable history to a new object database. There is no
    # clone --local, hardlink, shared object store or publication capability.
    _git(work, 'init', '--quiet', '--initial-branch=main')
    _git(work, 'config', 'user.name', USER)
    _git(work, 'config', 'user.email', EMAIL)
    origin = work / ORIGIN
    _git(work, 'init', '--quiet', '--bare', str(origin))
    # The disposable bare origin may use a site-specific initial branch.
    bare_head = _git(root / ORIGIN, 'symbolic-ref', 'HEAD').decode().strip()
    _git(origin, 'symbolic-ref', 'HEAD', bare_head)
    _git(work, 'remote', 'add', 'origin', str(origin))
    _git(origin, 'fetch', '--quiet', '--no-tags', '--no-write-fetch-head', str(root / ORIGIN),
         'refs/heads/main:refs/heads/main')
    _git(work, 'fetch', '--quiet', '--no-tags', '--no-write-fetch-head', 'origin')
    _git(work, 'update-ref', 'refs/heads/main', 'refs/remotes/origin/main')
    _git(work, 'read-tree', 'HEAD')
    for path, info in _entries(root):
        dest = work / path.relative_to(root)
        if stat.S_ISDIR(info.st_mode):
            dest.mkdir()
        else:
            shutil.copyfile(path, dest, follow_symlinks=False)
            _check(not dest.is_symlink())
        dest.chmod(stat.S_IMODE(info.st_mode))
    _check(stamp(root) == before and snapshot(work) == identity)
    return work
