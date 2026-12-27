"""Host-only, isolated Scryfall identity admission. No live provider contract.

The custodian separately authenticates project authorship and derivative use.
An independent OwnerGate review authorizes only the compiled sequence. Neither
a study scope, a serialized candidate nor an MTGJSON publication is an input.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import fcntl
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from acquisition.promotion import CanonicalPromotionEngine, PromotionDecision
from canonical_import.mtgjson_factual import identity, stable, write_once
from private_research.cohorts import (CumulativeView, MAX_BATCHES, MAX_CENSUS,
                                      MAX_ENTRIES, CHILD_RESERVE)
from private_research.owner import OwnerGate
from production_evidence.automatic_updates import IsolatedAdmissionTestBoundary
from projection.engine import TypedCanonicalProjectionEngine
from query.engine import QuerySnapshot
from repository.factual_snapshot import _sync, _sync_parent
from repository.snapshots import _read_tree
from research_knowledge import policy, population
from research_knowledge.policy import Refused, _require
from . import admission_snapshot as snapshot, companion_scryfall as links
from .batches import FIELDS

_SEAL = object()
_MAX_SOURCE = 8 << 20
_MATERIAL = 'ORIGINAL_PROJECT_FIXTURE'


def fixture_profile(release, digest, size, *, valid_from, expires):
    """Exact statement for the independent test custodian. Contains no approval."""
    _require(policy._date(release) and policy._hex(digest) and type(size) is int
             and 0 < size <= _MAX_SOURCE and type(valid_from) is type(expires) is int
             and 0 <= valid_from < expires < 2**53, 'SOURCE_PROFILE')
    return dict(profile=snapshot.PROFILE, provider='scryfall', material=_MATERIAL,
                basis='PROJECT_AUTHORSHIP', release=release, sha256=digest, bytes=size,
                valid_from=valid_from, expires=expires, processor=policy.implementation(),
                operations=['inspect-complete-fixture', 'derive-identity', 'private-test-admission',
                            'verify-and-read-private-test-catalog'],
                fields=list(FIELDS), retention='live-disposable-root-only',
                export=False, execution=False, semantic_acceptance=False, revoked=False)


def review_message(profile):
    return b'MTGLAB-SCRYFALL-FIXTURE-IDENTITY-V1\0' + stable(profile).encode()


def _root(temporary):
    _require(type(temporary) is TemporaryDirectory, 'DISPOSABLE_ROOT_REQUIRED')
    root = Path(temporary.name).absolute()
    policy._private(root)
    _require(IsolatedAdmissionTestBoundary(temporary).root == root, 'DISPOSABLE_ROOT_REQUIRED')
    return root


def _location(path):
    info = path.lstat()
    return identity([str(path), info.st_dev, info.st_ino])


def _disjoint(*roots):
    _require(all(not x.is_relative_to(y) and not y.is_relative_to(x)
                 for i, x in enumerate(roots) for y in roots[:i]), 'INDEPENDENT_ROOTS')


def _source(custody, issuer, expected):
    """Validate the exact signed, independently pinned profile before any payload access."""
    _require(type(issuer) is bytes and len(issuer) == 32 and type(expected) is str,
             'SOURCE_PROFILE')
    root = _root(custody)
    try:
        authorization = policy._control(root / 'permit.json')
        control = json.loads(authorization, object_pairs_hook=policy.unique)
        _require(type(control) is dict and set(control) == {'profile', 'signature'}, 'SOURCE_PROFILE')
        profile = control['profile']
        _require(type(profile) is dict and identity(profile) == expected, 'SOURCE_PIN')
        live = fixture_profile(profile['release'], profile['sha256'], profile['bytes'],
                               valid_from=profile['valid_from'], expires=profile['expires'])
        _require(stable(profile) == stable(live) and type(control['signature']) is str,
                 'SOURCE_PROFILE')
        Ed25519PublicKey.from_public_bytes(issuer).verify(
            bytes.fromhex(control['signature']), review_message(profile))
    except Refused:
        raise
    except (InvalidSignature, OSError, KeyError, TypeError, ValueError, RecursionError):
        raise Refused('SOURCE_AUTHORITY') from None
    _require(profile['valid_from'] <= time.time() < profile['expires'], 'SOURCE_EXPIRED')
    path = root / profile['sha256']
    stream, stamp = policy._private_file(path, profile['bytes'])
    with stream:
        raw = stream.read(profile['bytes'] + 1)
    _require(policy._regular(path, profile['bytes']) == stamp and len(raw) == profile['bytes']
             and sha256(raw).hexdigest() == profile['sha256'], 'SOURCE_IDENTITY')
    _require(time.time() < profile['expires'] and
             policy._control(root / 'permit.json') == authorization, 'SOURCE_CHANGED')
    return profile, raw


@dataclass(frozen=True, slots=True, repr=False)
class Schedule:
    _custody: TemporaryDirectory
    _destination: TemporaryDirectory
    _issuer: bytes
    _scope: str
    _seal: object
    _chain: tuple = ()

    @property
    def scope(self):
        return json.loads(self._scope)


def _compile(custody, destination, issuer, expected, expires, size, chain=()):
    # Earlier grants are independent gate identities and committed end pins.
    # Never take a starting offset or earlier manifest from a client.
    _require(type(chain) is tuple and len(chain)<64 and all(
        type(entry) is tuple and len(entry)==2 and all(
            type(value) is str and len(value)<=128 for value in entry) for entry in chain),
        'INVALID_CHAIN')
    limit = MAX_BATCHES * (1 + len(chain))
    root, source = _root(destination), _root(custody)
    _disjoint(root, source)
    _require(type(size) is int and 1 <= size <= 25 and type(expires) is int, 'INVALID_LIMIT')
    profile, raw = _source(custody, issuer, expected)
    _require(time.time() < expires <= profile['expires'], 'REVIEW_EXPIRY')
    # Both complete passes share immutable bytes already matched to the signed release.
    index = population.analyze(io.BytesIO(raw), profile['release'])
    _require(index.records <= MAX_CENSUS, 'CENSUS_LIMIT')
    candidates = links._map(index, io.BytesIO(raw))
    census = links._validate(candidates.report())
    release = {k: profile[k] for k in ('provider', 'release', 'sha256', 'bytes')}
    pages, groups = [], []
    held = deferred = used = 0
    for parent, card in sorted(candidates.cards.items()):
        weight = len(card.printings)
        if weight > size:
            held += 1
            continue
        if used + weight > size:
            pages.append(groups)
            groups, used = [], 0
        if len(pages) == limit:
            deferred += 1
            continue
        groups.append(snapshot.group(parent, card))
        used += weight
    if groups:
        pages.append(groups)
    _require(len(pages) > limit - MAX_BATCHES, 'NO_WHOLE_GROUPS')
    manifests = [dict(profile=snapshot.PROFILE, source=release, source_pin=expected,
                      fields=list(FIELDS), groups=page) for page in pages]
    children = [dict(manifest_id=identity(item), cards=len(item['groups']),
                     printings=sum(len(g['printings']) for g in item['groups']))
                for item in manifests]
    # Rebuild every prior review with the same source, deadline, partition,
    # processor and destination. Each earlier page window must be exhausted.
    all_children = children
    history = []
    for i in range(len(chain)+1):
        children = all_children[i*MAX_BATCHES:(i+1)*MAX_BATCHES]
        remaining = deferred + sum(c['cards'] for c in all_children[(i+1)*MAX_BATCHES:])
        scope = dict(operation='standing-factual-sequence-v1', policy=snapshot.PROFILE,
                 material=_MATERIAL, source=release, source_pin=expected,
                 issuer=sha256(issuer).hexdigest(), implementation=profile['processor'],
                 custody_root=_location(source), publication_root=_location(root),
                 destination=str(root), pre_state=identity(['magic', snapshot.PROFILE, []]),
                 fields=list(FIELDS), transformations=['namespace-card-printing-ids', 'bound-game',
                    'normalize-name', 'preserve-face-order', 'literal-printing-slot'],
                 batch_size=size, children=children, expires=expires, census=census,
                 quotas=dict(children=len(children), cards=sum(c['cards'] for c in children),
                             printings=sum(c['printings'] for c in children)),
                 oversize_groups=held, deferred_groups=remaining, retention=profile['retention'],
                 access='append once in order, new authenticated review for continuation',
                 stop='expiry, revocation, exhausted list, drift or unresolved interruption',
                 semantic_authority=False, execution=False, export=False)
        if i:
            scope.update(continuation=dict(head=chain[i-1][1], history=identity(history)),
                         pre_state=chain[i-1][1], access='continue one verified fixed release in order')
        if i < len(chain):
            history.append(dict(grant=chain[i][0], head=chain[i][1], scope=scope))
    return Schedule(custody, destination, issuer, stable(scope), _SEAL, chain), manifests, history


def plan(custody, destination, *, issuer, expected_profile_id, expires, batch_size=25):
    """Return a reviewable scope. Never accept client manifests, offsets or approvals."""
    root = _root(destination)
    _disjoint(root, _root(custody))
    _require(not any(root.iterdir()), 'FRESH_DESTINATION_REQUIRED')
    return _compile(custody, destination, issuer, expected_profile_id, expires, batch_size)[0]


def continue_plan(schedule, gate, grant_id, *, expected_head):
    """Authenticated, read-only continuation review on a fully spent fixture grant."""
    with _exclusive(schedule, gate, grant_id, expected_head) as (root, fresh, manifests):
        history = _history(root, fresh, grant_id, manifests, expected_head)
        gate.completed(grant_id, fresh.scope, expected_head)
        _require(len(history)==len(manifests[0]) and fresh.scope['deferred_groups']>0,
                 'NO_DEFERRED_GROUPS')
        scope = fresh.scope
        plan = _compile(fresh._custody, fresh._destination, fresh._issuer,
                        scope['source_pin'], scope['expires'], scope['batch_size'],
                        fresh._chain + ((grant_id,expected_head),))[0]
        _recheck(fresh, gate, grant_id, expected_head)
        return plan


def reopen(custody, destination, gate, grant_id, *, expected_head, issuer,
           expected_profile_id, expires, batch_size=25, chain=()):
    """Reconstruct only the original grant against a retained independent head."""
    schedule, _, _ = _compile(custody, destination, issuer, expected_profile_id, expires, batch_size, chain)
    with _exclusive(schedule, gate, grant_id, expected_head) as (root, fresh, manifests):
        _history(root, fresh, grant_id, manifests, expected_head)
        _recheck(fresh, gate, grant_id, expected_head)
        return fresh


def _live(schedule, gate, grant, parent):
    scope = schedule.scope
    _require(gate.read_pin(grant, scope) == parent, 'STALE_PARENT')
    root = _root(schedule._destination)
    source = _root(schedule._custody)
    _disjoint(root, source, gate.root)
    _require(str(root) == scope['destination'] and _location(root)==scope['publication_root'],
             'DESTINATION_DRIFT')
    _require(_location(source)==scope['custody_root'], 'CUSTODY_DRIFT')
    return root


def _inventory(root):
    count = 0
    for count, path in enumerate(root.rglob('*'), 1):
        info = path.lstat()
        _require(count <= MAX_ENTRIES and info.st_uid == os.geteuid() and
                 (stat.S_ISDIR(info.st_mode) or
                  (stat.S_ISREG(info.st_mode) and info.st_nlink == 1)), 'UNSAFE_INVENTORY')
        # Interrupted native staging remains inside an owner-only directory.
        if path.parent == root or not path.relative_to(root).parts[0].startswith('.'):
            _require(not info.st_mode & 0o077, 'UNSAFE_INVENTORY')
    return count


@contextmanager
def _exclusive(schedule, gate, grant, head):
    _require(type(schedule) is Schedule and schedule._seal is _SEAL and type(gate) is OwnerGate
             and type(grant) is str and (head is None or type(head) is str), 'HOST_REQUIRED')
    root = _live(schedule, gate, grant, head)
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused('BUSY') from None
        scope = schedule.scope
        _require({'source_pin', 'expires', 'batch_size'} <= scope.keys(), 'REVIEW_SUBSTITUTION')
        fresh, manifests, prior = _compile(schedule._custody, schedule._destination,
                                    schedule._issuer, scope['source_pin'],
                                    scope['expires'], scope['batch_size'],schedule._chain)
        _require(fresh._scope == schedule._scope, 'REVIEW_SUBSTITUTION')
        for item in prior:
            gate.completed(item['grant'], item['scope'], item['head'])
        _inventory(root)
        _live(fresh, gate, grant, head)
        yield root, fresh, (manifests, prior)
    finally:
        os.close(fd)


def _binding(schedule, grant, parent, manifest):
    return dict(scope=identity(schedule.scope), grant=identity(grant), parent=parent,
                manifest=identity(manifest))


def _history(root, schedule, grant, manifests, head):
    """Stop only at the independent head. An orphan never implies a committed child."""
    history = []
    parent = None
    manifests, prior = manifests
    for i, manifest in enumerate(manifests):
        if parent == head:
            break
        path = root / identity(manifest)[7:]
        _require(path.is_dir(), 'MISSING_GENERATION')
        window = i // MAX_BATCHES
        if window < len(prior):
            owner = prior[window]
            binding = dict(scope=identity(owner['scope']), grant=identity(owner['grant']),
                           parent=parent, manifest=identity(manifest))
        else:
            binding = _binding(schedule, grant, parent, manifest)
        parent, entities = snapshot._read(path, manifest, binding)
        if window < len(prior) and (i+1) % MAX_BATCHES == 0:
            _require(parent==owner['head'], 'ANCESTOR_DRIFT')
        history.append((parent, entities))
    _require(len(history)>=len(prior)*MAX_BATCHES and parent == head, 'HISTORY_DRIFT')
    committed = {identity(m)[7:] for m in manifests[:len(history)]}
    allowed = committed | {'.interrupted-' + key for key in committed}
    if len(history) < len(manifests):
        key = identity(manifests[len(history)])[7:]
        allowed.update({key, '.stage-' + key, '.interrupted-' + key})
    _require(all(p.name in allowed and p.is_dir() for p in root.iterdir()), 'FOREIGN_OUTPUT')
    ids = [e.canonical_identity for _, entities in history for e in entities]
    _require(len(ids) == len(set(ids)), 'DUPLICATE_ENTITY')
    return history


def _recheck(schedule, gate, grant, parent):
    _live(schedule, gate, grant, parent)
    _source(schedule._custody, schedule._issuer, schedule.scope['source_pin'])
    _live(schedule, gate, grant, parent)


def commit(schedule, gate, grant_id, *, expected_parent, expected_manifest_id, resume=False):
    """Publish a complete native generation. OwnerGate CAS is the logical commit."""
    _require(type(expected_manifest_id) is str and type(resume) is bool, 'INVALID_REQUEST')
    with _exclusive(schedule, gate, grant_id, expected_parent) as (root, fresh, manifests):
        history = _history(root, fresh, grant_id, manifests, expected_parent)
        _require(len(history) < len(manifests[0]), 'QUOTA_EXHAUSTED')
        manifest = manifests[0][len(history)]
        _require(identity(manifest) == expected_manifest_id, 'WRONG_CHILD')
        key = expected_manifest_id[7:]
        staged, final = root / ('.stage-' + key), root / key
        pending = [p for p in (staged, final) if p.exists()]
        _require(_inventory(root) <= MAX_ENTRIES - CHILD_RESERVE, 'INVENTORY_LIMIT')
        if pending:
            interrupted = root / ('.interrupted-' + key)
            _require(resume and len(pending) == 1 and not interrupted.exists(), 'RECOVERY_REQUIRED')
            _recheck(fresh, gate, grant_id, expected_parent)
            os.rename(pending[0], interrupted)
            _sync_parent(root)
        binding = _binding(fresh, grant_id, expected_parent, manifest)
        _recheck(fresh, gate, grant_id, expected_parent)
        staged.mkdir(mode=0o700)
        _sync_parent(root)
        data = staged / 'data'
        canonical = data / 'canonical'
        game = canonical / 'games' / 'magic'
        game.mkdir(parents=True, mode=0o700)
        write_once(game / 'game.json', snapshot._GAME)
        write_once(staged / 'cohort.json', manifest)
        package, policy_record = snapshot._package(manifest)
        actor = 'SIMULATED_SCRYFALL_' + binding['grant'][7:]
        now = datetime.now(timezone.utc).isoformat()
        promotion = CanonicalPromotionEngine(canonical, data / 'audit')
        promotion.promote(package, policy_record, PromotionDecision(actor, now, reason=identity(binding)))
        projection = TypedCanonicalProjectionEngine(canonical, canonical / 'games',
                                                     data / 'projection-audit')
        _require(projection.project(now)['validation_result']['valid'], 'PROJECTION_REFUSED')
        _inventory(root)
        for path in staged.rglob('*'):
            path.chmod(0o700 if path.is_dir() else 0o600)
        receipt = snapshot._receipt(binding, _read_tree(staged))
        write_once(staged / 'publication.json', receipt)
        _sync(staged)
        head = identity(receipt)
        _require(snapshot._read(staged, manifest, binding)[0] == head, 'STAGING_DRIFT')
        _recheck(fresh, gate, grant_id, expected_parent)
        _require(not final.exists(), 'RECOVERY_REQUIRED')
        os.rename(staged, final)
        _sync_parent(root)
        _inventory(root)
        _history(root, fresh, grant_id, manifests, head)
        _recheck(fresh, gate, grant_id, expected_parent)
        gate.advance(grant_id, fresh.scope, expected_parent, head)
        return head


def view(schedule, gate, grant_id, *, expected_head, rollback_to=None):
    """Read an independently pinned cumulative view without changing spent quota."""
    with _exclusive(schedule, gate, grant_id, expected_head) as (root, fresh, manifests):
        history = _history(root, fresh, grant_id, manifests, expected_head)
        if rollback_to is not None:
            pins = [pin for pin, _ in history]
            _require(type(rollback_to) is str and rollback_to in pins, 'UNKNOWN_ANCESTOR')
            history = history[:pins.index(rollback_to) + 1]
        rows = tuple(sorted((e for _, entities in history for e in entities),
                            key=lambda e: e.canonical_identity))
        result = QuerySnapshot(identity([e.as_dict() for e in rows]), 'magic', rows)
        _recheck(fresh, gate, grant_id, expected_head)
        return CumulativeView(history[-1][0] if history else None, result)
