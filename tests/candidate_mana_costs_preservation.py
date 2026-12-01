"""Finite pinned successor views, never production identity or authority."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
LEDGER=ROOT/'tests/fixtures/candidate_mana_costs_v1/successors.json'
LEDGER_SHA256='461fa2d52f3ee80ac1d58a992816f0e73316bcc504aa7caf4fbd5f923de3170d'
BASE='719598e531e68797361aeb76799a4c4a9652a8c6'
TREE='4fc6b9f4e2d8b0c4e673b888374c29246ff06a69'
REPLACEMENTS=frozenset(('PROJECT_INVENTORY.md','docs/ROADMAP.md','docs/PROJECT_STATUS.md',
    'tests/private_factual_candidate_preservation.py','tests/test_private_factual_candidate_preservation.py'))
ADDITIONS=frozenset(('src/card_intelligence/candidate_mana_costs.py',
    'src/card_intelligence/candidate_snapshot_v2.py','tests/test_candidate_mana_costs.py',
    'tests/test_candidate_snapshot_v2.py','tests/test_candidate_mana_costs_preservation.py',
    'docs/CANDIDATE_GENERIC_MANA_TAP_V1.md'))


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def ledger():
    raw=LEDGER.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=LEDGER_SHA256:raise AssertionError('exact generic-mana successor ledger required')
    value=json.loads(raw)
    if (value['base']!=BASE or value['tree']!=TREE or set(value['replacements'])!=REPLACEMENTS
        or set(value['additions'])!=ADDITIONS):raise AssertionError('exact additive generic-mana scope required')
    return value


def preceding_bytes(name,raw):
    from candidate_mana_choices_preservation import preceding_bytes as successor
    raw=successor(name,raw)
    if type(name) is not str or type(raw) is not bytes:raise AssertionError('named exact predecessor bytes required')
    if name not in REPLACEMENTS:return raw
    row=ledger()['replacements'][name]
    if pin(raw)==row['old'] or pin(raw) in row['ancestors']:return raw
    if pin(raw)!=row['new']:raise AssertionError('unrecognized generic-mana successor')
    edit=row['edit'];start,end=edit['start'],edit['end']
    if hashlib.sha256(raw[start:end]).hexdigest()!=edit['new_sha256']:raise AssertionError('exact successor edit required')
    result=raw[:start]+edit['old'].encode()+raw[end:]
    if pin(result)!=row['old']:raise AssertionError('exact historical predecessor required')
    return result


def is_addition(path,root=ROOT):
    from candidate_mana_choices_preservation import is_addition as successor
    if successor(path,root):return True
    name=path.relative_to(root).as_posix()
    if name not in ADDITIONS:return False
    if (any(p.is_symlink() for p in (path,*path.parents)) or not path.is_file()
        or path.stat().st_mode&0o111 or pin(preceding_bytes(name,path.read_bytes()))!=ledger()['additions'][name]):
        raise AssertionError('exact ordinary generic-mana addition required')
    return True
