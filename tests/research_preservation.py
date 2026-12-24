"""Test-only finite inverse of the authorized V3 dependency succession."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'tests/fixtures/private_research_v1/successors.json'
PIN = 'e21d765a9df52af09f26c9101d1aff2778a7e821afc426b5fae5a025dfcf54ee'
BASE = '864835389b1c07621098e57913e5e2b9485c787d'
TREE = '9533ecfc80f3501af5401fda5e6f3b0a222dd70a'
FILES = {'src/private_research/' + name + '.py' for name in (
    '__init__', 'owner', 'owner_page', 'cohorts', 'scope', 'scope_structure', 'isolation',
    'lands', 'lands_data', 'options', 'procedure', 'routes')}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def ledger():
    raw = LEDGER.read_bytes()
    if digest(raw) != PIN:
        raise AssertionError('historical succession changed')
    data = json.loads(raw)
    if (data['commit'], data['tree'], set(data['files'])) != (BASE, TREE, FILES):
        raise AssertionError('unexpected successor inventory')
    return data


def prior(name, raw):
    if name == 'requirements.txt' and type(raw) is bytes:
        row = ledger()['dependency']
        if digest(raw) == row['new']:
            old = raw.removesuffix(b'webauthn==2.8.0\n')
            if digest(old) != row['old']:
                raise AssertionError('predecessor dependency drift')
            return old
    return raw


# Keep the exact first-draft ledger and predecessor recovery intact. Only
# these three additions have successor bytes on the corrected draft.
CORRECTIONS = {
    'src/private_research/routes.py': 'f1cb651ef0fcfe43fe8b5f99d5f34e5c310abbbf610e825c29343fcbebf45262',
    'src/private_research/cohorts.py': '9610a65f73c2974523fc2621e80988d7cb3b9afb110e8f9aefb971418c593592',
    'src/private_research/owner.py': '4f98fd9fbe497a01e7041e86b637106f00c0cfa05f0ad235aa4e29b583105b21',
}


def addition(path, root):
    import knowledge_preservation
    if knowledge_preservation.addition(path, root):
        return True
    name = path.relative_to(root).as_posix()
    if name not in FILES:
        return False
    baseline = ledger()['files'][name]
    if (not path.is_file() or any(x.is_symlink() for x in (path, *path.parents))
            or path.stat().st_mode & 0o111 or digest(path.read_bytes()) != CORRECTIONS.get(name, baseline)):
        raise AssertionError('unverified research addition')
    return True
