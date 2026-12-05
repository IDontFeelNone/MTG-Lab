"""Finite pinned test/document successor views; never runtime authority."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
LEDGER=ROOT/'tests/fixtures/candidate_mana_choices_v1/successors.json'
LEDGER_SHA256='19dacecb928dd16a0362cc1b1801036fe6ff7007de400deaa7d36d2f690772cb'
BASE='b6176a28114f0b4946686845369c7d094722b4d3'
TREE='827d4b1c180bd6f7ab3cf12e889d3045c5f56a50'
REPLACEMENTS=frozenset(('PROJECT_INVENTORY.md','docs/ROADMAP.md','docs/PROJECT_STATUS.md',
    'tests/candidate_mana_costs_preservation.py','tests/test_candidate_mana_costs_preservation.py'))
ADDITIONS=frozenset(('src/card_intelligence/candidate_mana_families.py',
    'src/card_intelligence/candidate_snapshot_v3.py','tests/test_candidate_mana_families.py',
    'tests/test_candidate_snapshot_v3.py','tests/test_candidate_mana_choices_preservation.py',
    'docs/CANDIDATE_MANA_COLOR_SELECTION_V1.md'))


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def ledger():
    raw=LEDGER.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=LEDGER_SHA256:raise AssertionError('exact choice successor ledger required')
    value=json.loads(raw)
    if (value['base']!=BASE or value['tree']!=TREE or set(value['replacements'])!=REPLACEMENTS
        or set(value['additions'])!=ADDITIONS):raise AssertionError('exact additive choice scope required')
    return value


def preceding_bytes(name,raw):
    from watchlist_preservation import preceding_bytes as successor
    raw=successor(name,raw)
    if type(name) is not str or type(raw) is not bytes:raise AssertionError('named exact predecessor bytes required')
    if name not in REPLACEMENTS:return raw
    row=ledger()['replacements'][name]
    if pin(raw)==row['old'] or pin(raw) in row['ancestors']:return raw
    if pin(raw)!=row['new']:raise AssertionError('unrecognized choice successor')
    edit=row['edit'];start,end=edit['start'],edit['end']
    if hashlib.sha256(raw[start:end]).hexdigest()!=edit['new_sha256']:raise AssertionError('exact choice edit required')
    result=raw[:start]+edit['old'].encode()+raw[end:]
    if pin(result)!=row['old']:raise AssertionError('exact historical predecessor required')
    return result


def is_addition(path,root=ROOT):
    from watchlist_preservation import is_addition as successor,preceding_bytes as preceding
    if successor(path,root):return True
    name=path.relative_to(root).as_posix()
    if name not in ADDITIONS:return False
    if (any(p.is_symlink() for p in (path,*path.parents)) or not path.is_file()
        or path.stat().st_mode&0o111 or pin(preceding(name,path.read_bytes()))!=ledger()['additions'][name]):
        raise AssertionError('exact ordinary choice addition required')
    return True
