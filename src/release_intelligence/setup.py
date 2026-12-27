"""Offline installation of independently approved V2 records and existing originals."""
from __future__ import annotations

from contextlib import contextmanager
import ctypes
import errno
import fcntl
import json
import os
from pathlib import Path
import pwd
import resource
import stat
import subprocess
import sys

from private_research.isolation import contain
from research_knowledge import local, policy
from research_knowledge.policy import BULK, CR, Refused, _require
from . import companion

_MENU = (
    ("Prepare this offline account and identify the processor", ("prepare",)),
    ("Install or renew rules", ("install", CR)),
    ("Install or renew cards", ("install", BULK)),
    ("Study latest rules", ("inspect", CR)),
    ("Study latest cards", ("inspect", BULK)),
    ("Recover interrupted rules setup", ("recover", CR)),
    ("Recover interrupted card setup", ("recover", BULK)),
    ("Stop rules access on this host", ("revoke", CR)),
    ("Stop card access on this host", ("revoke", BULK)),
    ("Check rules controls and file metadata", ("check", CR)),
    ("Check card controls and file metadata", ("check", BULK)),
    ("Find supported actions in the latest card release", ("recognize", BULK)),
    ("Reassess two card releases", ("reassess", BULK)),
    ("Check rules changes against mechanical projections", ("impact", CR)),
)
_FOLDERS = (".mtglab-checkpoints", ".mtglab-approvals", ".mtglab-inbox", ".mtglab-inputs")


@contextmanager
def _locked():
    home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
    _require(home.is_absolute() and ".." not in home.parts and home.lstat().st_uid == os.geteuid(),
             "PRIVATE_PATH_REQUIRED")
    # Check ancestry before creating directories. The account home itself
    # may be searchable. The four private directories must be owner-only.
    for directory in (home, *home.parents):
        mode = directory.lstat().st_mode
        git = directory / ".git"
        _require(stat.S_ISDIR(mode) and (not mode & 0o022 or mode & stat.S_ISVTX)
                 and not git.is_file() and not git.is_symlink()
                 and not (git / "HEAD").is_file(), "PRIVATE_PATH_REQUIRED")
    fd = os.open(home, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused("BUSY") from None
        yield home
    finally:
        os.close(fd)


def _sync(directory):
    fd = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _present(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


def _place(candidate, destination):
    """Linux renameat2(RENAME_NOREPLACE) closes the no-clobber race."""
    rename = ctypes.CDLL(None, use_errno=True).renameat2
    rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
    at_fdcwd, noreplace = -100, 1
    if rename(at_fdcwd, os.fsencode(candidate), at_fdcwd, os.fsencode(destination), noreplace):
        error = ctypes.get_errno()
        _require(error != errno.EEXIST, "DUPLICATE_INPUT")
        raise OSError(error, os.strerror(error))


def _prepare(home):
    for name in _FOLDERS:
        folder = home / name
        folder.mkdir(mode=0o700, exist_ok=True)
        policy._private(folder)
    _sync(home)


class _Incoming:
    """Read the pending register using V2. The trust directory never moves."""
    def __init__(self, home):
        self.home = home

    def __truediv__(self, name):
        return self.home / {".mtglab-approvals": ".mtglab-inbox",
                            ".mtglab-checkpoints": ".mtglab-checkpoints"}[name]


def _current(home, source, processor, incoming):
    _require(source in policy.LIMITS and type(incoming) is bool)
    _require(policy.implementation() == processor, "PROCESSOR_CHANGED")
    controls = _Incoming(home) if incoming else home
    dates, pin = companion._latest(controls, source, 1)
    try:
        release, = policy._authorize(controls, source, dates, processor)
    except FileNotFoundError:
        raise Refused("MISSING_CONTROL") from None
    _require(release.scope_pin == pin, "CHECKPOINT_MISMATCH")
    return release


def _path(home, release, pending):
    return home / ".mtglab-inputs" / (
        release.source + ".pending" if pending else release.sha256)


def _verify_child(source, processor, incoming, pending, pin, stamp):
    """Only this contained child may open an original. No result payload."""
    contain()
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    home = Path.cwd()
    release = _current(home, source, processor, incoming)
    _require(release.scope_pin == pin and type(pending) is bool)
    path = _path(home, release, pending)
    stream, before = policy._private_file(path, release.size)
    with stream:
        _require(before == tuple(stamp))
        reader = local._Reader(stream, release)
        while reader.read(262144):
            pass
        reader.verify()
        _require(policy._regular(path, release.size) == before)
    _require(_current(home, source, processor, incoming) == release)


_CHILD = """
import json, os, sys
sys.path.insert(0, sys.argv[1])
try:
    from release_intelligence.setup import _verify_child
    _verify_child(*json.load(sys.stdin))
    sys.stdout.write("verified")
except BaseException:
    os._exit(70)
"""


def _verify(home, release, processor, incoming, pending, stamp):
    args = [release.source, processor, incoming, pending, release.scope_pin, stamp]
    src = str(Path(__file__).resolve().parents[1])
    run = subprocess.run(
        [sys.executable, "-I", "-B", "-c", _CHILD, src], cwd=home,
        env={"LANG": "C.UTF-8", "OPENBLAS_NUM_THREADS": "1"}, close_fds=True,
        input=json.dumps(args).encode(), capture_output=True, timeout=120, check=False)
    _require(run.returncode == 0 and run.stdout == b"verified" and not run.stderr, "VERIFY_FAILED")


def _install(home, source):
    """Resume at either durable rename. Never stage or derive a trust anchor."""
    _prepare(home)
    processor = policy.implementation()
    staged = home / ".mtglab-inbox" / source
    active = home / ".mtglab-approvals" / source
    incoming = _present(staged)
    release = _current(home, source, processor, incoming)
    destination = _path(home, release, False)
    candidate = _path(home, release, True)
    pending = _present(candidate)
    if pending:
        _require(incoming, "MISSING_REGISTER")
        _require(not _present(destination), "DUPLICATE_INPUT")
    else:
        candidate = destination
    try:
        stamp = policy._regular(candidate, release.size)
    except FileNotFoundError:
        raise Refused("MISSING_INPUT") from None
    _require(stamp[2] == release.size, "UNSAFE_PRIVATE_INPUT")
    _verify(home, release, processor, incoming, pending, stamp)
    _require(_current(home, source, processor, incoming) == release, "CHECKPOINT_MISMATCH")
    _require(policy._regular(candidate, release.size) == stamp, "MUTATED_INPUT")
    if pending:
        _place(candidate, destination)
    _sync(destination.parent)
    if incoming:
        if _present(active):
            policy._regular(active, 65536)
        _require(_current(home, source, processor, True) == release, "CHECKPOINT_MISMATCH")
        os.replace(staged, active)
    _sync(active.parent)
    _sync(staged.parent)
    _require(_current(home, source, processor, False) == release, "CHECKPOINT_MISMATCH")
    # A rename changes ctime. Device, inode, size and mtime stay constant.
    _require(policy._regular(destination, release.size)[:4] == stamp[:4], "MUTATED_INPUT")


def _revoke(home, source):
    """Local emergency stop, independent of release, issuer and worker health."""
    folder = home / ".mtglab-checkpoints"
    policy._private(folder)
    current, stopped = folder / source, folder / (source + "-stopped")
    if _present(current):
        if _present(stopped):
            policy._regular(stopped, 65536)
        policy._regular(current, 65536)
        os.replace(current, stopped)
    _sync(folder)
    _require(not _present(current), "STOP_FAILED")


_HINTS = {
    **companion._HINTS,
    "MISSING_REGISTER": "Ask the trusted channel to deliver the reviewed register and live pin.",
    "MISSING_INPUT": "Have the custodian stage the eligible original. Then choose Recover.",
    "DUPLICATE_INPUT": "Two originals conflict. Have the custodian reconcile them before recovery.",
    "VERIFY_FAILED": "Check the original and worker with the custodian. Then choose Recover.",
    "BUSY": "Another setup is running. Let it finish before trying again.",
    "STOP_FAILED": "Stop use and have the trusted channel withdraw the checkpoint immediately.",
    "UNAVAILABLE": "Pause use. Reconcile independent custody and choose Recover after interruption.",
}


def main(args):
    try:
        if not args:
            print("Offline private study · start with 1 on a new account")
            for number, (label, _) in enumerate(_MENU, 1):
                print(f"{number:2}  {label}")
            choice = input("Number or Enter to cancel > ")
            if not choice:
                return 0
            _require(choice in {str(i) for i in range(1, len(_MENU) + 1)}, "INVALID_CHOICE")
            args = _MENU[int(choice) - 1][1]
            if args[0] == "revoke" and input(
                    "Withdraw the local checkpoint? Only the trusted channel can restore access. "
                    "Type STOP to continue > ") != "STOP":
                return 0
        _require(tuple(args) in {item for _, item in _MENU}, "INVALID_CHOICE")
        action = args[0]
        if action in ("check", "inspect", "recognize", "reassess", "impact"):
            return companion.main(args)
        with _locked() as home:
            if action == "prepare":
                processor = policy.implementation()
                companion._worker(processor)
                _prepare(home)
                _require(policy.implementation() == processor, "PROCESSOR_CHANGED")
                print("Private folders and isolated worker ready. Processor for independent review")
                print(processor)
                print("Have the trusted channel bind the operation and stage the eligible original.")
                print("When it confirms delivery, choose Install or renew. See docs/RELEASE_SETUP.md.")
            elif action == "revoke":
                _revoke(home, args[1])
                print("Local access stopped. Notify the trusted channel and keep the checkpoint offline.")
            else:
                _install(home, args[1])
                print("Latest register, processor and original verified. Choose Study next.")
        return 0
    except Refused as exc:
        code = str(exc) if str(exc) in _HINTS else "UNAVAILABLE"
    except (Exception, KeyboardInterrupt):
        code = "UNAVAILABLE"
    print(f"Stopped ({code}). {_HINTS[code]}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
