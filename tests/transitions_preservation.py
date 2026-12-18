"""Test-only inverse for the finite transitions successor to merged PR #277."""
import hashlib
import json
from pathlib import Path
import families_preservation as families

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'tests/fixtures/mechanical_transitions_v1/successors.json'
SHA256 = '9b37594cdedd41232b23ff4dd5c345f6abe4a4ad110867dd7381e7e36cbd42dc'
BASE = '77e1d4a5f8e491370a76340d1166403aea5b0bb5'
TREE = 'd309489b87739d13de8d6ac23778a5d115ecff6d'
PREFIX = frozenset({'PROJECT_INVENTORY.md', 'docs/PROJECT_STATUS.md', 'docs/ROADMAP.md',
                    'docs/HANDOFF.md'})
ADDITIONS = frozenset({
    'docs/MECHANICAL_TRANSITIONS_V1.md',
    'src/card_intelligence/transitions/__init__.py',
    'src/card_intelligence/transitions/__main__.py',
    'src/card_intelligence/transitions/engine.py',
    'src/card_intelligence/transitions/payment.py',
    'src/card_intelligence/transitions/reports.py',
    'src/card_intelligence/transitions/schema.py',
    'src/card_intelligence/transitions/search.py',
    'src/card_intelligence/transitions/state.py',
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
        raise AssertionError('exact transitions successor ledger required')
    data = json.loads(raw)
    if (data['base'] != BASE or data['tree'] != TREE
            or set(data['documents']) != PREFIX or set(data['additions']) != ADDITIONS):
        raise AssertionError('exact transitions predecessor and scope required')
    return data


def isolation_additions():
    """Only the two revised modules may differ from the first PR 278 seal."""
    original = ledger()['additions']
    raw = ordinary_bytes(LEDGER.with_name('isolation.json'))
    if hashlib.sha256(raw).hexdigest() != '1390856462aca1328d650d364ef4837dd9137fb295746875632f352829c24b20':
        raise AssertionError('exact alternative isolation ledger required')
    delta = json.loads(raw)['changes']
    if set(delta) != {'src/card_intelligence/transitions/engine.py',
                      'src/card_intelligence/transitions/state.py'}:
        raise AssertionError('unexpected correction scope')
    for name, row in delta.items():
        if row['old'] != original[name]:
            raise AssertionError('original transition binding required')
    current = original | {name: row['new'] for name, row in delta.items()}
    # Preserve the first isolation freeze as the exact input to the
    # independent challenge's diagnostic correction.
    state = 'src/card_intelligence/transitions/state.py'
    if current[state] != {'bytes': 12465, 'sha256': '0366d382590d0a2463e5950c6825c44b970402c3f92cea7c4a4ca136b9f603ee'}:
        raise AssertionError('original isolation binding required')
    current[state] = {'bytes': 12988, 'sha256': '047b7dc57852fd8363b1813114d506e1ab14998186fccfecb9666717c7121317'}
    return current


def current_additions():
    """Bind the simultaneous event successor to the reviewed isolation freeze."""
    current = isolation_additions()
    raw = ordinary_bytes(LEDGER.with_name('order.json'))
    if hashlib.sha256(raw).hexdigest() != 'a34a4340c5ed8234b611dc4b8dba571f4265f0bffd041037b35783b26964e25b':
        raise AssertionError('exact ordering successor required')
    delta = json.loads(raw)['changes']
    if set(delta) != {'docs/MECHANICAL_TRANSITIONS_V1.md',
                      'src/card_intelligence/transitions/engine.py',
                      'src/card_intelligence/transitions/payment.py',
                      'src/card_intelligence/transitions/state.py'}:
        raise AssertionError('unexpected ordering scope')
    for name, row in delta.items():
        if row['old'] != current[name]:
            raise AssertionError('reviewed isolation binding required')
        current[name] = row['new']
    return current


def preceding(name, raw):
    """Undo only the sealed prefix on the exact new document. Earlier guards check older inputs."""
    raw = families.preceding(name, raw)
    if type(name) is str and name in PREFIX and type(raw) is bytes:
        row = ledger()['documents'][name]
        if pin(raw) == row['new']:
            old = raw[-row['old']['bytes']:]
            if len(old) >= len(raw) or pin(old) != row['old']:
                raise AssertionError('exact planning predecessor document required')
            return old
    return raw


def is_addition(path, root=ROOT):
    if families.is_addition(path, root):
        return True
    name = path.relative_to(root).as_posix()
    if name not in ADDITIONS:
        return False
    if pin(ordinary_bytes(path)) != current_additions()[name]:
        raise AssertionError('exact transitions addition required')
    return True
