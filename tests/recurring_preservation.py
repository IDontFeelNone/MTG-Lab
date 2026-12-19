"""Finite test-only reversal to the approved PR 271 tree and native runtime."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import efficiency_preservation as efficiency

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'tests/fixtures/recurring_v1/successors.json'
SHA256 = '158f8da3dec990d0d5db3315f8bf6a78eba8ab1159def30cc400d3a9dc636ee9'
NAMES = frozenset({'src/market/watchlist_authority.py', 'src/market/watchlist_pilot.py',
                   'src/market/watchlist_operation.py', 'src/market/watchlist_store.py',
                   'tests/test_release_evidence_preservation.py'})


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def ledger():
    raw = LEDGER.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise AssertionError('exact recurring pilot successor ledger required')
    return json.loads(raw)


def preceding(name, raw):
    raw = efficiency.preceding(name, raw)
    if name not in NAMES:
        return raw
    if type(raw) is not bytes:
        raise AssertionError('exact named pilot bytes required')
    row = ledger()['replacements'][name]
    actual = pin(raw)
    if actual == row['old'] or actual in row['ancestors']:
        return raw
    if actual != row['new']:
        raise AssertionError('unknown recurring pilot successor: ' + name)
    for start, end, old in reversed(row['edits']):
        raw = raw[:start] + old.encode() + raw[end:]
    if pin(raw) != row['old']:
        raise AssertionError('exact reviewed pilot predecessor required')
    return raw


@contextmanager
def reviewed_runtime():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for area in ('src', 'tests'):
            shutil.copytree(ROOT / area, root / area, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        for name in NAMES | efficiency.FIXTURES | {'src/release_validation.py'}:
            (root / name).write_bytes(preceding(name, (ROOT / name).read_bytes()))
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(root / 'src'), str(root / 'tests')]))
        yield root, env


def native():
    with reviewed_runtime() as (root, env):
        script = 'from market.watchlist_store import implementation_identity; print(implementation_identity())'
        identity = subprocess.check_output([sys.executable, '-c', script], cwd=root, env=env, text=True).strip()
        result = subprocess.run([sys.executable, '-m', 'unittest',
                                 'test_market_watchlist_pilot.PilotTests.test_complete_native_vertical_checkpoints_and_exact_readback',
                                 'test_market_watchlist_pilot.PilotTests.test_approval_release_policy_and_destination_substitution_refuse'],
                                cwd=root, env=env, capture_output=True, text=True, timeout=180)
        if result.returncode:
            raise AssertionError(result.stderr)
        return identity
