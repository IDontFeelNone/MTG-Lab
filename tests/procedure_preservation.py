"""Test-only inverse for the finite successor to merged PR #275."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'tests/fixtures/mechanical_procedures_v1/successors.json'
SHA256 = '74c8dfde9ba09701bff872fe95049578a8e098102dce0592746785cf4196c0ce'
BASE = '981bd44b3f84e8d4bc27c6891e0c92dff45cede4'
TREE = '2cfc959fd6858651fd603b6a54b219d97a9fe45c'
PREFIX = frozenset({'PROJECT_INVENTORY.md', 'docs/PROJECT_STATUS.md', 'docs/ROADMAP.md',
                    'docs/HANDOFF.md'})
SUFFIX = frozenset({'docs/MECHANICAL_CARD_INTELLIGENCE.md'})
ADDITIONS = frozenset({
    'docs/MECHANICAL_PROCEDURES_V1.md', 'docs/MECHANICAL_COVERAGE_V1.md',
    *('src/card_intelligence/procedures/' + module + '.py'
      for module in ('__init__', '__main__', 'reports', 'sequence', 'costs', 'allocation',
                     'population', 'coverage', 'fictional')),
})
# These existing dependencies become part of the new implementation identity.
# They are never treated as additions to a historical checkout.
DEPENDENCIES = frozenset({
    'src/gameplay_rules/costs.py', 'src/gameplay_rules/engine.py', 'src/gameplay_rules/session.py',
    'src/probability/__init__.py', 'src/probability/draw_access.py', 'src/probability/resource_assignment.py',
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
        raise AssertionError('exact procedure successor ledger required')
    data = json.loads(raw)
    if (data['base'] != BASE or data['tree'] != TREE
            or set(data['documents']) != PREFIX | SUFFIX
            or set(data['dependencies']) != DEPENDENCIES
            or set(data['additions']) != ADDITIONS):
        raise AssertionError('exact procedure predecessor and scope required')
    return data


def preceding(name, raw):
    """Reverse only exact new document bytes. Older guards check all other inputs."""
    if type(name) is str and name in PREFIX | SUFFIX and type(raw) is bytes:
        row = ledger()['documents'][name]
        if pin(raw) == row['new']:
            length = row['old']['bytes']
            old = raw[-length:] if name in PREFIX else raw[:length]
            if pin(old) != row['old']:
                raise AssertionError('exact qualification predecessor document required')
            return old
    return raw


def is_addition(path, root=ROOT):
    name = path.relative_to(root).as_posix()
    if name not in ADDITIONS:
        return False
    if pin(ordinary_bytes(path)) != ledger()['additions'][name]:
        raise AssertionError('exact procedure addition required')
    return True
