"""Finite exact successor views; never runtime authority or a hash bypass."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
LEDGER=ROOT/'tests/fixtures/private_factual_candidate_v1/successors.json'
LEDGER_SHA256='264185bf93e77be7867abb60cdcc575529d2af511be80c34ae4da4340a5280c1'
BASE='f405358f8effbc5456acb12b55ae504461c28c3a'
TREE='3dce9c451caf09c00c8cab1166913748f1a917fb'
REPLACEMENTS=frozenset(('PROJECT_INVENTORY.md','docs/ROADMAP.md','docs/PROJECT_STATUS.md',
    'tests/candidate_abilities_preservation.py','tests/test_candidate_abilities_preservation.py'))
ADDITIONS=frozenset(('src/card_intelligence/candidate_evidence_v2.py',
    'src/card_intelligence/candidate_snapshot.py','tests/private_factual_candidate_fixture.py',
    'tests/test_private_factual_candidate.py','tests/test_private_factual_candidate_preservation.py',
    'docs/PRIVATE_FACTUAL_CANDIDATE_COMPATIBILITY_V1.md'))


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def ledger():
    raw=LEDGER.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=LEDGER_SHA256:raise AssertionError('exact factual-candidate successor ledger required')
    value=json.loads(raw)
    if (value['base']!=BASE or value['tree']!=TREE or set(value['replacements'])!=REPLACEMENTS
        or set(value['additions'])!=ADDITIONS):raise AssertionError('exact additive successor scope required')
    return value


def preceding_bytes(name,raw):
    from candidate_mana_costs_preservation import preceding_bytes as successor
    raw=successor(name,raw)
    if type(name) is not str or type(raw) is not bytes:raise AssertionError('named exact predecessor required')
    if name not in REPLACEMENTS:return raw
    row=ledger()['replacements'][name]
    if pin(raw)==row['old'] or pin(raw) in row['ancestors']:return raw
    if pin(raw)!=row['new']:raise AssertionError('unrecognized factual-candidate successor')
    edit=row['edit'];start,end=edit['start'],edit['end']
    if hashlib.sha256(raw[start:end]).hexdigest()!=edit['new_sha256']:raise AssertionError('exact successor edit required')
    result=raw[:start]+edit['old'].encode()+raw[end:]
    if pin(result)!=row['old']:raise AssertionError('exact historical predecessor required')
    return result


def is_addition(path,root=ROOT):
    from candidate_mana_costs_preservation import is_addition as successor
    if successor(path,root):return True
    name=path.relative_to(root).as_posix()
    if name not in ADDITIONS:return False
    if (any(p.is_symlink() for p in (path,*path.parents)) or not path.is_file()
        or path.stat().st_mode&0o111 or pin(preceding_bytes(name,path.read_bytes()))!=ledger()['additions'][name]):
        raise AssertionError('exact ordinary successor addition required')
    return True
