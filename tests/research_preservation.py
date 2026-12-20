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


def addition(path, root):
    name = path.relative_to(root).as_posix()
    if name not in FILES:
        return False
    if (not path.is_file() or any(x.is_symlink() for x in (path, *path.parents))
            or path.stat().st_mode & 0o111 or digest(path.read_bytes()) != ledger()['files'][name]):
        raise AssertionError('unverified research addition')
    return True
