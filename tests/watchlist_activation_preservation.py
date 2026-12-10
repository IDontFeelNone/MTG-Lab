"""Finite test-only inverse edits; never imported by production verification."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
LEDGER=ROOT/'tests/fixtures/watchlist_activation_v1/successors.json'
LEDGER_SHA256='68bc6f92f0b9657fdbdc74dd3c70015fb32b2da70e3eb1ca9bad3d5adea6f90c'
BASE='fd16b516c5f10a7f595538d6116a5ef33487cda0'
TREE='3043f915163b26e0ae4d9ab03ad238ddfa9ba60f'


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def ledger():
    raw=LEDGER.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=LEDGER_SHA256:raise AssertionError('exact activation successor ledger required')
    d=json.loads(raw)
    if d['base']!=BASE or d['tree']!=TREE:raise AssertionError('exact activation predecessor required')
    return d


def preceding_bytes(name,raw):
    from release_evidence_preservation import preceding_bytes as release_previous
    raw=release_previous(name,raw)
    if type(name)is not str or type(raw)is not bytes:raise AssertionError('named exact activation bytes required')
    row=ledger()['replacements'].get(name)
    if row is None:return raw
    if pin(raw)==row['old'] or pin(raw) in row['ancestors']:return raw
    if pin(raw)!=row['new']:raise AssertionError('unrecognized activation successor')
    e=row['edit'];start,end=e['start'],e['end']
    if hashlib.sha256(raw[start:end]).hexdigest()!=e['new_sha256']:raise AssertionError('exact activation delta required')
    result=raw[:start]+e['old'].encode()+raw[end:]
    if pin(result)!=row['old']:raise AssertionError('exact activation predecessor bytes required')
    return result


def is_addition(path,root=ROOT):
    from release_evidence_preservation import is_addition as release_addition
    if release_addition(path,root):return True
    name=path.relative_to(root).as_posix();row=ledger()['additions'].get(name)
    if row is None:return False
    if any(p.is_symlink()for p in(path,*path.parents))or not path.is_file()or path.stat().st_mode&0o111 or pin(__import__('release_evidence_preservation').preceding_bytes(name,path.read_bytes()))!=row:
        raise AssertionError('exact ordinary activation addition required')
    return True


def predecessor_runtime(*,replay=False):
    """Execute the exact previous kernel in a fresh subprocess, without patches.

    Only public implementation source is copied. Eight independently pinned
    predecessor binding files are checked before running its native interfaces.
    Unchanged supporting code comes from the six preserved inventories.
    """
    with tempfile.TemporaryDirectory(prefix='watchlist-native-predecessor-')as temporary:
        root=Path(temporary);market=root/'market'
        shutil.copytree(ROOT/'src/market',market,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        for path in market.glob('*.py'):
            name='src/market/'+path.name
            if name in ledger()['additions']:path.unlink()
            else:path.write_bytes(preceding_bytes(name,path.read_bytes()))
        for name,expected in ledger()['predecessor_sources'].items():
            path=root/name
            if not name.startswith('market/'):
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes((ROOT/'src'/name).read_bytes())
            if pin(path.read_bytes())!=expected:raise AssertionError('exact native predecessor source required')
        env=dict(os.environ,PYTHONPATH=os.pathsep.join((str(root),str(ROOT/'src'),str(ROOT/'tests'))))
        if replay:
            command=['python','-m','unittest','test_market_watchlist','test_market_watchlist_run','-v']
        else:
            command=['python','-c','from market.watchlist_store import implementation_identity; print(implementation_identity())']
        p=subprocess.run(command,cwd=ROOT,env=env,capture_output=True,text=True,timeout=180)
        if p.returncode:raise AssertionError('native predecessor execution failed: '+p.stderr)
        return (p.stdout+p.stderr).strip()
