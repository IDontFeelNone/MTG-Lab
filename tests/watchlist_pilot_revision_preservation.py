"""Exact reviewed pilot runtime reconstruction for tests only, never production."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
PATH=ROOT/'tests/fixtures/watchlist_activation_v1/reviewed_0e9_runtime.json'
SHA256='42733467395d822748e0d39eca81f2b5b33a9d07203bf5d9ca1fe49fd05facf0'


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def reviewed_runtime():
    raw=PATH.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SHA256:raise AssertionError('exact reviewed runtime ledger required')
    d=json.loads(raw)
    if d['base']!='0e9f67ba5c0252da561ccfae0bfc2d3341aa0b6d' or d['tree']!='4d451be62d3ec77292f08af980dcfa528dbac3cf':
        raise AssertionError('exact reviewed checkpoint required')
    with tempfile.TemporaryDirectory(prefix='watchlist-reviewed-runtime-')as temporary:
        root=Path(temporary)
        for name,row in d['files'].items():
            from release_evidence_preservation import preceding_bytes
            raw=preceding_bytes(name,(ROOT/name).read_bytes())
            if pin(raw)!=row['new']:raise AssertionError('exact successor bytes required')
            if 'edit'in row:
                e=row['edit'];start,end=e['start'],e['end']
                if hashlib.sha256(raw[start:end]).hexdigest()!=e['new_sha256']:raise AssertionError('exact delta required')
                raw=raw[:start]+e['old'].encode()+raw[end:]
            if pin(raw)!=row['old']:raise AssertionError('exact reviewed source required')
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
        env=dict(os.environ,PYTHONPATH=os.pathsep.join((str(root/'src'),str(root/'tests'))))
        command=['python','-c','from market.watchlist_store import implementation_identity; print(implementation_identity())']
        identity=subprocess.run(command,cwd=root,env=env,capture_output=True,text=True,timeout=30)
        if identity.returncode or identity.stdout.strip()!=d['implementation']:raise AssertionError('reviewed native identity mismatch')
        tests=['test_market_watchlist_pilot.PilotTests.'+n for n in(
            'test_complete_native_vertical_checkpoints_and_exact_readback',
            'test_budget_cap_refuses_before_send_and_unused_slots_stay_charged',
            'test_ambiguous_post_reconciles_after_runner_restart_without_duplicate')]
        p=subprocess.run(['python','-m','unittest',*tests,'-v'],cwd=root,env=env,capture_output=True,text=True,timeout=180)
        if p.returncode:raise AssertionError('reviewed native replay failed: '+p.stderr)
        return d['implementation'],p.stdout+p.stderr
