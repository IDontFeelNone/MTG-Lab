"""Test-only inverse for the finite successor to the merged state-mana runtime."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'tests/fixtures/mana_qualification_v1/successors.json'
SHA256 = '8460b65caf41932826f5ab23cb28a0ee8b90f52cf6fe14bdf8c60e8ee0714d7b'
PREFIX = frozenset({'PROJECT_INVENTORY.md', 'docs/PROJECT_STATUS.md', 'docs/ROADMAP.md',
                    'docs/HANDOFF.md'})
SUFFIX = frozenset({'docs/MECHANICAL_CARD_INTELLIGENCE.md'})
ADDITIONS = frozenset({
    'docs/MANA_QUALIFICATION_V1.md',
    *('src/card_intelligence/mana_qualification/' + module + '.py'
      for module in ('__init__', '__main__', 'evaluation', 'model', 'recognition', 'reports', 'rules', 'symbols')),
})


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def ledger():
    return _verified(LEDGER.read_bytes())


def _verified(raw):
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise AssertionError('exact qualification successor ledger required')
    data = json.loads(raw)
    if (data['base'] != '784ccd0493d9066bca01f4f4e1722525688d9dce'
            or data['tree'] != '78cd2cecdacdf6ab53d2b8e9d27a71b03733c1f7'
            or set(data['documents']) != PREFIX | SUFFIX
            or set(data['additions']) != ADDITIONS):
        raise AssertionError('exact qualification predecessor and scope required')
    return data


def preceding(name, raw):
    """Reverse only exact new document bytes before applying all older guards."""
    if type(name) is str and name in PREFIX | SUFFIX and type(raw) is bytes:
        row = ledger()['documents'][name]
        if pin(raw) == row['new']:
            length = row['old']['bytes']
            old = raw[-length:] if name in PREFIX else raw[:length]
            if pin(old) != row['old']:
                raise AssertionError('exact predecessor document required')
            return old
    return raw


def is_addition(path, root=ROOT):
    name = path.relative_to(root).as_posix()
    if name not in ADDITIONS:
        return False
    if (any(p.is_symlink() for p in (path, *path.parents)) or not path.is_file()
            or path.stat().st_mode & 0o111 or pin(path.read_bytes()) != ledger()['additions'][name]):
        raise AssertionError('exact ordinary qualification addition required')
    return True
