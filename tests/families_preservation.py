"""Test-only inverse for the finite plan-family successor to merged PR #278."""
import hashlib
import json
from pathlib import Path
import capacity_preservation as capacity

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'tests/fixtures/mechanical_families_v1/successors.json'
SHA256 = '20657b3c0b745271ebdae160d47f98e34e701ca71a15cea544d1e3344362f45c'
BASE = 'c803ae8fc4901cd9e719a7dce8225a76edf39b49'
TREE = 'd2bfdaadcb2b81c87c81bcfa486dcdc809fad0c2'
PREFIX = frozenset({'PROJECT_INVENTORY.md', 'docs/PROJECT_STATUS.md', 'docs/ROADMAP.md',
                    'docs/HANDOFF.md'})
ADDITIONS = frozenset({
    'docs/MECHANICAL_FAMILIES_V1.md',
    'src/card_intelligence/families/__init__.py',
    'src/card_intelligence/families/__main__.py',
    'src/card_intelligence/families/domain.py',
    'src/card_intelligence/families/graph.py',
    'src/card_intelligence/families/reports.py',
    'src/card_intelligence/families/analysis.py',
})


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def ordinary_bytes(path):
    if (any(p.is_symlink() for p in (path, *path.parents)) or not path.is_file()
            or path.stat().st_mode & 0o111):
        raise AssertionError('ordinary non-executable file required')
    return path.read_bytes()


def ledger():
    return _verified(ordinary_bytes(LEDGER))


def _verified(raw):
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise AssertionError('exact plan-family successor ledger required')
    data = json.loads(raw)
    if (data['base'] != BASE or data['tree'] != TREE
            or set(data['documents']) != PREFIX or set(data['additions']) != ADDITIONS):
        raise AssertionError('exact transitions predecessor and scope required')
    return data


def preceding(name, raw):
    """Undo only the sealed prefix. Earlier guards retain their own input checks."""
    raw = capacity.preceding(name, raw)
    if type(name) is str and name in PREFIX and type(raw) is bytes:
        row = ledger()['documents'][name]
        if pin(raw) == row['new']:
            old = raw[-row['old']['bytes']:]
            if len(old) >= len(raw) or pin(old) != row['old']:
                raise AssertionError('exact transitions predecessor document required')
            return old
    return raw


def is_addition(path, root=ROOT):
    if capacity.is_addition(path, root):
        return True
    name = path.relative_to(root).as_posix()
    if name not in ADDITIONS:
        return False
    if pin(ordinary_bytes(path)) != ledger()['additions'][name]:
        raise AssertionError('exact plan-family addition required')
    return True
