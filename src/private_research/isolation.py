"""Closed Linux transport for authored demonstrations only. No external input paths."""
import ctypes
import errno
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile

from . import scope


class IsolationError(ValueError):
    pass


def contain(*, importer=False):
    """Restrict an already separate single-thread interpreter before materialization.

    The trusted native code and kernel remain in the trusted computing base.
    Never apply this irreversible filter to the parent process.
    """
    if len(os.listdir('/proc/self/task')) != 1:
        raise IsolationError('single thread required')
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    size = (1 << 30) if importer else (32 << 20)  # inherited V1 worker sets 1 GiB
    resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))
    resource.setrlimit(resource.RLIMIT_CPU, (90, 90))
    os.umask(0o077)
    libc = ctypes.CDLL(None)
    if libc.prctl(4, 0, 0, 0, 0) or libc.prctl(38, 1, 0, 0, 0):
        raise IsolationError('required kernel protection unavailable')
    lib = ctypes.CDLL('libseccomp.so.2')
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_load.argtypes = lib.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x7fff0000)  # SCMP_ACT_ALLOW
    if not ctx:
        raise IsolationError('filter unavailable')
    try:
        blocked = ('socket socketpair connect bind listen accept accept4 sendto sendmsg sendmmsg '
                   'ptrace process_vm_writev '
                   'io_uring_setup io_uring_enter io_uring_register pidfd_getfd').split()
        if not importer:
            blocked.extend('fork vfork clone clone3 execve execveat'.split())
        for name in blocked:
            nr = lib.seccomp_syscall_resolve_name(name.encode())
            if nr == -1 or lib.seccomp_rule_add(ctx, 0x50000 | errno.EPERM, nr, 0):
                raise IsolationError('kernel rule unavailable')
        if lib.seccomp_load(ctx):
            raise IsolationError('filter rejected')
    finally:
        lib.seccomp_release(ctx)


def isolated_index(release='relay-1', *, source='authored', processor='native'):
    """Authorize in parent and fresh child. Accept only identical minimized structures."""
    for op in ('read', 'checksum', 'parse', 'retain_structure'):
        scope.require(source, release, op, processor=processor)
    with tempfile.TemporaryDirectory() as folder:
        run = launch(folder, release)
        if run.returncode or run.stderr:
            raise IsolationError('processor unavailable')
        expected = scope.index(release)
        if run.stdout != json.dumps(expected, sort_keys=True).encode():
            raise IsolationError('processor result mismatch')
        return expected


def launch(folder, selector):
    """No caller command, script, ambient credentials, input descriptor or writable cache."""
    if type(selector) is not str or selector not in ('relay-1', 'relay-2', 'proof'):
        raise IsolationError('invalid operation')
    from canonical_import.mtgjson_factual import private_root
    path = private_root(folder)
    if any(path.iterdir()):
        raise IsolationError('fresh scratch required')
    src = Path(__file__).resolve().parents[1]
    # The proof harness is a repository test fixture, never an operator processor.
    script = """
import os, sys, json
sys.path.insert(0, sys.argv[1])
from private_research.isolation import contain, scope
contain(importer=sys.argv[2] == 'proof')
try:
    if sys.argv[2] == 'proof':
        sys.path.insert(0, os.path.join(os.path.dirname(sys.argv[1]), 'tests'))
        import research_isolation_fixture as f
        result = f.prove()
    else:
        result = scope.index(sys.argv[2])
    sys.stdout.write(json.dumps(result, sort_keys=True))
except BaseException:
    os._exit(70)
"""
    return subprocess.run([sys.executable, '-I', '-B', '-c', script, str(src), selector],
        cwd=path, env={'HOME': str(path), 'TMPDIR': str(path), 'SQLITE_TMPDIR': str(path),
                       'LANG': 'C.UTF-8', 'OPENBLAS_NUM_THREADS': '1'},
        stdin=subprocess.DEVNULL, capture_output=True, close_fds=True, timeout=120)


if __name__ == '__main__':
    print(json.dumps(isolated_index(), sort_keys=True))
