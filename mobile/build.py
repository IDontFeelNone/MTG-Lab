"""Developer-only reproducible static build. Never include a local library or working files."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
VERSION = '0.27.7'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def package(out):
    # Use a clean Git archive, including canonical inventory bytes, never cwd data.
    def git(*args):
        return subprocess.check_output(['git', '-C', ROOT, *args])

    files = git('ls-tree','-r','--name-only','HEAD','src').decode().splitlines()
    files = [p for p in files if p.endswith('.py') or p.startswith('src/schemas/') and p.endswith('.json')]
    files.extend(['docs/design/rules-card-intelligence-v1/' + name
                  for name in ('identity-joins.json','source-bindings.json')])
    sys.path.insert(0, str(ROOT/'src'))
    from release_intelligence import evidence
    files.extend(evidence.PUBLIC)
    # Only public canonical identity, label and printed price. No Oracle,
    # source documents, private snapshots or acquisition files.
    from query.engine import CanonicalQueryEngine, normalize_name
    from collections import Counter
    db = CanonicalQueryEngine('magic',data_root=ROOT/'data',games_root=ROOT/'data/canonical/games')
    cards = list(db.entities(entity_type='card'))
    freq = Counter(normalize_name(c.canonical_values['name']) for c in cards)
    costs = {}
    for c in cards:
        values = c.canonical_values
        if (values.get('layout') == 'normal' and freq[normalize_name(values['name'])] == 1
                and evidence._prices(values.get('mana_cost'))):
            costs[c.canonical_identity] = [values['name'], values['mana_cost']]
    producers = {uid for uid,r in evidence.observations().items()
                 if r['fragment'].get('requires') == 'tap'}
    source, = [c for c in cards if c.canonical_identity in producers]
    costs.pop(source.canonical_identity, None)
    inventory = dict(source=source.canonical_values['name'], snapshot=db.snapshot().snapshot_id, cards=len(cards),
                     printings=len(db.entities(entity_type='printing')), costs=costs)
    from bridge import _prices
    _prices(dict(op='fund', kinds='WUBRG', pair=sorted(costs)[:2]),
            dict(changes=[],unavailable=[]), inventory)
    files.extend(['mobile/bridge.py','mobile/study_files.py','mobile/example_scope.py'])
    with ZipFile(out/'native.zip','w') as archive:
        archive.writestr(ZipInfo('mobile/prices.json'),json.dumps(inventory,sort_keys=True))
        for path in sorted(set(files)):
            data = git('show','HEAD:'+path)
            if digest(data) != evidence.PUBLIC.get(path, digest(data)):
                raise ValueError('Public observation mismatch')
            archive.writestr(ZipInfo(path),data,compress_type=ZIP_DEFLATED)


def build(runtime, out):
    if json.loads((runtime/'package.json').read_text())['version'] != VERSION:
        raise ValueError('Interpreter version')
    subprocess.run(['git','-C',ROOT,'diff','--exit-code','HEAD','--','mobile','src','data'],check=True)
    out.mkdir(parents=True, exist_ok=False)
    package(out)
    for name in ('pyodide.js','pyodide.asm.js','pyodide.asm.wasm','python_stdlib.zip',
                 'pyodide-lock.json'):
        shutil.copyfile(runtime/name, out/name)
    packages = json.loads((out/'pyodide-lock.json').read_text())['packages']
    requested = ['jsonschema', 'sqlite3', 'cryptography']
    seen = set()

    def add(name):
        name = name.replace("_","-").lower()
        if name in seen:
            return
        seen.add(name)
        meta = packages[name]
        file = meta['file_name']
        if file != Path(file).name:
            raise ValueError('Package path')
        url = f'https://cdn.jsdelivr.net/pyodide/v{VERSION}/full/{file}'
        with urllib.request.urlopen(url, timeout=60) as response:
            raw = response.read(64 << 20)
        if digest(raw) != meta['sha256']:
            raise ValueError('Interpreter package mismatch')
        (out/file).write_bytes(raw)
        for dep in meta['depends']:
            add(dep)

    for name in requested:
        add(name)
    for name in ('index.html','app.js','worker.js','vault.js','style.css','mark.svg',
                 'manifest.webmanifest','icon.png'):
        if name == 'icon.png':
            from icon import png
            (out/name).write_bytes(png())
        else:
            shutil.copyfile(HERE/name, out/name)
    for name in ('earlier.txt','later.txt','observations.json'):
        shutil.copyfile(HERE/'samples'/name, out/name)
    assets = {f.name:digest(f.read_bytes()) for f in sorted(out.iterdir())}
    table = json.dumps(assets, sort_keys=True)
    version = digest(table.encode()+(HERE/'sw.js').read_bytes())
    (out/'sw.js').write_text('const ASSETS = '+table+';\nconst VERSION = "'+version+'";\n'
                             +(HERE/'sw.js').read_text())
    print('Build',version,len(assets),sum(f.stat().st_size for f in out.iterdir()),'bytes')


if __name__ == '__main__':
    build(*map(Path,sys.argv[1:]))
