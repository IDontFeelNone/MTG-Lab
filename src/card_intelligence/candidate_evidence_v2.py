"""Live, source-aware candidate links. Integrity is never admission or semantics."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

from canonical_import.mtgjson_factual import stable
from card_rules_pilot import contract as c
from providers.mtgjson import factual_retention as factual
from providers.mtgjson import oracle_evidence as oracle
from query import CanonicalQueryEngine
from repository.factual_snapshot import FactualSnapshotAttachment
from .mechanics import MechanicalCardIntelligence
from . import candidate_abilities as abilities

VERSION = 'mechanical-candidate-inspection-v2'
POLICY = 'reviewed-normal-same-artifact-link-v1'
REPORT_BYTES = 65536
_ROOT = Path(__file__).resolve().parents[1]
_RELEASE = ('provider', 'release_id', 'version', 'date', 'artifact_sha256')
_ADMISSION = ('canonical_import/mtgjson_factual.py', 'repository/factual_snapshot.py',
    'acquisition/promotion.py', 'projection/engine.py', 'repository/canonical.py',
    'query/engine.py', 'card_intelligence/mechanics.py', 'providers/mtgjson/private_policy.py',
    'providers/mtgjson/factual_retention.py', 'schemas/v3/card.schema.json',
    'schemas/v3/printing.schema.json', 'schemas/v1/private-factual-canonical-snapshot.schema.json')
# Finite conservative static local-import closure. This inventory is reviewed
# source, not a runtime search or permission to initialize historical readers.
_IMPORT_DEPENDENCIES = (
    'acquisition/__init__.py',
    'acquisition/framework.py',
    'acquisition/knowledge.py',
    'acquisition/promotion.py',
    'analytics/__init__.py',
    'analytics/canonical.py',
    'analytics/models.py',
    'analytics/service.py',
    'canonical/__init__.py',
    'canonical/evidence.py',
    'canonical/models.py',
    'canonical_import/__init__.py',
    'canonical_import/mtgjson_factual.py',
    'canonical_import/pipeline.py',
    'card_intelligence/__init__.py',
    'card_intelligence/acquisition.py',
    'card_intelligence/candidate_abilities.py',
    'card_intelligence/candidate_evidence_v2.py',
    'card_intelligence/candidate_mana.py',
    'card_intelligence/candidate_snapshot.py',
    'card_intelligence/comparison.py',
    'card_intelligence/deck_usage.py',
    'card_intelligence/demand_review.py',
    'card_intelligence/explanation.py',
    'card_intelligence/land_overlay.py',
    'card_intelligence/mana_window.py',
    'card_intelligence/mechanics.py',
    'card_intelligence/models.py',
    'card_intelligence/printing_history_audit.py',
    'card_intelligence/query.py',
    'card_intelligence/repository.py',
    'card_intelligence/roles.py',
    'card_intelligence/rules_reasoning.py',
    'card_intelligence/semantic_closure.py',
    'card_intelligence/semantic_closure_policy.py',
    'card_rules_pilot/__init__.py',
    'card_rules_pilot/authored.py',
    'card_rules_pilot/behavior_context.py',
    'card_rules_pilot/behavior_policy.py',
    'card_rules_pilot/cards.py',
    'card_rules_pilot/contract.py',
    'card_rules_pilot/land.py',
    'card_rules_pilot/land_authored.py',
    'card_rules_pilot/land_cards.py',
    'card_rules_pilot/land_context.py',
    'card_rules_pilot/land_decision.py',
    'card_rules_pilot/land_effects.py',
    'card_rules_pilot/land_explanation.py',
    'card_rules_pilot/land_explanation_policy.py',
    'card_rules_pilot/mana_scenario.py',
    'card_rules_pilot/mana_scenario_policy.py',
    'card_rules_pilot/pilot.py',
    'card_rules_pilot/reasoning.py',
    'card_rules_pilot/reasoning_policy.py',
    'card_rules_pilot/reassessment.py',
    'card_rules_pilot/rules.py',
    'collection/__init__.py',
    'collection/intelligence.py',
    'collection/models.py',
    'collection/repository.py',
    'collection/service.py',
    'dataset_import/__init__.py',
    'dataset_import/framework.py',
    'decision_intelligence/__init__.py',
    'decision_intelligence/models.py',
    'decision_intelligence/policy.py',
    'decision_intelligence/reasoning.py',
    'decision_intelligence/service.py',
    'evidence/__init__.py',
    'evidence/contracts.py',
    'evidence/provider.py',
    'evidence/registry.py',
    'gameplay_rules/__init__.py',
    'gameplay_rules/activated_ability_design/__init__.py',
    'gameplay_rules/activated_ability_design/inspection.py',
    'gameplay_rules/activated_ability_design/package.py',
    'gameplay_rules/activated_ability_design/records.py',
    'gameplay_rules/activated_ability_projection/__init__.py',
    'gameplay_rules/activated_ability_projection/contracts.py',
    'gameplay_rules/activated_ability_projection/package.py',
    'gameplay_rules/activated_ability_projection/reviews.py',
    'gameplay_rules/activated_ability_projection/scope.py',
    'gameplay_rules/activated_ability_projection/source.py',
    'gameplay_rules/capabilities.py',
    'gameplay_rules/casting_design/__init__.py',
    'gameplay_rules/casting_design/anchors.py',
    'gameplay_rules/casting_design/builder.py',
    'gameplay_rules/casting_design/common.py',
    'gameplay_rules/casting_design/costs.py',
    'gameplay_rules/casting_design/evidence.py',
    'gameplay_rules/casting_design/frontier.py',
    'gameplay_rules/casting_design/package.py',
    'gameplay_rules/casting_design/readiness.py',
    'gameplay_rules/casting_design/stages.py',
    'gameplay_rules/casting_permission_family/__init__.py',
    'gameplay_rules/casting_permission_family/contracts.py',
    'gameplay_rules/casting_permission_family/package.py',
    'gameplay_rules/casting_permission_family/reviews.py',
    'gameplay_rules/casting_permission_family/scope.py',
    'gameplay_rules/casting_permission_family/source.py',
    'gameplay_rules/casting_stage_family_completion/__init__.py',
    'gameplay_rules/casting_stage_family_completion/contracts.py',
    'gameplay_rules/casting_stage_family_completion/package.py',
    'gameplay_rules/casting_stage_family_completion/reviews.py',
    'gameplay_rules/casting_stage_family_completion/scope.py',
    'gameplay_rules/casting_stage_family_completion/source.py',
    'gameplay_rules/errors.py',
    'gameplay_rules/execution_design/__init__.py',
    'gameplay_rules/execution_design/builder.py',
    'gameplay_rules/execution_design/contracts.py',
    'gameplay_rules/execution_design/gates.py',
    'gameplay_rules/execution_design/package.py',
    'gameplay_rules/execution_design/scope.py',
    'gameplay_rules/mana_ability_design/__init__.py',
    'gameplay_rules/mana_ability_design/behavior.py',
    'gameplay_rules/mana_ability_design/builder.py',
    'gameplay_rules/mana_ability_design/classification.py',
    'gameplay_rules/mana_ability_design/common.py',
    'gameplay_rules/mana_ability_design/consumers.py',
    'gameplay_rules/mana_ability_design/controller.py',
    'gameplay_rules/mana_ability_design/evidence.py',
    'gameplay_rules/mana_ability_design/frontier.py',
    'gameplay_rules/mana_ability_design/package.py',
    'gameplay_rules/mana_ability_design/readiness.py',
    'gameplay_rules/mana_dependency_design/__init__.py',
    'gameplay_rules/mana_dependency_design/activated.py',
    'gameplay_rules/mana_dependency_design/builder.py',
    'gameplay_rules/mana_dependency_design/classification.py',
    'gameplay_rules/mana_dependency_design/common.py',
    'gameplay_rules/mana_dependency_design/consumers.py',
    'gameplay_rules/mana_dependency_design/evidence.py',
    'gameplay_rules/mana_dependency_design/grouping.py',
    'gameplay_rules/mana_dependency_design/package.py',
    'gameplay_rules/mana_dependency_design/readiness.py',
    'gameplay_rules/mana_dependency_design/stack.py',
    'gameplay_rules/mana_dependency_design/triggered.py',
    'gameplay_rules/models.py',
    'gameplay_rules/projection/__init__.py',
    'gameplay_rules/projection/bounded_casting_contracts.py',
    'gameplay_rules/projection/bounded_casting_package.py',
    'gameplay_rules/projection/bounded_casting_reports.py',
    'gameplay_rules/projection/bounded_casting_scope.py',
    'gameplay_rules/projection/bounded_casting_source.py',
    'gameplay_rules/projection/bounded_mana_contracts.py',
    'gameplay_rules/projection/bounded_mana_package.py',
    'gameplay_rules/projection/bounded_mana_reports.py',
    'gameplay_rules/projection/bounded_mana_scope.py',
    'gameplay_rules/projection/bounded_mana_source.py',
    'gameplay_rules/projection/contracts.py',
    'gameplay_rules/projection/dependency_contracts.py',
    'gameplay_rules/projection/dependency_package.py',
    'gameplay_rules/projection/dependency_reports.py',
    'gameplay_rules/projection/dependency_scope.py',
    'gameplay_rules/projection/dependency_source.py',
    'gameplay_rules/projection/mana_classification_package.py',
    'gameplay_rules/projection/mana_classification_pins.py',
    'gameplay_rules/projection/mana_classification_reports.py',
    'gameplay_rules/projection/mana_classification_source.py',
    'gameplay_rules/projection/mana_context_contracts.py',
    'gameplay_rules/projection/mana_context_package.py',
    'gameplay_rules/projection/mana_context_source.py',
    'gameplay_rules/projection/mana_stack_exception_package.py',
    'gameplay_rules/projection/mana_stack_exception_pins.py',
    'gameplay_rules/projection/mana_stack_exception_reports.py',
    'gameplay_rules/projection/mana_stack_exception_source.py',
    'gameplay_rules/projection/object_control_contracts.py',
    'gameplay_rules/projection/object_control_package.py',
    'gameplay_rules/projection/object_control_reports.py',
    'gameplay_rules/projection/object_control_scope.py',
    'gameplay_rules/projection/object_control_source.py',
    'gameplay_rules/projection/package.py',
    'gameplay_rules/projection/scope.py',
    'gameplay_rules/projection/source.py',
    'gameplay_rules/projection/zone_change_contracts.py',
    'gameplay_rules/projection/zone_change_dependency_contracts.py',
    'gameplay_rules/projection/zone_change_dependency_package.py',
    'gameplay_rules/projection/zone_change_dependency_reports.py',
    'gameplay_rules/projection/zone_change_dependency_scope.py',
    'gameplay_rules/projection/zone_change_dependency_source.py',
    'gameplay_rules/projection/zone_change_package.py',
    'gameplay_rules/projection/zone_change_reports.py',
    'gameplay_rules/projection/zone_change_scope.py',
    'gameplay_rules/projection/zone_change_source.py',
    'gameplay_rules/retained_stage_validation.py',
    'gameplay_rules/shared_proposal_legality/__init__.py',
    'gameplay_rules/shared_proposal_legality/contracts.py',
    'gameplay_rules/shared_proposal_legality/package.py',
    'gameplay_rules/shared_proposal_legality/reviews.py',
    'gameplay_rules/shared_proposal_legality/scope.py',
    'gameplay_rules/shared_proposal_legality/source.py',
    'gameplay_rules/shared_target_allocation/__init__.py',
    'gameplay_rules/shared_target_allocation/contracts.py',
    'gameplay_rules/shared_target_allocation/package.py',
    'gameplay_rules/shared_target_allocation/reviews.py',
    'gameplay_rules/shared_target_allocation/scope.py',
    'gameplay_rules/shared_target_allocation/source.py',
    'gameplay_rules/shared_target_declaration/__init__.py',
    'gameplay_rules/shared_target_declaration/contracts.py',
    'gameplay_rules/shared_target_declaration/package.py',
    'gameplay_rules/shared_target_declaration/reviews.py',
    'gameplay_rules/shared_target_declaration/scope.py',
    'gameplay_rules/shared_target_declaration/source.py',
    'gameplay_rules/snapshots.py',
    'gameplay_rules/source_evidence/__init__.py',
    'gameplay_rules/source_evidence/artifact_review.py',
    'gameplay_rules/source_evidence/artifacts.py',
    'gameplay_rules/source_evidence/closure.py',
    'gameplay_rules/source_evidence/contracts.py',
    'gameplay_rules/source_evidence/observations.py',
    'gameplay_rules/source_evidence/review.py',
    'gameplay_rules/source_evidence/selection.py',
    'ingestion/__init__.py',
    'ingestion/candidate_validation.py',
    'ingestion/candidates.py',
    'ingestion/card_printing_wave.py',
    'ingestion/errors.py',
    'ingestion/hashing.py',
    'ingestion/models.py',
    'ingestion/parsers/__init__.py',
    'ingestion/parsers/base.py',
    'ingestion/pipeline.py',
    'ingestion/storage.py',
    'market/__init__.py',
    'market/intelligence.py',
    'market/mappings.py',
    'market/models.py',
    'market/providers.py',
    'market/query.py',
    'market/reporting.py',
    'market/repository.py',
    'market/scryfall.py',
    'market/service.py',
    'production_evidence/__init__.py',
    'production_evidence/adapter.py',
    'production_evidence/automatic_updates.py',
    'production_evidence/bounded_promotion.py',
    'production_evidence/candidate_review.py',
    'production_evidence/identifier_resolution.py',
    'production_evidence/phase136_promotion.py',
    'production_evidence/promotion_readiness.py',
    'production_evidence/repository.py',
    'projection/__init__.py',
    'projection/engine.py',
    'projection/historical_evidence.py',
    'providers/__init__.py',
    'providers/mtgjson/__init__.py',
    'providers/mtgjson/execution.py',
    'providers/mtgjson/factual_retention.py',
    'providers/mtgjson/mapper.py',
    'providers/mtgjson/oracle_evidence.py',
    'providers/mtgjson/parser.py',
    'providers/mtgjson/private_import.py',
    'providers/mtgjson/private_policy.py',
    'providers/mtgjson/provider.py',
    'providers/mtgjson/reconciliation.py',
    'providers/mtgjson/streaming.py',
    'providers/mtgjson/validator.py',
    'query/__init__.py',
    'query/engine.py',
    'query/service.py',
    'reasoning/__init__.py',
    'reasoning/context.py',
    'reasoning/errors.py',
    'reasoning/models.py',
    'repository/__init__.py',
    'repository/canonical.py',
    'repository/canonical_compatibility.py',
    'repository/cards.py',
    'repository/evidence.py',
    'repository/factual_snapshot.py',
    'repository/legacy_profile.py',
    'repository/products.py',
    'repository/promotion.py',
    'repository/rule_research.py',
    'repository/rules.py',
    'repository/snapshots.py',
    'repository/sources.py',
    'schemas/__init__.py',
    'semantic/__init__.py',
    'semantic/engine.py',
    'semantic/models.py',
    'validation/__init__.py',
    'validation/json_schema.py',
)
_SCHEMA_DEPENDENCIES = (
    'schemas/v1/acquisition-manifest.schema.json',
    'schemas/v1/canonical-snapshot.schema.json',
    'schemas/v1/card-competitive-evidence.schema.json',
    'schemas/v1/card-deck-usage-evidence.schema.json',
    'schemas/v1/card-demand-evidence.schema.json',
    'schemas/v1/card-knowledge-fact.schema.json',
    'schemas/v1/card-knowledge-query.schema.json',
    'schemas/v1/card-value-explanation-v2.schema.json',
    'schemas/v1/card-value-explanation-v4.schema.json',
    'schemas/v1/card-value-explanation.schema.json',
    'schemas/v1/card.schema.json',
    'schemas/v1/collection-deck-analysis-input.schema.json',
    'schemas/v1/collection-deck-analysis-report.schema.json',
    'schemas/v1/component-valuation-input-v1.schema.json',
    'schemas/v1/contextual-card-comparison-v1.schema.json',
    'schemas/v1/dataset-identity.schema.json',
    'schemas/v1/decision-alternative-v1.schema.json',
    'schemas/v1/decision-analysis-v1.schema.json',
    'schemas/v1/decision-policy-v1.schema.json',
    'schemas/v1/decision-request-v1.schema.json',
    'schemas/v1/evidence-handoff.schema.json',
    'schemas/v1/evidence-manifest.schema.json',
    'schemas/v1/evidence-review-report.schema.json',
    'schemas/v1/evidence-sufficiency-report.schema.json',
    'schemas/v1/fixed-content-acquisition-evidence-review-v2.schema.json',
    'schemas/v1/fixed-content-acquisition-evidence-v1.schema.json',
    'schemas/v1/fixed-content-product-analysis-v1.schema.json',
    'schemas/v1/fixed-content-product-manifest-v1.schema.json',
    'schemas/v1/functional-role-candidate-v1.schema.json',
    'schemas/v1/knowledge-review-package.schema.json',
    'schemas/v1/normalized-candidate-artifact.schema.json',
    'schemas/v1/normalized-source-record.schema.json',
    'schemas/v1/parsed-record-artifact.schema.json',
    'schemas/v1/population-review-report.schema.json',
    'schemas/v1/portable-deck-investigation.schema.json',
    'schemas/v1/print-sheet.schema.json',
    'schemas/v1/printing.schema.json',
    'schemas/v1/private-factual-canonical-snapshot.schema.json',
    'schemas/v1/private-mtgjson-activation-plan-v2.schema.json',
    'schemas/v1/private-mtgjson-activation-plan.schema.json',
    'schemas/v1/private-mtgjson-factual-limited-report.schema.json',
    'schemas/v1/private-mtgjson-import-report.schema.json',
    'schemas/v1/private-mtgjson-oracle-import-report.schema.json',
    'schemas/v1/product-acquisition-offer-v1.schema.json',
    'schemas/v1/product.schema.json',
    'schemas/v1/promotion-audit.schema.json',
    'schemas/v1/provider-policy.schema.json',
    'schemas/v1/raw-snapshot.schema.json',
    'schemas/v1/real-card-rules-reasoning-input.schema.json',
    'schemas/v1/recommendation-v1.schema.json',
    'schemas/v1/release-catalog-reconciliation-report.schema.json',
    'schemas/v1/rule-claim-matrix.schema.json',
    'schemas/v1/slot.schema.json',
    'schemas/v1/source-record.schema.json',
    'schemas/v1/supplied-deck-consistency-input.schema.json',
    'schemas/v1/supplied-deck-consistency-report.schema.json',
    'schemas/v2/pack-definition.schema.json',
    'schemas/v2/print-sheet.schema.json',
    'schemas/v2/product-version.schema.json',
    'schemas/v2/product.schema.json',
    'schemas/v2/slot.schema.json',
    'schemas/v3/assertion.schema.json',
    'schemas/v3/card.schema.json',
    'schemas/v3/pack-definition.schema.json',
    'schemas/v3/partial-collation.schema.json',
    'schemas/v3/print-sheet.schema.json',
    'schemas/v3/printing.schema.json',
)
_EXTRA = ('card_intelligence/candidate_evidence_v2.py', 'card_intelligence/candidate_snapshot.py',
    'repository/snapshots.py', 'repository/legacy_profile.py',
    'providers/mtgjson/private_import.py', 'providers/mtgjson/reconciliation.py',
    'canonical/models.py', 'canonical/evidence.py', 'acquisition/knowledge.py',
    'dataset_import/framework.py', 'validation/__init__.py', 'validation/json_schema.py',
    'schemas/v1/private-mtgjson-factual-limited-report.schema.json',
    'schemas/v1/private-mtgjson-oracle-import-report.schema.json')


class CandidateEvidenceError(c.PilotError):
    def __init__(self, code, reason):
        self.code = code
        super().__init__(reason)


def require(condition, reason, code='IDENTITY_LINK_REFUSED'):
    if not condition:
        raise CandidateEvidenceError(code, reason)


def identity(domain, value):
    return c.identity(domain, value, 'id')


def dependency_inventory():
    """Finite native owners plus the pinned predecessor component interfaces."""
    names = sorted(set((*_ADMISSION, *abilities._CODE, *_EXTRA, *_IMPORT_DEPENDENCIES, *_SCHEMA_DEPENDENCIES,
        'schemas/__init__.py', 'schemas/v3/assertion.schema.json')))
    require(len(names) <= 384, 'dependency inventory exceeds bound', 'IMPLEMENTATION_MISMATCH')
    pins = {}
    total = 0
    for name in names:
        path = _ROOT/name
        require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 512*1024,
                'bounded packaged dependency required', 'IMPLEMENTATION_MISMATCH')
        with path.open('rb') as stream:
            raw = stream.read(512*1024+1)
        require(len(raw) <= 512*1024 and len(raw) == path.stat().st_size,
                'packaged dependency changed during bounded read', 'IMPLEMENTATION_MISMATCH')
        total += len(raw)
        require(total <= 8*1024**2, 'packaged dependencies exceed bound', 'IMPLEMENTATION_MISMATCH')
        pins[name] = hashlib.sha256(raw).hexdigest()
    return pins


def implementation_identity():
    return identity('candidate-snapshot-implementation-v1', dict(files=dependency_inventory()))


def candidate_publication_id(*, report_id, profile_id, artifact):
    """Pure inventory commitment, NOT a reader, permission or approval receipt.

    The host retains this from the actual native import result, independently of
    subsequently presented evidence. Oracle V1 has no durable publication marker.
    """
    require(all(type(x) is str and re.fullmatch(r'sha256:[0-9a-f]{64}', x)
                for x in (report_id, profile_id)), 'exact native identities required', 'INVALID_INPUT')
    require(type(artifact) is dict and set(artifact) == {'bytes', 'rows', 'sha256'}
        and type(artifact['bytes']) is int and 0 <= artifact['bytes'] <= 512*1024**2
        and type(artifact['rows']) is int and 0 <= artifact['rows'] <= 1_000_000
        and type(artifact['sha256']) is str and re.fullmatch(r'[0-9a-f]{64}', artifact['sha256']),
        'bounded native artifact pin required', 'INVALID_INPUT')
    return identity('mtgjson-candidate-publication-binding-v1', dict(report_id=report_id,
        profile_id=profile_id, artifact=dict(artifact)))


def _crosswalk(manifest, card_id, printing_id):
    rows = manifest['crosswalk']
    require(type(rows) is list and 0 < len(rows) <= 50, 'bounded reviewed crosswalk required')
    forward, reverse = {}, {}
    documents = {(d['entity_type'], d['record']['id']):d['record'] for d in manifest['documents']}
    for row in rows:
        require(type(row) is dict and set(row) == {'entity_type','canonical_identity','source_identity'},
                'closed reviewed mapping required')
        kind = row['entity_type']; target = row['canonical_identity']; source = row['source_identity']
        require(kind in ('card','printing') and all(type(x) is str and 0 < len(x) <= 256
                for x in (target,source)), 'exact namespaced identities required')
        require((kind,target) in documents and (kind,target) not in forward and (kind,source) not in reverse,
                'unique reviewed mapping and target required')
        forward[kind,target] = source; reverse[kind,source] = target
    require(set(forward) == set(documents), 'complete reviewed mapping required')
    require(('card',card_id) in forward and ('printing',printing_id) in forward,
            'selected identities absent from reviewed mapping')
    require(documents['printing',printing_id]['card_id'] == card_id, 'canonical parent mismatch')
    memberships = [x for x in manifest['evidence'] if x['printing_id'] == printing_id]
    require(len(memberships) == 1 and memberships[0]['card_id'] == card_id,
            'unique reviewed source membership required')
    return dict(canonical_card_id=card_id, canonical_printing_id=printing_id,
        provider_card_id=forward['card',card_id], provider_printing_id=forward['printing',printing_id],
        crosswalk_id=identity('reviewed-crosswalk-v1', dict(rows=rows))), memberships[0]


def _partition(report, membership):
    parts = [p for p in report['partition_inventory'] if p['ordinal'] == membership['partition']]
    require(len(parts) == 1 and type(membership['row']) is int and
            0 <= membership['row'] < parts[0]['rows'], 'exact factual partition/row required')
    return parts[0]


def _occurrence(row, mapping, membership, partition, release, manifest):
    require(row['evidence_id'] == 'sha256:'+oracle.digest({k:v for k,v in row.items() if k!='evidence_id'}),
            'native occurrence changed after verification')
    require(row['card_id'] == mapping['provider_card_id'] and
        row['printing_id'] == mapping['provider_printing_id'], 'provider parent relationship mismatch')
    require({k:row['source_release'][k] for k in _RELEASE} == release,
            'candidate source release mismatch')
    require(row['source_partition'] == partition['source_key'] and
        row['source_partition_sha256'] == partition['source_partition_sha256'] and
        row['source_row'] == membership['row'] and
        row['source_record_sha256'] == membership['source_record_sha256'],
        'candidate source occurrence mismatch')
    pointer = '/data/'+partition['source_key'].replace('~','~0').replace('/','~1')+'/cards/'+str(membership['row'])
    supports = [s for t in manifest['transformations'] for s in t['supports']
        if s['printing_id'] == mapping['canonical_printing_id']]
    require(supports and all(s['card_id'] == mapping['canonical_card_id'] and
        s['partition'] == membership['partition'] and s['row'] == membership['row'] and
        s['source_record_sha256'] == membership['source_record_sha256'] and
        s['source_record_pointer'] == pointer for s in supports), 'reviewed source support mismatch')
    text = row['text']
    require(text['source_field'] == 'text' and text['source_pointer'] == pointer+'/text',
            'candidate field ownership mismatch')


@dataclass(frozen=True, init=False)
class CandidateEvidenceInspector:
    _query: object
    _pins: dict
    _factual: Path
    _factual_profile: object
    _candidate: Path
    _candidate_profile: object
    _implementation: str
    _scope: str

    def _live(self, card_id, printing_id):
        query = self._query; pins = self._pins
        require(type(query) is CanonicalQueryEngine and type(query._catalog_attachment) is FactualSnapshotAttachment,
                'live native factual attachment required', 'ATTACHMENT_REFUSED')
        query.require_capability('factual_inspection')
        snapshot = query.snapshot(); binding = query.catalog_binding
        require(snapshot.snapshot_id == pins['query_id'] and binding['snapshot_id'] == pins['snapshot_id']
            and binding['manifest_id'] == pins['manifest_id'] and binding['authorization_scope'] == self._scope,
            'exact live snapshot and authority scope required', 'ATTACHMENT_REFUSED')
        facts = MechanicalCardIntelligence.inspect_canonical_facts(query,
            expected_query_snapshot_id=pins['query_id'], card_id=card_id, printing_id=printing_id)
        for kind, cid in (('card',card_id), ('printing',printing_id)):
            entity = query.entity(cid, entity_type=kind)
            require(entity.supersession_state == 'current', 'current canonical entities required')
        attachment = query._catalog_attachment
        manifest = attachment.read_json(attachment.root/'cohort.json')
        require(manifest['manifest_id'] == pins['manifest_id'], 'reviewed cohort pin mismatch')
        mapping, member = _crosswalk(manifest, card_id, printing_id)
        return binding, facts['inspection_id'], manifest, mapping, member

    def _factual_report(self, manifest):
        pins = self._pins; profile = self._factual_profile
        receipt = factual.verify_factual_publication(self._factual, profile=profile,
            expected_report_id=pins['factual_report_id'])
        report = factual._json_file(self._factual/'output/report.json', factual.MAX_REPORT_BYTES)
        require('sha256:'+factual.digest({k:v for k,v in report.items() if k!='report_id'}) ==
            report['report_id'] == pins['factual_report_id'], 'factual report changed during inspection')
        require(receipt['publication_id'] == pins['factual_publication_id'] == manifest['source']['publication_id']
            and report['report_id'] == manifest['source']['report_id'] and
            profile.receipt()['profile_id'] == manifest['source']['profile_id'] and
            json.loads(profile.release_json) == manifest['source']['release'], 'reviewed factual source mismatch')
        return report, receipt

    def _revalidate(self, inspection):
        """Close a fresh operation against live authority; not serialized intake."""
        binding, fact_id, manifest, mapping, member = self._live(
            inspection['request']['card_id'], inspection['request']['printing_id'])
        actual = (binding['snapshot_id'], binding['manifest_id'], binding['authorization_scope'],
            self._query.snapshot().snapshot_id, fact_id, manifest['source'], mapping, member)
        expected = (inspection['snapshot_id'], inspection['manifest_id'], inspection['admission_scope'],
            inspection['query_snapshot_id'], inspection['factual_inspection_id'],
            inspection['factual_source'], inspection['mapping'], inspection['membership'])
        require(stable(actual) == stable(expected), 'closing live authority or identity drift', 'ATTACHMENT_REFUSED')
        require(implementation_identity() == self._implementation == _IMPORTED_IMPLEMENTATION,
            'successor dependencies changed', 'IMPLEMENTATION_MISMATCH')

    def inspect(self, *, card_id, printing_id, evidence_id=None):
        try:
            request = json.loads(c.owned(dict(card_id=card_id, printing_id=printing_id,
                evidence_id=evidence_id), limit=8192))
            require(all(type(x) is str and 0 < len(x) <= 256 for x in (card_id,printing_id)),
                    'bounded canonical identities required', 'INVALID_INPUT')
            require(evidence_id is None or (type(evidence_id) is str and
                re.fullmatch(r'sha256:[0-9a-f]{64}', evidence_id)), 'exact occurrence pin required', 'INVALID_INPUT')
            require(implementation_identity() == self._implementation == _IMPORTED_IMPLEMENTATION,
                    'successor dependencies changed', 'IMPLEMENTATION_MISMATCH')
            before = self._live(card_id, printing_id)
            binding, fact_id, manifest, mapping, membership = before
            report, factual_receipt = self._factual_report(manifest)
            partition = _partition(report, membership)
            release = {k:manifest['source']['release'][k] for k in _RELEASE}
            require(release['provider'] == 'MTGJSON', 'unsupported candidate provider')
            profile = self._candidate_profile
            profile.require_inspection()  # Before any candidate publication read.
            require({k:json.loads(profile.release_json)[k] for k in _RELEASE} == release,
                    'independently selected candidate source mismatch')
            native = oracle.read_candidate_evidence(self._candidate, profile=profile,
                expected_report_id=self._pins['candidate_report_id'],
                card_id=mapping['provider_card_id'], printing_id=mapping['provider_printing_id'])
            candidate_report = factual._json_file(self._candidate/'report.json', oracle.MAX_REPORT_BYTES)
            require(candidate_report['report_id'] == self._pins['candidate_report_id'] ==
                'sha256:'+oracle.digest({k:v for k,v in candidate_report.items() if k!='report_id'}),
                'candidate report changed during inspection')
            publication = candidate_publication_id(report_id=native['report_id'],
                profile_id=native['source_use_profile_id'], artifact=candidate_report['artifacts']['oracle-evidence.jsonl'])
            require(publication == self._pins['candidate_publication_id'], 'candidate publication pin mismatch')
            rows = native['occurrences']
            for row in rows:
                _occurrence(row, mapping, membership, partition, release, manifest)
                require(row['source_use_profile_id'] == native['source_use_profile_id']
                    and row['notice_sha256'] == profile.notice_sha256
                    and row['provenance_sha256'] == profile.provenance_sha256
                    and row['canonical_admission'] == 'NOT_PERFORMED'
                    and row['semantic_authority'] == 'NOT_ESTABLISHED'
                    and row['current_oracle_verified'] is False and row['real_card_execution'] == 'BLOCKED',
                    'native occurrence scope/authority mismatch')
            chosen = [r for r in rows if evidence_id is None or r['evidence_id'] == evidence_id]
            require(evidence_id is None or len(chosen) == 1, 'selected candidate occurrence absent')
            selected = chosen[0] if len(chosen) == 1 else None
            status = ('WITHHELD' if native['status'] == 'WITHHELD' else 'AMBIGUOUS' if len(chosen)>1
                else 'EVIDENCE_UNRESOLVED' if selected is None else 'UNADMITTED_SOURCE_EVIDENCE')
            if selected is not None and (selected['candidate_status'] != 'UNADMITTED_SOURCE_EVIDENCE'
                or selected['conditions'] or selected['text']['status'] != 'SUPPLIED'
                or selected['text']['face_boundary'] != {'kind':'WHOLE_CARD','layout':'normal'}):
                status = 'WITHHELD' if native['status']=='WITHHELD' else 'EVIDENCE_UNRESOLVED'
            text = selected['text']['value'] if status == 'UNADMITTED_SOURCE_EVIDENCE' else None
            require(text is None or len(text.encode()) <= abilities.TEXT_BYTES,
                    'complete supplied field exceeds bound', 'RESOURCE_BUDGET')
            after = self._live(card_id, printing_id)
            require(stable(before) == stable(after), 'live identity or authority drift', 'ATTACHMENT_REFUSED')
            final_report, final_receipt = self._factual_report(after[2])
            require(stable((report,factual_receipt)) == stable((final_report,final_receipt)), 'factual publication drift')
            # Re-pin candidate controls after the native streamed artifact read.
            require(factual._json_file(self._candidate/'report.json', oracle.MAX_REPORT_BYTES) == candidate_report,
                    'candidate controls changed during inspection')
            selected_metadata = None
            if selected is not None:
                selected_metadata = {k:selected[k] for k in ('evidence_id','card_id','printing_id',
                    'source_release','source_partition','source_partition_sha256','source_row',
                    'source_record_sha256','provenance_sha256','notice_sha256','text','conditions','candidate_status')}
                selected_metadata = dict(selected_metadata, text={k:v for k,v in selected['text'].items() if k!='value'})
            body = dict(schema_version=VERSION, policy=POLICY, implementation_id=self._implementation,
                request=request, status=status, mapping=mapping, factual_inspection_id=fact_id,
                identity_namespaces=dict(canonical='ADMITTED_CANONICAL_V3',
                    selected_occurrence='MTGJSON_PROVIDER_CARD_REFERENCE_AND_PRINTING_UUID'),
                snapshot_id=binding['snapshot_id'], manifest_id=binding['manifest_id'], query_snapshot_id=self._pins['query_id'],
                admission_scope=binding['authorization_scope'], factual_source=manifest['source'],
                candidate_source=dict(report_id=native['report_id'], profile_id=native['source_use_profile_id'],
                    publication_id=publication, artifact=candidate_report['artifacts']['oracle-evidence.jsonl']),
                source_release=release, partition=partition, membership=membership,
                occurrence_ids=[r['evidence_id'] for r in rows], selected_occurrence=selected_metadata,
                conditions=sorted({condition for r in rows for condition in r['conditions']}),
                text=text, authority=dict(abilities.v1._AUTHORITY))
            self._revalidate(body)
            return c.ReviewDocument._verified(c.seal(VERSION, body, 'inspection_id'), limit=REPORT_BYTES)
        except CandidateEvidenceError: raise
        except (ValueError,OSError,KeyError,TypeError,AttributeError,RecursionError,UnicodeError) as error:
            raise CandidateEvidenceError(getattr(error,'code','EVIDENCE_REFUSED'),
                'native factual/candidate verification refused') from None

    def replay(self, raw, *, expected_inspection_id):
        try:
            value = c.parse_json(raw, limit=REPORT_BYTES)
            require(type(expected_inspection_id) is str and value['inspection_id'] == expected_inspection_id,
                    'independently retained inspection pin required', 'REPORT_ID_MISMATCH')
            result = self.inspect(**value['request'])
            c.exact(value, result.to_dict(), limit=REPORT_BYTES)
            return result
        except CandidateEvidenceError: raise
        except (ValueError,KeyError,TypeError):
            raise CandidateEvidenceError('INVALID_REPORT', 'fresh evidence linkage does not reproduce') from None


def load_candidate_evidence_inspector(query, *, expected_query_snapshot_id, expected_snapshot_id,
        expected_manifest_id, factual_publication, factual_profile, expected_factual_report_id,
        expected_factual_publication_id, candidate_directory, candidate_profile,
        expected_candidate_report_id, expected_candidate_publication_id, expected_authorization_scope='production'):
    result = object.__new__(CandidateEvidenceInspector)
    require(type(factual_profile) is factual.PrivateResearchProfile and
        type(candidate_profile) is factual.PrivateResearchProfile,
        'native trusted-host profiles required', 'INVALID_INPUT')
    pins = dict(query_id=expected_query_snapshot_id, snapshot_id=expected_snapshot_id,
        manifest_id=expected_manifest_id, factual_report_id=expected_factual_report_id,
        factual_publication_id=expected_factual_publication_id, candidate_report_id=expected_candidate_report_id,
        candidate_publication_id=expected_candidate_publication_id)
    require(all(type(x) is str and re.fullmatch(r'sha256:[0-9a-f]{64}',x) for x in pins.values()),
            'independent exact native pins required', 'INVALID_INPUT')
    require(expected_authorization_scope in ('production','isolated-test'), 'exact authority scope required','INVALID_INPUT')
    for name,value in (('_query',query),('_pins',pins),('_factual',Path(factual_publication).absolute()),
        ('_factual_profile',factual_profile),('_candidate',Path(candidate_directory).absolute()),
        ('_candidate_profile',candidate_profile),('_implementation',implementation_identity()),
        ('_scope',expected_authorization_scope)):
        object.__setattr__(result,name,value)
    require(result._implementation == _IMPORTED_IMPLEMENTATION, 'packaged dependencies changed', 'IMPLEMENTATION_MISMATCH')
    return result


_IMPORTED_IMPLEMENTATION = implementation_identity()
