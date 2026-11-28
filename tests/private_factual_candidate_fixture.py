"""Original source shared by separately permissioned native fixture imports."""
import json
from pathlib import Path

from canonical_import.mtgjson_factual import prepare_cohort
from card_intelligence.candidate_evidence_v2 import candidate_publication_id, load_candidate_evidence_inspector
from card_intelligence.candidate_snapshot import load_candidate_snapshot_interpreter
from production_evidence.automatic_updates import IsolatedAdmissionTestBoundary
from providers.mtgjson.private_import import import_private_release
from providers.mtgjson.private_policy import (PrivateResearchProfile,SourceUseBasis,LIMITED_OPERATIONS,
    ORACLE_RETENTION,ORACLE_OPERATION,ORACLE_INSPECTION,digest)
from query import CanonicalQueryEngine
from repository.factual_snapshot import admit_factual_cohort,attach_factual_snapshot
from factual_admission_fixture import Fixture,document,row,card_key,print_key,NOTICE

ROOT=Path(__file__).parents[1]
P='{T}: Add {G}.'
Q='{T}: Add {C}{C}.'


class SnapshotFixture:
    def __init__(self,temporary,*,change=None):
        self.root=Path(temporary.name)
        doc=document()
        doc['data']['FJA']['cards'].append(row(8,6,'Original Angular Marker',6))
        for part in doc['data'].values():
            for item in part['cards']:
                key=item['identifiers']['scryfallOracleId']
                item['text']={card_key(1):P,card_key(2):P+'\n'+Q,
                    card_key(5):P+'\n{T}: Observe αβ.\n'+Q,
                    card_key(6):P+'\nActivate only with an unreviewed condition.'}.get(key,P)
        if change:change(doc)
        self.factual=Fixture(self.root,source_document=doc)
        self.assessment=self.factual.assess()
        self.manifest=prepare_cohort(self.assessment,['existing-receiver',card_key(2),card_key(5),card_key(6)],
            expected_assessment_id=self.assessment.report['assessment_id'])
        self.boundary=IsolatedAdmissionTestBoundary(temporary)
        self.publication=admit_factual_cohort(self.assessment,self.manifest,self.root,
            expected_manifest_id=self.manifest['manifest_id'],review_boundary=self.boundary)
        self.attachment=attach_factual_snapshot(self.publication,expected_snapshot_id=self.publication.receipt['snapshot_id'])
        self.query=CanonicalQueryEngine.from_attachment(self.attachment)
        release=json.loads(self.factual.profile.release_json)
        self.oracle_profile=PrivateResearchProfile.for_release(release,
            provenance_sha256=self.factual.profile.provenance_sha256,notice_sha256=digest(NOTICE),
            bases=(SourceUseBasis('original-candidate-authorship',digest(NOTICE),'PROJECT_AUTHORSHIP',
                'COMPLETE_ARTIFACT',(*LIMITED_OPERATIONS,ORACLE_OPERATION,ORACLE_INSPECTION),'SUPPORTED'),),
            material='ORIGINAL_PROJECT_FIXTURE',internal_decision_reference='original-candidate-fixture-only',
            retention_profile=ORACLE_RETENTION,retention_mode='limited-retention')
        self.oracle_workspace=self.root/'candidate-import'
        self.oracle_report=import_private_release(self.factual.source,self.oracle_workspace,
            profile=self.oracle_profile,provenance=self.factual.provenance,notice=self.factual.notice)
        candidate_pin=candidate_publication_id(report_id=self.oracle_report['report_id'],
            profile_id=self.oracle_profile.receipt()['profile_id'],artifact=self.oracle_report['artifacts']['oracle-evidence.jsonl'])
        self.controls=dict(expected_query_snapshot_id=self.query.snapshot().snapshot_id,expected_authorization_scope='isolated-test',
            expected_snapshot_id=self.publication.receipt['snapshot_id'],expected_manifest_id=self.manifest['manifest_id'],
            factual_publication=self.factual.publication,factual_profile=self.factual.profile,
            expected_factual_report_id=self.factual.report['report_id'],expected_factual_publication_id=self.factual.receipt['publication_id'],
            candidate_directory=self.oracle_workspace/'output',candidate_profile=self.oracle_profile,
            expected_candidate_report_id=self.oracle_report['report_id'],expected_candidate_publication_id=candidate_pin)

    def inspector(self,**changes):
        return load_candidate_evidence_inspector(self.query,**dict(self.controls,**changes))

    def consumer(self,**changes):
        return load_candidate_snapshot_interpreter(self.query,review_root=ROOT/'reference-reviews',
            **dict(self.controls,**changes))


def request(card='existing-receiver',printing='existing-receiver-print',*,mode='WHOLE_FIELD',reasoning=None):
    return dict(mode=mode,card_id=card,printing_id=printing,evidence_id=None,reasoning=reasoning)
