"""Test-only inverse for the finite successor to the merged state-mana runtime."""
import hashlib
import json
from pathlib import Path
import procedure_preservation as procedure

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


# PM-275-001 replaces exactly these two additions. The sealed original
# ledger remains the source for historical replay and every other pin.
_CORRECTION = {
    'src/card_intelligence/mana_qualification/evaluation.py': dict(
        bytes=8653, sha256='8cb022fb21cd4578a5b00ef88f3739ac1f664777e3959bfe774381ca0190113d'),
    'docs/MANA_QUALIFICATION_V1.md': dict(
        bytes=13191, sha256='d5ca84e5ef942070f2510aba98d19fdaa95580d65f111e2d458362408eef1d88'),
}


def current_additions():
    return ledger()['additions'] | _CORRECTION


def preceding(name, raw):
    """Reverse only exact new document bytes before applying all older guards."""
    raw = procedure.preceding(name, raw)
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
    if procedure.is_addition(path, root):
        return True
    name = path.relative_to(root).as_posix()
    if name not in ADDITIONS:
        return False
    if (any(p.is_symlink() for p in (path, *path.parents)) or not path.is_file()
            or path.stat().st_mode & 0o111 or pin(path.read_bytes()) != current_additions()[name]):
        raise AssertionError('exact ordinary qualification addition required')
    return True
