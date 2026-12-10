"""Exact reviewed storage successors for tests only; never runtime authority."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE='348e86cb2a65d980f72db4b6b25ce88f219d904c'
TREE='974edfb9356619a8850d29aae011f6cd6d38defd'
OLD_IMPLEMENTATION='sha256:9817d64ef14fdc84260741ec38a1eebf146a1299c4ab2b7d9598d18cd1a728de'
LEDGER=ROOT/'tests/fixtures/market_watchlist_storage_integrity/successors.json'
LEDGER_SHA256='8df86e835bc86ff77f8a3b8af4fdf78a25d2a0050700542a2910ffaf374373af'
REPLACEMENTS=frozenset(('src/market/watchlist_store.py','tests/validation_budget_preservation.py',
    'tests/test_admission_validation_budget_v2.py','docs/PRIVATE_MARKET_WATCHLIST_MONITOR_V1.md'))
ADDITIONS=frozenset(('tests/test_market_watchlist_storage_integrity.py',))


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def ledger():
    raw=LEDGER.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=LEDGER_SHA256:
        raise AssertionError('exact storage-integrity ledger required')
    value=json.loads(raw)
    if (value['base']!=BASE or value['tree']!=TREE or set(value['replacements'])!=REPLACEMENTS
            or set(value['additions'])!=ADDITIONS or value['old_implementation']!=OLD_IMPLEMENTATION):
        raise AssertionError('exact reviewed storage-integrity scope required')
    return value


def preceding_bytes(name,raw):
    from watchlist_activation_preservation import preceding_bytes as activation
    raw=activation(name,raw)
    if type(name) is not str or type(raw) is not bytes:
        raise AssertionError('named exact reviewed bytes required')
    if name not in REPLACEMENTS:return raw
    row=ledger()['replacements'][name]
    if pin(raw)==row['old']:return raw
    if pin(raw)!=row['new']:raise AssertionError('unrecognized storage-integrity successor')
    edit=row['edit'];start,end=edit['start'],edit['end']
    if hashlib.sha256(raw[start:end]).hexdigest()!=edit['new_sha256']:
        raise AssertionError('exact storage-integrity delta required')
    result=raw[:start]+edit['old'].encode()+raw[end:]
    if pin(result)!=row['old']:raise AssertionError('exact reviewed predecessor required')
    return result


def is_addition(path,root=ROOT):
    name=path.relative_to(root).as_posix()
    if name not in ADDITIONS:return False
    if (any(p.is_symlink() for p in (path,*path.parents)) or not path.is_file()
            or path.stat().st_mode&0o111 or pin(path.read_bytes())!=ledger()['additions'][name]):
        raise AssertionError('exact ordinary storage-integrity addition required')
    return True
