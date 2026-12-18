"""Finite test-only reversal to the approved PR 270 tree and native runtime."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import recurring_preservation as recurring

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'tests/fixtures/record_checkout_v1/successors.json'
SHA256 = 'eeb1bdb170007f35d57f7375a220318f7d348d3f451a00bc6f832e59d100981d'
NAMES = frozenset({'src/market/watchlist_platform.py', 'src/market/watchlist_pilot.py',
                   'tests/market_production_fixture.py', 'tests/test_release_evidence_preservation.py'})


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def ledger():
    raw = LEDGER.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise AssertionError('exact record checkout successor ledger required')
    return json.loads(raw)


def preceding(name, raw):
    raw = recurring.preceding(name, raw)
    if name not in NAMES:
        return raw
    if type(raw) is not bytes:
        raise AssertionError('exact named checkout bytes required')
    row = ledger()['replacements'][name]
    actual = pin(raw)
    if actual == row['old'] or actual in row['ancestors']:
        return raw
    if actual != row['new']:
        raise AssertionError('unknown record checkout successor: ' + name)
    for start, end, old in reversed(row['edits']):
        raw = raw[:start] + old.encode() + raw[end:]
    if pin(raw) != row['old']:
        raise AssertionError('exact reviewed checkout predecessor required')
    return raw


def native():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for area in ('src', 'tests'):
            shutil.copytree(ROOT / area, root / area, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        for name in NAMES | recurring.NAMES | recurring.efficiency.FIXTURES | {'src/release_validation.py'}:
            (root / name).write_bytes(preceding(name, (ROOT / name).read_bytes()))
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(root / 'src'), str(root / 'tests')]))
        script = 'from market.watchlist_store import implementation_identity; print(implementation_identity())'
        identity = subprocess.check_output([sys.executable, '-c', script], cwd=root, env=env, text=True).strip()
        result = subprocess.run([sys.executable, '-m', 'unittest',
                                 'test_market_watchlist_pilot.PilotTests.test_complete_native_vertical_checkpoints_and_exact_readback',
                                 'test_market_watchlist_pilot.PilotTests.test_approval_release_policy_and_destination_substitution_refuse'],
                                cwd=root, env=env, capture_output=True, text=True, timeout=180)
        if result.returncode:
            raise AssertionError(result.stderr)
        return identity
