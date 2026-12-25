"""Private Scryfall fixture projection through the native review and typed engines."""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import json

from acquisition.knowledge import ProviderPolicy, build_review_package
from canonical_import.mtgjson_factual import identity, stable
from query import CanonicalQueryEngine
from query.engine import normalize_name
from repository.snapshots import _read_tree
from research_knowledge.policy import _require, unique

PROFILE = 'scryfall-identity-isolated-v1'
_GAME = dict(id='magic', name='Magic: The Gathering')


def group(parent, candidate):
    """Independent provider namespace in a new catalog. Never merge by name."""
    card_id = 'card.scryfall.' + parent.removeprefix('scryfall.oracle.')
    record = dict(id=card_id, game='magic', name=candidate.name,
                  normalized_name=normalize_name(candidate.name), layout=candidate.layout,
                  faces=[dict(name=f.name) for f in candidate.faces])
    children = []
    for key, child in sorted(candidate.printings.items()):
        _require(child.card == parent)
        children.append(dict(id='printing.scryfall.' + key.removeprefix('scryfall.printing.'),
                             card_id=card_id, set_id=child.set_code,
                             collector_number=child.collector_number, language=child.language))
    _require(children and all(f.card == parent and f.position == i
                              for i, f in enumerate(candidate.faces)))
    return dict(card=record, printings=children)


def _subjects(manifest):
    for item in manifest['groups']:
        yield 'card', item['card'], [p['id'] for p in item['printings']]
        for printing in item['printings']:
            yield 'printing', printing, [printing['id']]


def _package(manifest):
    """Bind each derived assertion to the complete release and supporting printing IDs."""
    source = manifest['source']
    digest = source['sha256']
    provider = 'scryfall-fixture-' + digest
    timestamp = source['release'] + 'T00:00:00Z'
    policy = ProviderPolicy(provider, 'derived', 1.0, ('isolated-test', 'identity-only',
                            'no-export', 'no-gameplay'), 'Project-authored Scryfall-shaped fixture',
                            ('card', 'printing'))
    run = dict(schema_version='acquisition-run-v1', provider_id=provider,
               run_id='fixture-read-' + digest, status='AUTHORED_FIXTURE_READ',
               source_profile=manifest['source_pin'])
    snapshot = dict(schema_version='raw-snapshot-v1', provider_id=provider,
                    snapshot_id=digest, checksum={'value': digest},
                    dataset=PROFILE, publication_timestamp=timestamp)
    normalized = dict(schema_version='normalized-source-record-v1', provider_id=provider,
                      raw_snapshot_id=digest, records=[])
    assertions = []
    for kind, values, supporting in _subjects(manifest):
        subject = values['id']
        normalized['records'].append(dict(schema_version='normalized-source-record-v1',
            id=subject, raw_snapshot_id=digest, source_record_id=subject, source_values=values,
            unmapped_source_fields={}, validation_errors=[]))
        for field, value in sorted(values.items()):
            origin = {'id': 'oracle_id' if kind == 'card' else 'id', 'card_id': 'oracle_id',
                      'normalized_name': 'name', 'set_id': 'set', 'language': 'lang',
                      'faces': 'name' if values.get('layout') == 'normal' else 'card_faces[].name',
                      'game': None}.get(field, field)
            transform = {'game': 'fixed-game', 'normalized_name': 'query-normalize-name',
                         'id': 'namespace', 'card_id': 'namespace',
                         'faces': 'ordered-face-names'}.get(field, 'literal')
            binding = dict(release=source['release'], field=origin, transformation=transform,
                           printing_ids=[p.removeprefix('printing.scryfall.') for p in supporting])
            assertion = dict(schema_version='v3', subject_id=subject, path='/' + field,
                asserted_value=value, source_id=provider, source_type=PROFILE,
                evidence_class='derived', timestamp=timestamp, confidence=1.0,
                verification_status='verified', status='candidate',
                notes=stable(binding) + '; raw_snapshot_id=' + digest)
            assertions.append(dict(assertion, id='identity-' + identity(assertion)[7:]))
    return build_review_package(run, [snapshot], [normalized], assertions, policy, PROFILE), policy


def _files(files):
    return {name: dict(bytes=len(raw), sha256=sha256(raw).hexdigest())
            for name, raw in files.items()}


def _receipt(binding, files):
    return dict(profile=PROFILE, authorization='isolated-test', binding=binding,
                files=_files(files), semantic_authority=False, default_catalog_changed=False)


def _read(root, manifest, binding):
    """Reconstruct a child from independently derived facts, then read the native query."""
    files = _read_tree(root)
    marker = files.pop('publication.json', None)
    receipt = _receipt(binding, files)
    _require(marker == (stable(receipt) + '\n').encode() and
             files.get('cohort.json') == (stable(manifest) + '\n').encode(), 'CHILD_INTEGRITY')
    package, _ = _package(manifest)
    audits = [json.loads(raw, object_pairs_hook=unique) for name, raw in files.items()
              if name.startswith('data/audit/')]
    _require(len(audits) == 1 and stable(audits[0]['review_package']) == stable(package)
             and audits[0]['inputs']['decision']['reason'] == identity(binding), 'REVIEW_DRIFT')
    expected = defaultdict(list)
    for candidate in package['candidate_assertions']:
        promoted = dict(candidate, status='promoted')
        del promoted['schema_version']
        expected[candidate['subject_id']].append(promoted)
    for kind, values, _ in _subjects(manifest):
        key = values['id']
        path = f'data/canonical/games/magic/{kind}s/{key}/{kind}.json'
        typed = json.loads(files[path], object_pairs_hook=unique)
        metadata = typed.pop('metadata')
        _require(stable(typed) == stable(dict(values, schema_version='v3', assertions=expected[key]))
                 and metadata['source_assertion_ids'] == [a['id'] for a in expected[key]],
                 'TYPED_CORRESPONDENCE')
    data = root / 'data'
    query = CanonicalQueryEngine('magic', games_root=data / 'canonical/games', data_root=data)
    entities = query.snapshot().entities
    _require(len(entities) == len(expected) + 1 and
             {(e.entity_type, e.canonical_identity) for e in entities} ==
             {(kind, values['id']) for kind, values, _ in _subjects(manifest)} | {('game', 'magic')}
             and _read_tree(root) == dict(files, **{'publication.json': marker}), 'QUERY_DRIFT')
    return identity(receipt), tuple(e for e in entities if e.entity_type != 'game')
