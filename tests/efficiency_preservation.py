"""Test-only inverse for the fresh discovery workflow and fixture transport."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT/'tests/fixtures/fresh_discovery_v1/successors.json'
SHA256 = '81f3ef1d4fddf2d7ec0e2919cd3ccc7cdc7a6be4c91fc7f4abe42e2e075457e8'
FIXTURES = frozenset({'tests/market_production_fixture.py', 'tests/market_checkout_transport.py'})
NAMES = FIXTURES | {'.github/workflows/python-validation.yml',
                    'tests/query_attachment_performance_preservation.py'}


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def ledger():
    raw = LEDGER.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise AssertionError('exact fresh discovery successor ledger required')
    return json.loads(raw)


def preceding(name, raw):
    if name not in NAMES:
        return raw
    if type(raw) is not bytes:
        raise AssertionError('exact named validation bytes required')
    row = ledger()['replacements'][name]
    actual = pin(raw)
    if actual == row['old'] or actual in row['ancestors']:
        return raw
    if actual != row['new']:
        raise AssertionError('unknown fresh discovery successor: ' + name)
    for start, end, old in reversed(row['edits']):
        raw = raw[:start] + old.encode() + raw[end:]
    if pin(raw) != row['old']:
        raise AssertionError('exact reviewed validation predecessor required')
    return raw
