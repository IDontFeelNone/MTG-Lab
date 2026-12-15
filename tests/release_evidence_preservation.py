"""Finite test-only inverse to the exact merged V4; never production authority."""
import hashlib
import json
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import record_checkout_preservation as checkout
import state_mana_preservation as state_mana
ROOT=Path(__file__).resolve().parents[1]
LEDGER=ROOT/'tests/fixtures/release_evidence_v1/successors.json'
_LEDGER_CACHE=None
LEDGER_SHA256='797287dda8a9bafb5fd749036aa4316664a50b16c065f82ad55ad548b0ab4a6b'
DEPTH_LEDGER = ROOT / 'tests/fixtures/release_evidence_v1/checkout_depth.json'
DEPTH_LEDGER_SHA256 = '36e3dd0784bba182347fa0bce77af1846dddf217eb48dd56ffe0ee91152260c0'
DEPTH_TEMPLATES = frozenset({
    'operations/private-market-watchlist/workflow.yml.template',
    'operations/private-market-watchlist/proposal-workflow.yml.template',
})

def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def ledger():
    global _LEDGER_CACHE
    raw=LEDGER.read_bytes()
    if _LEDGER_CACHE is not None and _LEDGER_CACHE[0]==raw:return _LEDGER_CACHE[1]
    if hashlib.sha256(raw).hexdigest()!=LEDGER_SHA256:raise AssertionError('exact release evidence successor ledger required')
    d=json.loads(raw)
    if d['base']!='c2aec5b3f48b2bf355019ffc09353e64b81706fb' or d['tree']!='5581ec271a94d3a23b7e617bb8af962a092216d4':raise AssertionError('exact merged predecessor required')
    from types import MappingProxyType
    def freeze(x):
        if isinstance(x,dict):return MappingProxyType({k:freeze(v)for k,v in x.items()})
        if isinstance(x,list):return tuple(freeze(v)for v in x)
        return x
    d=freeze(d);_LEDGER_CACHE=raw,d
    return d

def document_bytes(name,raw):
    raw = state_mana.preceding(name, raw)
    # Only the exact current successor is reversed here. Older document owners
    # retain their own complete pin/type/suffix checks for every other input.
    if type(name)is str and type(raw)is bytes:
        row=ledger()['replacements'].get(name)
        if row is not None and name.endswith('.md') and pin(raw)==row['new']:
            return preceding_bytes(name,raw)
    return raw

def preceding_bytes(name,raw):
    if type(name)is not str or type(raw)is not bytes:raise AssertionError('named exact bytes required')
    raw=checkout.preceding(name,raw)
    if name in DEPTH_TEMPLATES:
        # Reuse the finite inverse below, keeping the reviewed release ledger intact.
        data = DEPTH_LEDGER.read_bytes()
        if hashlib.sha256(data).hexdigest() != DEPTH_LEDGER_SHA256:
            raise AssertionError('exact template checkout-depth ledger required')
        row = json.loads(data)['replacements'][name]
    else:
        row=ledger()['replacements'].get(name)
    if row is None:return raw
    if pin(raw)==row['old'] or pin(raw)in row['ancestors']:return raw
    if pin(raw)!=row['new']:raise AssertionError('unrecognized release-evidence successor: '+name)
    e=row['edit'];a,b=e['start'],e['end']
    if hashlib.sha256(raw[a:b]).hexdigest()!=e['new_sha256']:raise AssertionError('exact release-evidence edit required')
    old=raw[:a]+e['old'].encode()+raw[b:]
    if pin(old)!=row['old']:raise AssertionError('exact release-evidence predecessor required')
    return old

def is_addition(path,root=ROOT):
    if state_mana.is_addition(path, root):
        return True
    name=path.relative_to(root).as_posix();d=ledger()
    if name not in d['additions'] and name!='tests/fixtures/release_evidence_v1/successors.json':return False
    if any(x.is_symlink()for x in(path,*path.parents))or not path.is_file()or path.stat().st_mode&0o111:raise AssertionError('ordinary release addition required')
    if name in d['additions'] and pin(checkout.preceding(name,path.read_bytes()))!=d['additions'][name]:raise AssertionError('exact release addition required')
    return True

_CACHE=None
def reviewed_native(*,replay=False):
    global _CACHE
    key=tuple(pin((ROOT/'src'/n).read_bytes())['sha256'] for n in ledger()['predecessor_sources'])
    if not replay and _CACHE is not None and _CACHE[0]==key:return _CACHE[1]
    with tempfile.TemporaryDirectory(prefix='market-reviewed-release-')as temporary:
        r=Path(temporary)
        for area in ('src','tests'):
            shutil.copytree(ROOT/area,r/area,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        for name in checkout.NAMES | checkout.recurring.NAMES | checkout.recurring.efficiency.FIXTURES:
            (r/name).write_bytes(checkout.preceding(name,(ROOT/name).read_bytes()))
        for name in ledger()['replacements']:
            if name.startswith(('src/','tests/')):
                (r/name).write_bytes(preceding_bytes(name,(ROOT/name).read_bytes()))
        env=dict(os.environ,PYTHONPATH=str(r/'src')+os.pathsep+str(r/'tests'))
        code='import json; from market.watchlist_store import implementation_files,implementation_identity; print(json.dumps([implementation_identity(),implementation_files()]))'
        result=subprocess.run(['python','-c',code],cwd=r,env=env,capture_output=True,text=True,timeout=30)
        if result.returncode:raise AssertionError(result.stderr)
        identity,files=json.loads(result.stdout)
        if identity!=ledger()['predecessor_implementation'] or len(files)!=12:raise AssertionError('exact reviewed V4 required')
        if replay:
            tests=['test_market_watchlist_pilot.PilotTests.'+n for n in ('test_complete_native_vertical_checkpoints_and_exact_readback',
                'test_budget_cap_refuses_before_send_and_unused_slots_stay_charged','test_ambiguous_post_reconciles_after_runner_restart_without_duplicate')]
            tests+=['test_market_watchlist_revision.BootstrapAndProposalTests.test_proposal_cli_consumes_owner_data_without_manual_internal_metadata']
            result=subprocess.run(['python','-m','unittest',*tests,'-v'],cwd=r,env=env,capture_output=True,text=True,timeout=180)
            if result.returncode:raise AssertionError(result.stderr)
            return result.stdout+result.stderr
        _CACHE=key,(identity,files)
        return _CACHE[1]

def implementation_identity():return reviewed_native()[0]
def implementation_files():return reviewed_native()[1]
