"""Test-only inverse for the finite successor to merged PR #275."""
import hashlib
import json
from pathlib import Path
import planning_preservation as planning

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
    raw = planning.preceding(name, raw)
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
    if planning.is_addition(path, root):
        return True
    name = path.relative_to(root).as_posix()
    if name not in ADDITIONS:
        return False
    if pin(ordinary_bytes(path)) != current_additions()[name]:
        raise AssertionError('exact procedure addition required')
    return True


# Finite test-only replacement. Keep the original ledger and unseen seal intact.
_CORRECTION = {
    'docs/MECHANICAL_PROCEDURES_V1.md': dict(
        bytes=17239, sha256='8cfba468f450417cd201faff320b8d67f4d4252e96b592929354bf5742361979'),
    'src/card_intelligence/procedures/allocation.py': dict(
        bytes=11045, sha256='006e7e9fac0a11d29705f2d896bcc394eb00d94be8bffa4714c4a312970f9714'),
}


def current_additions():
    return ledger()['additions'] | _CORRECTION


def original_identity():
    from card_intelligence.mana_qualification import reports as predecessor
    original = ledger()
    files = predecessor.dependency_inventory() | {
        name.removeprefix('src/'): row['sha256']
        for name, row in (original['dependencies'] | original['additions']).items()
        if name.startswith('src/')}
    material = dict(domain='mechanical-procedure-implementation-v1', content=dict(files=files))
    raw = json.dumps(material, sort_keys=True, separators=(',', ':')).encode()
    return 'sha256:' + hashlib.sha256(raw).hexdigest()
