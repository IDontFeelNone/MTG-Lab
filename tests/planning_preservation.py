"""Test-only inverse for the finite planning successor to merged PR #276."""
import hashlib
import json
from pathlib import Path
import transitions_preservation as transitions

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'tests/fixtures/mechanical_planning_v1/successors.json'
SHA256 = '289ae576eb5792652164d2f952b0818d85bb8199eee3dd7c4a6c5548b0b6e38c'
BASE = 'ac6b25446fb4cc1a3877b23b93b90dfc50669846'
TREE = 'cfc04e22172f75b869f0265d76ce2b2603ac093c'
PREFIX = frozenset({'PROJECT_INVENTORY.md', 'docs/PROJECT_STATUS.md', 'docs/ROADMAP.md',
                    'docs/HANDOFF.md'})
ADDITIONS = frozenset({
    'docs/MECHANICAL_PLANNING_V1.md',
    'src/card_intelligence/planning/__init__.py',
    'src/card_intelligence/planning/__main__.py',
    'src/card_intelligence/planning/counterfactual.py',
    'src/card_intelligence/planning/domain.py',
    'src/card_intelligence/planning/fictional.py',
    'src/card_intelligence/planning/funding.py',
    'src/card_intelligence/planning/projection.py',
    'src/card_intelligence/planning/reports.py',
    'src/card_intelligence/planning/search.py',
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
        raise AssertionError('exact planning successor ledger required')
    data = json.loads(raw)
    if (data['base'] != BASE or data['tree'] != TREE
            or set(data['documents']) != PREFIX or set(data['additions']) != ADDITIONS):
        raise AssertionError('exact planning predecessor and scope required')
    return data


def preceding(name, raw):
    """Undo only the sealed prefix on the exact new document. Earlier guards check older inputs."""
    raw = transitions.preceding(name, raw)
    if type(name) is str and name in PREFIX and type(raw) is bytes:
        row = ledger()['documents'][name]
        if pin(raw) == row['new']:
            old = raw[-row['old']['bytes']:]
            if len(old) >= len(raw) or pin(old) != row['old']:
                raise AssertionError('exact procedure predecessor document required')
            return old
    return raw


def is_addition(path, root=ROOT):
    if transitions.is_addition(path, root):
        return True
    name = path.relative_to(root).as_posix()
    if name not in ADDITIONS:
        return False
    if pin(ordinary_bytes(path)) != ledger()['additions'][name]:
        raise AssertionError('exact planning addition required')
    return True
