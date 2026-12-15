"""Test-only finite inverse from state mana V1 to the merged PR #273 inputs."""
import hashlib
import json
from pathlib import Path
import qualification_preservation as qualification

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'tests/fixtures/state_mana_v1/successors.json'
SHA256 = 'f8a246424a1f2449ec53c92513c6814241908ce8f03c84ef7d078c628566860e'
PREFIX = frozenset({'PROJECT_INVENTORY.md', 'docs/PROJECT_STATUS.md', 'docs/ROADMAP.md',
                    'docs/HANDOFF.md'})
SUFFIX = frozenset({'VISION.md', 'docs/MECHANICAL_CARD_INTELLIGENCE.md'})
ADDITIONS = frozenset({
    'docs/STATE_DEPENDENT_MANA_V1.md',
    *('src/card_intelligence/state_mana/' + module + '.py'
      for module in ('__init__', '__main__', 'evaluation', 'model', 'recognition', 'reports', 'rules')),
})


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def ledger():
    return _verified(LEDGER.read_bytes())


def _verified(raw):
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise AssertionError('exact state mana successor ledger required')
    data = json.loads(raw)
    if (data['base'] != '31ec1cd3af31aa7523f7babdf74dd5d21bac318c'
            or data['tree'] != 'cec8870755ebbbad73af6c77f4be8db569e802f7'
            or set(data['documents']) != PREFIX | SUFFIX
            or set(data['additions']) != ADDITIONS):
        raise AssertionError('exact state mana predecessor and scope required')
    return data


def preceding(name, raw):
    """Reverse only exact successor bytes. Older guards verify all other inputs."""
    raw = qualification.preceding(name, raw)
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
    if qualification.is_addition(path, root):
        return True
    name = path.relative_to(root).as_posix()
    if name not in ADDITIONS:
        return False
    if (any(p.is_symlink() for p in (path, *path.parents)) or not path.is_file()
            or path.stat().st_mode & 0o111 or pin(path.read_bytes()) != ledger()['additions'][name]):
        raise AssertionError('exact ordinary state mana addition required')
    return True
