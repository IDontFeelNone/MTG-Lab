"""Test-only, exact inverse of the V3 validation and release succession."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'tests/fixtures/validation_capacity_v3/successors.json'
SHA256 = '6731512220e9429744ffa10f806fcd3436f3e2fa39c767285fafc45f90d8546d'
BASE = '3fe37e75124319feafd9f02e484b030c1427d346'
TREE = '53254c325e7bbadbff4af5248ae2c4a5d73ce39a'
NAMES = frozenset({
    'src/market/watchlist_authority.py',
    'src/release_validation.py',
    'tests/fresh_discovery_policy.py',
    'tests/market_production_fixture.py',
    'tests/publication_validation_regression.py',
    'tests/test_ci_workflow_efficiency.py',
    'tests/test_market_release_evidence.py',
    'tests/test_release_evidence_preservation.py',
})
ADDITIONS = frozenset({
    'src/production_evidence/admission_validation_v3.py',
    'tests/expanded_inputs.py',
    'tests/expanded_validation.py',
})


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def ordinary_bytes(path):
    if (any(p.is_symlink() for p in (path, *path.parents)) or not path.is_file()
            or path.stat().st_mode & 0o111):
        raise AssertionError('ordinary non-executable file required')
    return path.read_bytes()


def ledger():
    raw = ordinary_bytes(LEDGER)
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise AssertionError('exact validation capacity ledger required')
    data = json.loads(raw)
    if (data['base'] != BASE or data['tree'] != TREE
            or set(data['replacements']) != NAMES or set(data['additions']) != ADDITIONS):
        raise AssertionError('exact plan-family predecessor and scope required')
    return data


def original(name, raw):
    """Require the closed successor first, then verify the full reconstructed file."""
    if type(name) is not str or name not in NAMES or type(raw) is not bytes:
        raise AssertionError('named exact successor bytes required')
    row = ledger()['replacements'][name]
    if pin(raw) != row['new']:
        raise AssertionError('unknown validation capacity successor: ' + name)
    for start, end, old in reversed(row['edits']):
        raw = raw[:start] + old.encode() + raw[end:]
    if pin(raw) != row['old']:
        raise AssertionError('exact reviewed predecessor required: ' + name)
    return raw


def preceding(name, raw):
    import research_preservation
    raw = research_preservation.prior(name, raw)
    # Older guards retain all their own pin checks on older inputs.
    if (type(name) is str and name in NAMES and type(raw) is bytes
            and pin(raw) == ledger()['replacements'][name]['new']):
        return original(name, raw)
    return raw


def is_addition(path, root=ROOT):
    import research_preservation
    if research_preservation.addition(path, root):
        return True
    name = path.relative_to(root).as_posix()
    if name not in ADDITIONS:
        return False
    if pin(ordinary_bytes(path)) != ledger()['additions'][name]:
        raise AssertionError('exact ordinary validation capacity addition required')
    return True


def native():
    """Exercise the PR 279 market verifier, original evidence fixtures and V2 helper."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for area in ('src', 'tests'):
            shutil.copytree(ROOT / area, root / area, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        for name in NAMES:
            (root / name).write_bytes(original(name, ordinary_bytes(ROOT / name)))
        for name in ADDITIONS:
            (root / name).unlink()
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(root / 'src'), str(root / 'tests')]))
        code = ('from market.watchlist_store import implementation_identity; '
                'print(implementation_identity())')
        identity = subprocess.check_output([sys.executable, '-B', '-c', code], cwd=root,
                                           env=env, text=True, timeout=30).strip()
        cases = [
            'test_market_release_evidence.EvidenceGraphs.test_merged_pr269_post_merge_reuse_regression',
            'test_market_release_evidence.EvidenceGraphs.test_direct_and_reused_release_bind_exact_independent_facts',
            'test_admission_validation_budget_v2.RegressionBudgetTests.test_fixed_success_over_one_hour_keeps_complete_result_contract',
        ]
        result = subprocess.run([sys.executable, '-B', '-m', 'unittest', *cases],
                                cwd=root, env=env, capture_output=True, text=True, timeout=60)
        if result.returncode or 'Ran 3 tests' not in result.stderr or not result.stderr.endswith('\nOK\n'):
            raise AssertionError(result.stderr)
        return identity
