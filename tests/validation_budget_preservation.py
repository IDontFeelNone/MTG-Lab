"""Finite test/document budget successors; no runtime verification exceptions."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = 'cf25c7180de90dfe1930b76b9a3587a82a65314c'
TREE = 'dd5d4b39b2418b160492049f205783424b520843'
LEDGER = ROOT / 'tests/fixtures/validation_budget_v2/successors.json'
LEDGER_SHA256 = 'a8bebf8d9097240c6aa0eccfdca37657989df984114bf0cb92d1796c605b02a3'
REPLACEMENTS = frozenset(('tests/publication_validation_regression.py',
    'tests/watchlist_preservation.py', 'docs/PRIVATE_MARKET_WATCHLIST_MONITOR_V1.md'))
ADDITIONS = frozenset(('src/production_evidence/admission_validation_v2.py',
    'tests/test_admission_validation_budget_v2.py',
    'tests/fixtures/validation_budget_v2/predecessor-runtime.json'))


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def ledger():
    raw = LEDGER.read_bytes()
    if hashlib.sha256(raw).hexdigest() != LEDGER_SHA256:
        raise AssertionError('exact validation-budget ledger required')
    value = json.loads(raw)
    if (value['base'] != BASE or value['tree'] != TREE
            or set(value['replacements']) != REPLACEMENTS
            or set(value['additions']) != ADDITIONS):
        raise AssertionError('exact isolated validation-budget scope required')
    return value


def preceding_bytes(name, raw):
    from storage_integrity_preservation import preceding_bytes as reviewed
    raw = reviewed(name, raw)
    if type(name) is not str or type(raw) is not bytes:
        raise AssertionError('named exact predecessor bytes required')
    if name not in REPLACEMENTS:
        return raw
    row = ledger()['replacements'][name]
    if pin(raw) == row['old']:
        return raw
    if pin(raw) != row['new']:
        raise AssertionError('unrecognized validation-budget successor')
    edit = row['edit']; start, end = edit['start'], edit['end']
    if hashlib.sha256(raw[start:end]).hexdigest() != edit['new_sha256']:
        raise AssertionError('exact validation-budget delta required')
    result = raw[:start] + edit['old'].encode() + raw[end:]
    if pin(result) != row['old']:
        raise AssertionError('exact budget predecessor required')
    return result


def is_addition(path, root=ROOT):
    from storage_integrity_preservation import is_addition as reviewed
    from storage_integrity_preservation import preceding_bytes as reviewed_bytes
    if reviewed(path, root):
        return True
    name = path.relative_to(root).as_posix()
    if name not in ADDITIONS:
        return False
    if (any(p.is_symlink() for p in (path, *path.parents)) or not path.is_file()
            or path.stat().st_mode & 0o111
            or pin(reviewed_bytes(name, path.read_bytes())) != ledger()['additions'][name]):
        raise AssertionError('exact ordinary validation-budget addition required')
    return True
