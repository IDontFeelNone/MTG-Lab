"""Test-only inverse for the fresh discovery workflow and fixture transport."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT/'tests/fixtures/fresh_discovery_v1/successors.json'
SHA256 = 'df5ac0cdc487d1ca377d9415d2a942e99b6352f94f1b162a847a2e3b912ac585'
FIXTURES = frozenset({'tests/market_production_fixture.py', 'tests/market_checkout_transport.py'})
NAMES = FIXTURES | {'.github/workflows/python-validation.yml',
                    'tests/query_attachment_performance_preservation.py',
                    'tests/test_candidate_mana_preservation.py'}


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
