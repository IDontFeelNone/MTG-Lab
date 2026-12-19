"""Single-deadline validation of a real, unpublished isolated writer expansion."""
import base64
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import tempfile
import time
import zlib

import release_validation as release
from .admission_validation_v2 import IsolatedRegressionPersistenceV2
from .automatic_updates import _check_public_bytes, digest
from .repository import EvidenceError

ROOT = Path(__file__).resolve().parents[2]
POLICY_VERSION = 'isolated-admission-validation-budget-v3'
ADMISSION_VALIDATION_TIMEOUT_SECONDS = 7200
MAX_LOG = 8 * 1024 * 1024


def implementation_identity(root=ROOT):
    return release.v3_identity(lambda name: (root / name).read_bytes())


def frame(raw):
    """The private raw log is authoritative. Transport every byte independently."""
    _check_public_bytes(raw)
    payload = base64.b64encode(zlib.compress(raw, 9))
    rows = [payload[i:i+3072] for i in range(0, len(payload), 3072)]
    encoded = b''.join([
        b'expanded-log-v3 begin %d %s\n' % (len(rows), digest(raw).encode()),
        *(b'expanded-log-v3 %d %s\n' % (i, row) for i, row in enumerate(rows, 1)),
        b'expanded-log-v3 end\n'])
    if release.v3_decode(encoded) != raw:
        raise EvidenceError('expanded log transport mismatch')
    return encoded


def environment(cache):
    # In particular, never inherit a Python cache, user site, Git redirection
    # or the invoking runner's credentials. Preserve V2's installed src origin.
    env = {k: v for k, v in os.environ.items() if k in {
        'PATH', 'HOME', 'LANG', 'LC_ALL', 'LC_CTYPE', 'TZ', 'TMPDIR', 'CI',
        'GITHUB_ACTIONS', 'RUNNER_OS', 'RUNNER_ARCH', 'CHROME_BIN', 'DISPLAY'}}
    env.update(PYTHONPATH=str(ROOT / 'src'), PYTHONPYCACHEPREFIX=str(cache),
               PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1',
               GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
    return env


def check_completion(raw, proof, nonce, policy):
    _check_public_bytes(raw)
    if proof != json.dumps([nonce, policy, digest(raw)]).encode():
        raise EvidenceError('invocation or transcript mismatch')
    report, suite = release.v3_report(raw, policy)
    if report['invocation'] != digest(json.dumps(nonce).encode()):
        raise EvidenceError('expanded invocation mismatch')
    return report, suite


def installed(root):
    # V2 imports the installed src tree. Match it to the disposable checkout
    # before any discovery, and detect same-byte substitutions during the run.
    def inventory(base):
        return sorted(p.relative_to(base) for p in (base / 'src').rglob('*')
                      if p.is_file() and '__pycache__' not in p.parts)

    names = inventory(ROOT)
    if names != inventory(root):
        raise EvidenceError('installed src inventory differs')
    rows = []
    for name in names:
        path = ROOT / name
        if path.is_symlink() or path.read_bytes() != (root / name).read_bytes():
            raise EvidenceError('installed src differs')
        info = path.stat()
        rows.append([str(name), info.st_ino, info.st_ctime_ns])
    return digest(rows)


_START = """import sys,os
sys.path[:0] = [os.path.abspath('tests'), os.getcwd()]
from expanded_validation import coordinate
coordinate(*sys.argv[1:])
"""


def stop(proc):
    if proc.poll() is None:
        proc.terminate()  # coordinator kills and reaps worker descendants
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
    # A lost coordinator can exit before its workers, even with status zero.
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


class IsolatedRegressionPersistenceV3(IsolatedRegressionPersistenceV2):
    """Retain live isolated capability and all original publication checks."""

    @staticmethod
    def _required_admission_validation(root):
        import expanded_inputs as inputs
        started = time.monotonic()
        deadline = started + ADMISSION_VALIDATION_TIMEOUT_SECONDS
        if any(key.startswith(('MTGLAB_', 'MTG_LAB_')) and key != 'MTG_LAB_ADMISSION_OIDC'
               for key in os.environ):
            raise EvidenceError('nonstandard test environment requires review')
        before = inputs.stamp(root)
        catalog = inputs.snapshot(root)
        source = installed(root)
        nonce = secrets.token_hex(32)
        policy = implementation_identity()
        if implementation_identity(root) != policy:
            raise EvidenceError('wrong installed or expanded policy')
        target = root / '.git/catalog-admission-validation.log'
        with tempfile.TemporaryDirectory(dir=root / '.git') as cache, \
                tempfile.TemporaryFile() as log, tempfile.TemporaryFile() as receipt:
            command = [sys.executable, '-P', '-c', _START, str(receipt.fileno()),
                       nonce, policy, str(deadline), catalog]
            proc = subprocess.Popen(command, cwd=root, env=environment(cache),
                                    stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                    start_new_session=True, pass_fds=(receipt.fileno(),))
            old = signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
            try:
                status = proc.wait(timeout=max(0, deadline - time.monotonic()))
            finally:
                signal.signal(signal.SIGTERM, old)
                stop(proc)
                log.seek(0)
                raw = log.read(MAX_LOG + 1)
                _check_public_bytes(raw)
                target.write_bytes(raw)
            receipt.seek(0)
            if status:
                raise EvidenceError('expanded validation subprocess failed')
            report, suite = check_completion(raw, receipt.read(513), nonce, policy)
        if policy != implementation_identity() or policy != implementation_identity(root):
            raise EvidenceError('validation policy drift')
        if (report['inputs'] != catalog or inputs.snapshot(root) != catalog
                or inputs.stamp(root) != before or installed(root) != source):
            raise EvidenceError('expanded publication inputs changed')
        elapsed = time.monotonic() - started
        if not 0 < suite <= elapsed < ADMISSION_VALIDATION_TIMEOUT_SECONDS:
            raise EvidenceError('expanded validation exhausted the shared deadline')
        return dict(tests=report['discovered'], exit_status=0, log_sha256=digest(raw),
                    elapsed_seconds=elapsed, suite_seconds=suite, ids=report['ids'],
                    inputs=report['inputs'], workers=len(report['workers']))
