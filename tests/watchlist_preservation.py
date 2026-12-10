"""Finite test/document successors; production authority and historical pins unchanged."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE='df1d423a73cbc60eae40c8186ce328dac03cf1ee'
TREE='3f5ac25dbedd707e58f13877cd69de116da3e7d0'
LEDGER=ROOT/'tests/fixtures/market_watchlist_v1/successors.json'
LEDGER_SHA256='40d7c14f188823690074f27b65d7c786fd61dd44485476d27d6f6521bc0180a9'
REPLACEMENTS=frozenset(('VISION.md','docs/AI_ARCHITECTURE_VISION.md',
    'docs/MECHANICAL_CARD_INTELLIGENCE.md','docs/CODEX_WORKFLOW.md','PROJECT_INVENTORY.md',
    'docs/PROJECT_STATUS.md','docs/ROADMAP.md','docs/HANDOFF.md',
    'tests/candidate_mana_choices_preservation.py','tests/test_candidate_mana_choices_preservation.py',
    'tests/test_candidate_abilities_preservation.py','tests/test_private_factual_candidate_preservation.py',
    'tests/test_candidate_mana_costs_preservation.py'))
ADDITIONS=frozenset(('src/market/watchlist.py','src/market/watchlist_service.py',
    'src/market/watchlist_store.py','src/market/watchlist_run.py','tests/test_market_watchlist.py',
    'tests/test_market_watchlist_run.py','tests/test_market_watchlist_preservation.py',
    'docs/PRIVATE_MARKET_WATCHLIST_MONITOR_V1.md',
    'operations/private-market-watchlist/workflow.yml.template',
    'operations/private-market-watchlist/watchlist-form.yml.template'))


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def ledger():
    raw=LEDGER.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=LEDGER_SHA256:raise AssertionError('exact watchlist successor ledger required')
    d=json.loads(raw)
    if d['base']!=BASE or d['tree']!=TREE or set(d['replacements'])!=REPLACEMENTS or set(d['additions'])!=ADDITIONS:
        raise AssertionError('exact bounded watchlist scope required')
    return d


def preceding_bytes(name,raw):
    from watchlist_activation_preservation import preceding_bytes as activation
    raw=activation(name,raw)
    from validation_budget_preservation import preceding_bytes as successor
    raw=successor(name,raw)
    if type(name) is not str or type(raw) is not bytes:raise AssertionError('named exact predecessor bytes required')
    if name not in REPLACEMENTS:return raw
    row=ledger()['replacements'][name]
    if pin(raw)==row['old'] or pin(raw) in row['ancestors']:return raw
    if pin(raw)!=row['new']:raise AssertionError('unrecognized watchlist successor')
    e=row['edit'];start,end=e['start'],e['end']
    if hashlib.sha256(raw[start:end]).hexdigest()!=e['new_sha256']:raise AssertionError('exact watchlist delta required')
    result=raw[:start]+e['old'].encode()+raw[end:]
    if pin(result)!=row['old']:raise AssertionError('historical watchlist predecessor required')
    return result


def is_addition(path,root=ROOT):
    from watchlist_activation_preservation import is_addition as activation,preceding_bytes as activation_bytes
    if activation(path,root):return True
    from validation_budget_preservation import is_addition as successor,preceding_bytes as preceding
    if successor(path,root):return True
    name=path.relative_to(root).as_posix()
    if name not in ADDITIONS:return False
    if any(p.is_symlink() for p in (path,*path.parents)) or not path.is_file() or path.stat().st_mode&0o111 or pin(preceding(name,activation_bytes(name,path.read_bytes())))!=ledger()['additions'][name]:
        raise AssertionError('exact ordinary watchlist addition required')
    return True
