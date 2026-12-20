"""Check safe published seals and rerun the original mechanical panels."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from private_research import cohorts, lands, routes

root = Path(__file__).resolve().parent
old = root / 'original'
orchard = root / 'orchard'
candidate = '5dbc6d4a7ced5490cf6b7ec1544882e66eea1d39'
assert __debug__
for name in ('cohorts', 'owner', 'routes'):
    source = Path(f'src/private_research/{name}.py')
    assert source.read_bytes() == subprocess.check_output(['git', 'show', f'{candidate}:{source}'])
print('route adapter', routes._ORIGINAL)
print('cohort (installed dependencies)', cohorts.implementation())
print('land adapter', lands.implementation_identity())


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def check(manifest, omit=()):
    for line in manifest.read_text().splitlines():
        digest, filename = line.split()
        if filename not in omit:
            assert sha(manifest.parent/filename) == digest, filename


assert sha(old/'SHA256SUMS') == '5099496ba7a0b3754b6d55e9d39d972b6b4d1eadb0857980d31b3c9dde336a78'
check(old/'SHA256SUMS', ('challenge.md',))  # historical raw marker names withheld
check(orchard/'SHA256SUMS')
check(orchard/'translation.sha256')
check(root/'SEAL')
with tempfile.TemporaryDirectory() as temp:
    subprocess.run([sys.executable, old/'oracle.py'], cwd=temp, check=True)
    assert (Path(temp)/'expected.json').read_bytes() == (old/'expected.json').read_bytes()
    assert subprocess.check_output([sys.executable, root/'reference.py']) == (root/'expected.json').read_bytes()
    for file in ('evaluate.py', 'expected.md', 'challenge.json', 'SHA256SUMS'):
        shutil.copyfile(orchard/file, Path(temp)/file)
    output = subprocess.check_output([sys.executable, Path(temp)/'evaluate.py'], text=True)
    assert output.count(' PASS') == 12 and 'DISCREPANCY' not in output
    print(output)
os.environ['b'] = str(old)
sys.path.insert(0, str(old))
import probe
print('delayed', probe.delayed())
for extra in (False, True):
    for flip in (False, True):
        print('late', extra, flip, probe.late(extra, flip))
late = [probe.late(True, False, b) for b in (45, 46, 47)]
assert [row[0] for row in late] == [False, False, True]
assert 'west' not in late[0][1] and late[1][1]['west'] == late[1][1][':joint'] == 9
print('partial', late)
subprocess.run([sys.executable, old/'options-differential.py'], check=True)
