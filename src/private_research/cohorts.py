"""Standing, ordered authorization over disjoint whole groups in one derivative.

Only isolated root capabilities and authored fixtures are usable. The independent
owner store's compare-and-set pin is the cumulative commit, never a directory
listing, snapshot publication, client approval flag or caller-supplied count.
"""
from __future__ import annotations

from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import fcntl
import importlib.metadata
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import tempfile

from canonical_import import mtgjson_factual
from canonical_import.mtgjson_factual import (
    FactualAssessment, FactualAdmissionError, current_query, file_hash, identity,
    prepare_cohort, private_root, require, stable, write_once,
)
from production_evidence.automatic_updates import IsolatedAdmissionTestBoundary
from query import CanonicalQueryEngine
from query.engine import QuerySnapshot
from repository.factual_snapshot import (
    _bindings, _sync_parent, admit_factual_cohort, reopen_factual_snapshot,
    verify_factual_snapshot,
)
from .owner import OwnerGate
from .scope import require_facts

MAX_BATCHES = 8
MAX_CENSUS = 50_000
MAX_ENTRIES = 16384
# Keep room for the V1 writer (256 files, two directories per Card/Printing
# pair plus fixed scaffolding), index, staging and interruption bookkeeping.
CHILD_RESERVE = 512
_SEAL = object()


def implementation():
    """Conservative public source/schema closure, never an operator input tree."""
    src = Path(__file__).resolve().parents[1]
    paths = [*src.rglob('*.py'), *(src / 'schemas').rglob('*.json'),
             src.parent / 'requirements.txt']
    require(len(paths) <= 4096 and all(p.is_file() and not p.is_symlink()
            and p.stat().st_size <= 2*1024**2 for p in paths),
            'unsupported runtime inventory')
    return identity(dict(files={str(p.relative_to(src.parent)): file_hash(p) for p in paths},
                         packages={n: importlib.metadata.version(n)
                                   for n in ('webauthn', 'cryptography', 'cbor2', 'pyOpenSSL',
                                             'pyasn1', 'pyasn1-modules', 'jsonschema')}))


_LOADED = implementation()


def _guard(root):
    # A trusted owner-only, single-writer Linux host is required. Reject aliasing
    # before existing readers open a snapshot, operator record or database.
    root = private_root(root)
    require(root.stat().st_uid == os.geteuid(), 'owner-controlled root required')
    for i, path in enumerate(root.rglob('*')):
        info = path.lstat()
        require(i < MAX_ENTRIES and info.st_uid == os.geteuid() and
                (stat.S_ISDIR(info.st_mode) or
                 (stat.S_ISREG(info.st_mode) and info.st_nlink == 1)),
                'unsafe private inventory')
        if path.parent == root or path.relative_to(root).parts[0] == 'snapshots':
            require(not info.st_mode & 0o077, 'private mode required')
    return root


def _read_index(path):
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 16384
                and info.st_uid == os.geteuid() and not info.st_mode & 0o077,
                'recover independent cumulative index', 'RECOVERY_REQUIRED')
        raw = os.read(fd, 16385)
        require(len(raw) == info.st_size, 'index changed')
        return raw
    finally:
        os.close(fd)


def _verify(assessment, expected_id):
    require(type(assessment) is FactualAssessment and assessment._seal is mtgjson_factual._SEAL,
            'live assessment required', 'UNTRUSTED_INPUT')
    report = assessment.report
    require(report['assessment_id'] == expected_id and report['population'] <= MAX_CENSUS,
            'untrusted or oversized assessment')
    require_facts(assessment._profile, report['source']['profile_id'])
    require(identity({k:v for k,v in report.items() if k != 'assessment_id'}) == expected_id,
            'assessment substitution')
    require(implementation() == _LOADED, 'restart after implementation change')
    _guard(assessment._publication)
    root = _guard(assessment.root)
    require(not any(x in str(root) for x in ('?', '#', '%'))
            and {p.name for p in root.iterdir()} == {'index.sqlite3', 'assessment.json',
                                                     'card-eligibility.jsonl', 'printing-eligibility.jsonl'},
            'ambiguous assessment input')
    for name in ('card-eligibility.jsonl', 'printing-eligibility.jsonl'):
        require(file_hash(root / name) == report['artifacts'][name]['sha256'],
                'eligibility evidence changed')
    assessment.verify()
    return report


@dataclass(frozen=True, repr=False)
class Schedule:
    _assessment: FactualAssessment
    _temporary: tempfile.TemporaryDirectory
    _scope: str
    _groups: tuple[tuple[str, ...], ...]
    _seal: object
    _predecessors: tuple = ()  # independently retained (grant, last pin, expiry) triples
    _prior: tuple = ()  # derived (pin, manifest, snapshot), freshly reconstructed under lock
    _genesis: bytes = b''

    @property
    def scope(self):
        return json.loads(self._scope)


def _groups(assessment, size):
    """Use the verified census. Resolve *all* conflicts before splitting batches."""
    base = current_query(assessment._query).snapshot()
    existing = {entity.canonical_identity for entity in base.entities}
    printing_ids = {}
    with closing(sqlite3.connect((assessment.root / 'index.sqlite3').as_uri()
                                 + '?mode=ro', uri=True)) as db:
        for ck, pid in db.execute('SELECT ck,id FROM printings ORDER BY pk'):
            printing_ids.setdefault(ck, []).append(pid)
        cards = db.execute('SELECT ck,id,reasons FROM cards ORDER BY ck').fetchall()
    counts = Counter(pid for values in printing_ids.values() for pid in values)
    counts.update(cid for _, cid, _ in cards)
    held = Counter()
    ready = []
    for ck, cid, reasons in cards:
        ids = printing_ids.get(ck, [])
        problems = json.loads(reasons)
        if not ids or len(ids) > size:
            problems.append('WHOLE_GROUP_OUTSIDE_BATCH')
        if any(k in existing for k in [cid, *ids]):
            problems.append('BASE_ENTITY_REQUIRES_UPDATE_REVIEW')
        if any(counts[k] > 1 for k in [cid, *ids]):
            problems.append('CROSS_GROUP_IDENTITY_COLLISION')
        if problems:
            held.update(set(problems))
            held['held_groups'] += 1
            held['held_printings'] += len(ids)
        else:
            ready.append((cid, len(ids)))
    return ready, dict(held)


def plan(assessment, temporary_operator, *, expected_assessment_id, expires, batch_size=25,
         predecessors=(), gate=None):
    """Compile exact consecutive manifests. No admission or owner decision."""
    require(type(batch_size) is int and 1 <= batch_size <= 25 and type(expires) is int,
            'invalid standing envelope')
    report = _verify(assessment, expected_assessment_id)
    operator = IsolatedAdmissionTestBoundary(temporary_operator)
    root = _guard(operator.root)
    ready, held = _groups(assessment, batch_size)
    # A grant boundary is not a caller-selected offset. Replay the same
    # packing algorithm from the beginning, including manifest-size splits.
    require(type(predecessors) is tuple and len(predecessors) < 64 and
            (not predecessors or type(gate) is OwnerGate), 'invalid grant chain')
    prior, genesis = [], b''
    for i, link in enumerate(predecessors):
        require(type(link) is tuple and len(link) == 3 and type(link[0]) is str
                and re.fullmatch('[0-9a-f]{64}', link[0]) and type(link[1]) is str
                and re.fullmatch('sha256:[0-9a-f]{64}', link[1])
                and type(link[2]) is int and 0 < link[2] < 2**53, 'invalid link')
        grant, head, until = link
        previous = _pack(assessment, temporary_operator, report, root, ready, held,
                         batch_size, until, predecessors[:i], tuple(prior), genesis)
        gate.completed(grant, previous.scope, head)
        if not i:
            genesis = _marker(previous, grant)
            require(_read_index(root / 'sequence') == genesis, 'wrong sequence')
        rows = _history(previous, grant, root, head)
        require(len(rows) == len(previous._groups) == MAX_BATCHES,
                'incomplete predecessor')
        for j, row in enumerate(rows, 1):
            pin = _pin(previous, grant, rows[:j])
            prior.append((pin, row['manifest'], row['snapshot']))
        ready = ready[previous.scope['quotas']['cards']:]
    return _pack(assessment, temporary_operator, report, root, ready, held,
                 batch_size, expires, predecessors, tuple(prior), genesis)


def _pack(assessment, temporary_operator, report, root, ready, held, batch_size,
          expires, predecessors, prior, genesis):
    expected_assessment_id = report['assessment_id']
    children, selections = [], []
    fields, transforms = set(), set()
    position = 0
    while position < len(ready) and len(children) < MAX_BATCHES:
        size, ids = 0, []
        for cid, weight in ready[position:position + batch_size]:
            if size + weight > batch_size:
                break
            ids.append(cid)
            size += weight
        # Split only before approval. Never split a Card or retry a failed commit.
        while ids:
            try:
                child = prepare_cohort(assessment, ids, expected_assessment_id=expected_assessment_id)
                break
            except FactualAdmissionError as exc:
                if exc.code != 'RESOURCE_BUDGET' or len(ids) == 1:
                    raise
                del ids[len(ids)//2:]
        selections.append(tuple(ids))
        position += len(ids)
        children.append(dict(manifest_id=child['manifest_id'], cards=len(ids),
                             printings=len(child['evidence'])))
        for item in child['transformations']:
            fields.add(item['entity_type'] + item['path'])
            transforms.add(item['transformation'])
    require(children, 'no eligible new whole groups', 'QUARANTINED')
    scope = dict(operation='standing-factual-sequence-v1', policy=report['policy'],
                 implementation=_LOADED, destination=str(root),
                 pre_state=report['canonical_pre_state'], expires=expires,
                 release=report['source']['release'], source_pin=identity(report['source']),
                 assessment=expected_assessment_id, material='ORIGINAL_PROJECT_FIXTURE',
                 fields=sorted(fields), transformations=sorted(transforms),
                 capabilities=child['capabilities'], children=children,
                 batch_size=batch_size, quotas=dict(children=len(children), cards=position,
                             printings=sum(x['printings'] for x in children)),
                 census=report['counts'], holds=held, deferred_groups=len(ready)-position,
                 transitions='append each listed whole child once, in order, no replacement',
                 stop='expiry, revocation, exhausted list, drift or unresolved interruption',
                 recovery='preserve interrupted outputs, never restore spent quota')
    if prior:
        scope['continuation'] = dict(head=prior[-1][0], grants=len(predecessors),
                                     generations=len(prior), history=identity(prior),
                                     access='verify and read prior snapshots, append listed children only')
    return Schedule(assessment, temporary_operator, stable(scope), tuple(selections),
                    _SEAL, predecessors, prior, genesis)


def _check(schedule, gate, grant_id, parent):
    scope = schedule.scope
    require(gate.read_pin(grant_id, scope) == parent, 'stale cumulative pre-state', 'STALE_PRESTATE')
    _verify(schedule._assessment, scope['assessment'])
    IsolatedAdmissionTestBoundary(schedule._temporary)._verify_root(Path(scope['destination']))


@contextmanager
def _exclusive(schedule, gate, grant_id, parent):
    require(type(schedule) is Schedule and schedule._seal is _SEAL and type(gate) is OwnerGate,
            'live host capabilities required')
    gate.require(grant_id, schedule.scope)
    root = _guard(schedule.scope['destination'])
    require(not root.is_relative_to(gate.root) and not gate.root.is_relative_to(root),
            'independent owner storage required')
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise FactualAdmissionError('BUSY', 'another admission in progress') from None
        _check(schedule, gate, grant_id, parent)
        # A valid passkey may bind an arbitrary display. Recompile the entire
        # question so omitted fields and altered quotas can never narrow the
        # displayed operation while leaving a broader executable child.
        scope = schedule.scope
        fresh = plan(schedule._assessment, schedule._temporary,
                     expected_assessment_id=scope['assessment'], expires=scope['expires'],
                     batch_size=scope['batch_size'], predecessors=schedule._predecessors, gate=gate)
        require(fresh._scope == schedule._scope and fresh._groups == schedule._groups
                and fresh._prior == schedule._prior and fresh._genesis == schedule._genesis,
                'standing plan substitution')
        marker = root / 'sequence'
        if marker.exists():
            expected = fresh._genesis or _marker(fresh, grant_id)
            require(_read_index(marker) == expected, 'destination already claimed')
        else:
            require(parent is None and not any(root.iterdir()), 'dedicated fresh destination required')
        yield root
    finally:
        os.close(fd)


def _marker(schedule, grant_id):
    return (stable(_record(schedule, grant_id, [])) + '\n').encode()


def _record(schedule, grant_id, rows):
    return dict(grant=identity(grant_id), scope=identity(schedule.scope), prefix=rows)


def _pin(schedule, grant_id, rows):
    return identity(_record(schedule, grant_id, rows)) if rows else None


def _history(schedule, grant_id, root, head):
    if head == schedule.scope.get('continuation', {}).get('head'):
        return []
    require(re.fullmatch('sha256:[a-f0-9]{64}', head), 'invalid head')
    path = root / head[7:]
    _guard(root)
    require(path.exists(), 'recover independent cumulative index', 'RECOVERY_REQUIRED')
    raw = _read_index(path)
    rows = json.loads(raw)['prefix']
    require(_pin(schedule, grant_id, rows) == head and
            raw == (stable(_record(schedule, grant_id, rows)) + '\n').encode() and
            0 < len(rows) <= len(schedule._groups), 'cumulative index changed')
    for i, row in enumerate(rows):
        require(row['manifest'] == schedule.scope['children'][i]['manifest_id'],
                'wrong child or order')
        if i + 1 < len(rows):
            prefix = rows[:i+1]
            index = root / _pin(schedule, grant_id, prefix)[7:]
            require(index.exists() and _read_index(index) ==
                    (stable(_record(schedule, grant_id, prefix)) + '\n').encode(),
                    'missing or changed ancestor')
        directory = root / 'snapshots' / row['manifest'][7:]
        receipt = verify_factual_snapshot(directory, expected_snapshot_id=row['snapshot'],
                                          expected_manifest_id=row['manifest'])
        require(receipt['authorization_scope'] == 'isolated-test', 'invalid authority')
    return rows


class _Child(IsolatedAdmissionTestBoundary):
    """Live isolated V1 reauthorization at both native commit barriers."""
    def __init__(self, schedule, gate, grant_id, parent, manifest):
        super().__init__(schedule._temporary, reviewer='SIMULATED_STANDING_' + identity(grant_id)[7:],
                         decided_at=datetime.now(timezone.utc).isoformat())
        self._expected = _bindings(manifest, self.root)
        self._context = (schedule, gate, grant_id, parent)

    def authorize(self, bindings):
        require(stable(bindings) == stable(self._expected), 'child scope mismatch')
        _check(*self._context)
        return super().authorize(bindings)


def _recover(root, manifest_id, resume):
    staging = root / '.factual-admission-staging'
    destination = root / 'snapshots' / manifest_id[7:]
    for path in (staging, destination):
        if path.exists():
            require(resume is True, 'uncommitted generation requires review', 'RECOVERY_REQUIRED')
            # Never authenticate an orphan using its own receipt. Preserve it for inspection.
            quarantine = root / ('interrupted-' + identity([manifest_id, path.name])[7:])
            require(not quarantine.exists(), 'repeated interruption, recover offline', 'RECOVERY_REQUIRED')
            os.rename(path, quarantine)
            _sync_parent(path.parent)
            _sync_parent(root)


def commit(schedule, gate, grant_id, *, expected_parent, expected_manifest_id, resume=False):
    """One atomic logical append. Never infer the current state from a client index."""
    with _exclusive(schedule, gate, grant_id, expected_parent) as root:
        rows = _history(schedule, grant_id, root, expected_parent)
        children = schedule.scope['children']
        index = len(rows)
        require(index < len(children), 'grant consumed', 'QUOTA_EXHAUSTED')
        require(children[index]['manifest_id'] == expected_manifest_id, 'wrong child or replay')
        assessment = schedule._assessment
        manifest = prepare_cohort(assessment, schedule._groups[index],
                                  expected_assessment_id=schedule.scope['assessment'])
        require(manifest['manifest_id'] == expected_manifest_id, 'child drift')
        require(sum(1 for _ in root.rglob('*')) <= MAX_ENTRIES - CHILD_RESERVE,
                'insufficient inventory for another child', 'RESOURCE_BUDGET')
        if not (root / 'sequence').exists():
            write_once(root / 'sequence', _record(schedule, grant_id, []))
        _sync_parent(root)
        _recover(root, expected_manifest_id, resume)
        boundary = _Child(schedule, gate, grant_id, expected_parent, manifest)
        publication = admit_factual_cohort(assessment, manifest, root,
                                           expected_manifest_id=expected_manifest_id,
                                           review_boundary=boundary)
        rows.append(dict(manifest=expected_manifest_id, snapshot=publication.receipt['snapshot_id']))
        new = _pin(schedule, grant_id, rows)
        write_once(root / new[7:], _record(schedule, grant_id, rows))
        _sync_parent(root)
        _history(schedule, grant_id, root, new)
        if schedule._predecessors:
            # Reopen inherited bytes after staging, before advancing the
            # independent pin. Never charge a child over a damaged prefix.
            scope = schedule.scope
            verified = plan(assessment, schedule._temporary, gate=gate,
                            predecessors=schedule._predecessors, expires=scope['expires'],
                            batch_size=scope['batch_size'], expected_assessment_id=scope['assessment'])
            require(verified._scope == schedule._scope, 'continuation drift')
        _check(schedule, gate, grant_id, expected_parent)
        gate.advance(grant_id, schedule.scope, expected_parent, new)
        return new


@dataclass(frozen=True, repr=False)
class CumulativeView:
    """Factual observation only. Detached rows cannot authorize a later operation."""
    pin: str | None
    snapshot: QuerySnapshot

    @property
    def entities(self):
        return self.snapshot.entities

    def entity(self, identifier):
        return next(e for e in self.entities if e.canonical_identity == identifier)

    def printings(self, card_id):
        return tuple(e for e in self.entities if e.entity_type == 'printing'
                     and e.canonical_values.get('card_id') == card_id)


def view(schedule, gate, grant_id, *, expected_head, rollback_to=None):
    """Verified, detached point-in-time projection. A read cannot refund a grant."""
    with _exclusive(schedule, gate, grant_id, expected_head) as root:
        rows = _history(schedule, grant_id, root, expected_head)
        history = list(schedule._prior)
        for n, row in enumerate(rows, 1):
            history.append((_pin(schedule, grant_id, rows[:n]), row['manifest'], row['snapshot']))
        if rollback_to is not None:
            pins = [entry[0] for entry in history]
            require(rollback_to in pins, 'rollback pin is not an ancestor')
            history = history[:pins.index(rollback_to)+1]
        base = current_query(schedule._assessment._query).snapshot()
        result = {e.canonical_identity: e for e in base.entities
                  if e.entity_type in ('card', 'printing')}
        require(len(result) == sum(e.entity_type in ('card', 'printing') for e in base.entities),
                'ambiguous canonical base')
        for _, manifest_id, snapshot_id in history:
            directory = root / 'snapshots' / manifest_id[7:]
            manifest = json.loads((directory / 'cohort.json').read_bytes())
            boundary = _Child(schedule, gate, grant_id, expected_head, manifest)
            attachment = reopen_factual_snapshot(
                directory, expected_snapshot_id=snapshot_id,
                expected_manifest_id=manifest_id, review_boundary=boundary)
            query = CanonicalQueryEngine.from_attachment(attachment)
            for entity in query.snapshot().entities:
                if entity.entity_type in ('card', 'printing'):
                    require(entity.canonical_identity not in result, 'collision during recomputation')
                    result[entity.canonical_identity] = entity
        _check(schedule, gate, grant_id, expected_head)
        ordered = tuple(result[k] for k in sorted(result))
        snapshot = QuerySnapshot(identity([e.as_dict() for e in ordered]), 'magic', ordered)
        return CumulativeView(history[-1][0] if history else None, snapshot)
