"""Native source/admission/evidence/interpretation vertical; original data only."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from contextlib import contextmanager,ExitStack

from card_intelligence import candidate_evidence_v2 as evidence
from card_intelligence import candidate_snapshot as api
from card_intelligence import candidate_mana as mana
from card_intelligence import candidate_abilities as abilities
from card_intelligence.mechanics import MechanicalCardIntelligence,MechanicalEvidenceError
from card_intelligence.rules_reasoning import load_rules_reasoner,CONTEXT_ID
from card_rules_pilot import contract as c
from canonical_import.mtgjson_factual import engine_binding
from canonical_import.mtgjson_factual import stable,identity as factual_identity
from providers.mtgjson.private_policy import ORACLE_INSPECTION,ORACLE_OPERATION,canonical,digest
from repository.factual_snapshot import attach_factual_snapshot,reopen_factual_snapshot
from query import CanonicalQueryEngine
from private_factual_candidate_fixture import SnapshotFixture,request,card_key,print_key,ROOT,P,Q
from test_candidate_abilities import hypothesis


class PrivateFactualCandidateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.fixture=SnapshotFixture(self.temp);self.consumer=self.fixture.consumer()

    def test_native_whole_field_differing_ids_and_independent_publications(self):
        f=self.fixture
        original={p:p.read_bytes() for p in f.publication.root.rglob('*') if p.is_file()}
        with patch.object(MechanicalCardIntelligence,'_load_source',side_effect=AssertionError('blocked reader')):
            result=self.consumer.assess(request()).to_dict()
        self.assertEqual(result['status'],'SUPPORTED_COMPLETE')
        mapping=result['inspection']['mapping']
        self.assertEqual(mapping['canonical_card_id'],'existing-receiver')
        self.assertEqual(mapping['provider_card_id'],card_key(1))
        self.assertEqual(mapping['canonical_printing_id'],'existing-receiver-print')
        self.assertEqual(mapping['provider_printing_id'],print_key(1))
        self.assertNotEqual(result['inspection']['candidate_source']['publication_id'],result['inspection']['factual_source']['publication_id'])
        self.assertEqual(result['segments'][0]['proposal']['written_characteristics']['effect']['symbols'][0]['quantity'],1)
        self.assertEqual(result['field']['value'],P)
        self.assertEqual(original,{p:p.read_bytes() for p in f.publication.root.rglob('*') if p.is_file()})
        self.assertEqual(result['inspection']['admission_scope'],'isolated-test')

    def test_equal_ids_still_have_reviewed_crosswalk_and_native_multiple_abilities(self):
        result=self.consumer.assess(request(card_key(2),print_key(3),mode='SEGMENTED')).to_dict()
        mapping=result['inspection']['mapping']
        self.assertEqual(mapping['canonical_card_id'],mapping['provider_card_id'])
        self.assertTrue(mapping['crosswalk_id'].startswith('sha256:'))
        self.assertEqual(len(result['segments']),2)
        self.assertEqual(''.join(r['value'] for r in result['regions']),P+'\n'+Q)
        self.assertNotEqual(*[s['segment_id'] for s in result['segments']])
        native=self.consumer.assess(request(card_key(2),print_key(3),mode='SEGMENTED',reasoning=hypothesis(result))).to_dict()
        self.assertEqual(native['native_conditional_reasoning']['input']['scenario_id'],result['segments'][0]['segment_id'])
        self.assertEqual(native['native_conditional_reasoning']['decision'],'PAYMENT_TIMING_EXCEPTION_APPLIES')
        reasoner=load_rules_reasoner(review_root=ROOT/'reference-reviews',expected_context_id=CONTEXT_ID)
        self.assertEqual(reasoner.assess(native['native_conditional_reasoning']['input']).to_dict(),native['native_conditional_reasoning'])

    def test_existing_parent_new_printing_and_complete_dependency_group(self):
        self.assertEqual(len(self.fixture.query.related('existing-receiver','card_printings')),2)
        result=self.consumer.assess(request('existing-receiver',print_key(2))).to_dict()
        self.assertEqual(result['inspection']['mapping']['provider_card_id'],card_key(1))
        self.assertEqual(result['inspection']['mapping']['provider_printing_id'],print_key(2))
        self.assertEqual(result['inspection']['membership']['card_id'],'existing-receiver')

    def test_original_utf8_opaque_remainder_and_uncertain_boundaries(self):
        result=self.consumer.assess(request(card_key(5),print_key(7),mode='SEGMENTED')).to_dict()
        self.assertEqual(result['status'],'PARTIAL_SEGMENTATION')
        self.assertEqual(len(result['segments']),1)
        self.assertIsNone(result['coverage']['total_ability_count'])
        self.assertIn('αβ',result['regions'][-1]['value'])
        self.assertTrue(result['regions'][-1]['value'].endswith(Q))
        self.assertEqual(''.join(r['value'] for r in result['regions']),result['field']['value'])
        uncertain=self.consumer.assess(request(card_key(6),print_key(8),mode='SEGMENTED')).to_dict()
        self.assertEqual(uncertain['status'],'UNRESOLVED');self.assertEqual(uncertain['segments'],[])
        wrong=hypothesis(result);wrong['segment_id']='sha256:'+'0'*64
        with self.assertRaises(evidence.CandidateEvidenceError):
            self.consumer.assess(request(card_key(6),print_key(8),mode='SEGMENTED',reasoning=wrong))

    def test_whole_field_mode_does_not_expose_multi_ability_proposals(self):
        result=self.consumer.assess(request(card_key(2),print_key(3))).to_dict()
        self.assertIsNone(result['whole_field_result']['proposal']);self.assertEqual(result['segments'],[])
        self.assertEqual(''.join(r['value'] for r in result['regions']),result['field']['value'])

    def test_fresh_evidence_and_successor_replay(self):
        r=self.consumer.assess(request());self.assertEqual(r.to_json(),self.consumer.assess(request()).to_json())
        with patch.object(evidence.CandidateEvidenceInspector,'inspect',wraps=self.consumer._inspector.inspect) as inspected:
            self.assertEqual(self.consumer.replay(r.to_json().encode(),expected_report_id=r.to_dict()['report_id']).to_dict(),r.to_dict())
            self.assertEqual(inspected.call_count,1)
        inspection=self.fixture.inspector().inspect(card_id='existing-receiver',printing_id='existing-receiver-print')
        self.assertEqual(self.fixture.inspector().replay(inspection.to_json().encode(),expected_inspection_id=inspection.to_dict()['inspection_id']).to_dict(),inspection.to_dict())

    def test_all_predecessor_bindings_and_legacy_refusal_unchanged(self):
        self.assertEqual(len(engine_binding()),12)
        f=self.fixture
        with self.assertRaises(MechanicalEvidenceError):
            MechanicalCardIntelligence.inspect_mtgjson_candidate(f.query,
                expected_query_snapshot_id=f.query.snapshot().snapshot_id,card_id=card_key(2),printing_id=print_key(3),
                evidence_directory=f.oracle_workspace/'output',profile=f.oracle_profile,expected_report_id=f.oracle_report['report_id'])
        self.assertEqual(evidence._ADMISSION,tuple(engine_binding()))
        self.assertTrue(set(abilities._CODE)<=set(evidence.dependency_inventory()))

    def test_authority_remains_pending_and_native_state_unknowns(self):
        first=self.consumer.assess(request()).to_dict()
        r=self.consumer.assess(request(reasoning=hypothesis(first))).to_dict()
        self.assertEqual(r['authority'],mana._AUTHORITY)
        self.assertEqual(r['authority']['review_status'],'requires_review')
        self.assertEqual(r['authority']['actual_mana_output'],'UNKNOWN')
        self.assertFalse(r['authority']['game_actions_performed'])
        self.assertEqual(r['coverage']['card_mechanical_completeness'],'NOT_ESTABLISHED')
        for segment in r['segments']:
            self.assertEqual(segment['review_criteria']['interpretation_review_status'],'requires_review')


class PrivateFactualCandidateAdversarialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.fixture=SnapshotFixture(cls.temp)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def setUp(self):
        self.f=self.fixture;self.consumer=self.f.consumer()

    @contextmanager
    def changed_file(self,path,value):
        original=path.read_bytes()
        try:
            path.write_bytes(value);yield
        finally:path.write_bytes(original)

    def refuse(self,consumer=None,req=None):
        with self.assertRaises(evidence.CandidateEvidenceError):
            (consumer or self.consumer).assess(req or request())

    def test_closed_crosswalk_missing_ambiguous_conflicting_and_name_only_mappings(self):
        baseline=self.f.manifest
        def missing(m):m['crosswalk'][:]=[r for r in m['crosswalk'] if r['canonical_identity']!='existing-receiver']
        def duplicate(m):m['crosswalk'].append(deepcopy(m['crosswalk'][0]))
        def collide(m):
            cards=[r for r in m['crosswalk'] if r['entity_type']=='card'];cards[1]['source_identity']=cards[0]['source_identity']
        def unknown(m):m['crosswalk'][0]['canonical_identity']='same-name-is-not-an-identity'
        def foreign(m):m['crosswalk'][0]['entity_type']='identifier'
        def name(m):m['crosswalk'][0]['name']='Original Brass Receiver'
        for change in (missing,duplicate,collide,unknown,foreign,name):
            with self.subTest(change=change.__name__):
                m=deepcopy(baseline);change(m)
                with self.assertRaises(evidence.CandidateEvidenceError):evidence._crosswalk(m,'existing-receiver','existing-receiver-print')
        with self.assertRaises(evidence.CandidateEvidenceError):
            evidence._crosswalk(baseline,'existing-receiver',print_key(3))

    def test_equal_identifier_strings_without_mapping_are_not_authority(self):
        m=deepcopy(self.f.manifest);m['crosswalk']=[r for r in m['crosswalk'] if r['canonical_identity']!=card_key(2)]
        with self.assertRaises(evidence.CandidateEvidenceError):evidence._crosswalk(m,card_key(2),print_key(3))

    def test_exact_provider_parent_release_partition_row_record_and_field_checks(self):
        f=self.f;mapping,member=evidence._crosswalk(f.manifest,'existing-receiver','existing-receiver-print')
        part=evidence._partition(f.factual.report,member);release={k:f.manifest['source']['release'][k] for k in evidence._RELEASE}
        raw=evidence.oracle.read_candidate_evidence(f.oracle_workspace/'output',profile=f.oracle_profile,
            expected_report_id=f.oracle_report['report_id'],card_id=card_key(1),printing_id=print_key(1))['occurrences'][0]
        changes=[('card_id',card_key(2)),('printing_id',print_key(3)),('source_partition','FJB'),
            ('source_partition_sha256','0'*64),('source_row',99),('source_record_sha256','0'*64)]
        for key,value in changes:
            with self.subTest(key=key):
                item=deepcopy(raw);item[key]=value;item['evidence_id']='sha256:'+digest({k:v for k,v in item.items() if k!='evidence_id'})
                with self.assertRaises(evidence.CandidateEvidenceError):evidence._occurrence(item,mapping,member,part,release,f.manifest)
        for key in ('version','date','artifact_sha256','provider','release_id'):
            item=deepcopy(raw);item['source_release'][key]='changed';item['evidence_id']='sha256:'+digest({k:v for k,v in item.items() if k!='evidence_id'})
            with self.subTest(release=key),self.assertRaises(evidence.CandidateEvidenceError):
                evidence._occurrence(item,mapping,member,part,release,f.manifest)
        for key,value in (('source_pointer','/data/FJA/cards/99/text'),('source_field','flavorText')):
            item=deepcopy(raw);item['text'][key]=value;item['evidence_id']='sha256:'+digest({k:v for k,v in item.items() if k!='evidence_id'})
            with self.subTest(field=key),self.assertRaises(evidence.CandidateEvidenceError):
                evidence._occurrence(item,mapping,member,part,release,f.manifest)

    def test_wrong_canonical_relationships_refuse_before_candidate_reads(self):
        with patch.object(evidence.oracle,'read_candidate_evidence',side_effect=AssertionError('candidate read forbidden')):
            for req in (request('existing-receiver',print_key(3)),request(card_key(1),print_key(1)),
                        request('Original Brass Receiver','existing-receiver-print')):
                self.refuse(req=req)

    def test_all_independent_identity_pins_are_required(self):
        for name in self.f.controls:
            if name.startswith('expected_') and name!='expected_authorization_scope':
                with self.subTest(pin=name):self.refuse(self.f.consumer(**{name:'sha256:'+'0'*64}))

    def test_factual_profile_and_oracle_profile_cannot_substitute(self):
        self.refuse(self.f.consumer(factual_profile=self.f.oracle_profile))
        self.refuse(self.f.consumer(candidate_profile=self.f.factual.profile))
        for key in ('factual_profile','candidate_profile'):
            with self.assertRaises(evidence.CandidateEvidenceError):self.f.consumer(**{key:{'approved':True}})
        class FakeProfile:
            def require_inspection(self):raise AssertionError('arbitrary profile callback executed')
        with self.assertRaises(evidence.CandidateEvidenceError):self.f.consumer(candidate_profile=FakeProfile())

    def test_missing_operation_permission_refuses_before_candidate_reader(self):
        for operation in (ORACLE_INSPECTION,ORACLE_OPERATION):
            basis=self.f.oracle_profile.bases[0]
            profile=replace(self.f.oracle_profile,bases=(replace(basis,operations=tuple(x for x in basis.operations if x!=operation)),))
            with self.subTest(operation=operation),patch.object(evidence.oracle,'read_candidate_evidence',side_effect=AssertionError('unauthorized read')):
                self.refuse(self.f.consumer(candidate_profile=profile))
        basis=self.f.factual.profile.bases[0]
        profile=replace(self.f.factual.profile,bases=(replace(basis,operations=tuple(x for x in basis.operations if x!='PRIVATE_REPORTS')),))
        self.refuse(self.f.consumer(factual_profile=profile))

    def test_cross_release_profile_cannot_select_another_artifact(self):
        for key,value in (('artifact_sha256','0'*64),('version','5.3.0+other')):
            release=json.loads(self.f.oracle_profile.release_json);release[key]=value
            self.refuse(self.f.consumer(candidate_profile=replace(self.f.oracle_profile,release_json=canonical(release))))

    def test_unavailable_factual_publication_refuses_without_archive_fallback(self):
        root=self.f.factual.publication;hidden=root.with_name('temporarily-unavailable-factual')
        root.rename(hidden)
        try:self.refuse()
        finally:hidden.rename(root)

    def test_factual_artifacts_notice_provenance_and_report_tampering_refuse(self):
        for name in ('assertions.jsonl','report.json','notice.txt','provenance.json'):
            path=self.f.factual.publication/'output'/name
            with self.subTest(name=name),self.changed_file(path,path.read_bytes()+b' '):
                if name=='report.json':
                    item=json.loads(path.read_bytes());item['total_source_rows']+=1
                    item['report_id']='sha256:'+digest({k:v for k,v in item.items() if k!='report_id'})
                    path.write_text(canonical(item))
                self.refuse()

    def test_native_canonical_report_identity_ignores_only_json_formatting(self):
        original=self.consumer.assess(request()).to_dict()
        for path in (self.f.factual.publication/'output/report.json',self.f.oracle_workspace/'output/report.json'):
            with self.changed_file(path,path.read_bytes()+b' \n'):
                self.assertEqual(original,self.consumer.assess(request()).to_dict())

    def test_candidate_artifact_and_coherently_rehashed_report_keep_independent_pins(self):
        for name in ('oracle-evidence.jsonl','report.json'):
            path=self.f.oracle_workspace/'output'/name
            with self.subTest(name=name),self.changed_file(path,path.read_bytes()+b' '):
                # Noncanonical report whitespace alone does not alter the native
                # semantic report pin; replace a value in that report as well.
                if name=='report.json':
                    item=json.loads(path.read_bytes());item['total_source_rows']+=1
                    item['report_id']='sha256:'+digest({k:v for k,v in item.items() if k!='report_id'})
                    path.write_text(canonical(item))
                self.refuse()

    def test_crosswalk_manifest_tampering_cannot_inherit_live_snapshot(self):
        path=self.f.publication.root/'cohort.json';m=deepcopy(self.f.manifest)
        m['crosswalk'][0]['source_identity']=card_key(99)
        with self.changed_file(path,(stable(m)+'\n').encode()):self.refuse()

    def test_coherently_rehashed_snapshot_cannot_inherit_approval_or_pins(self):
        f=self.f;m=deepcopy(f.manifest);m['crosswalk'][0]['source_identity']=card_key(99)
        m['manifest_id']=factual_identity({k:v for k,v in m.items() if k!='manifest_id'});raw=(stable(m)+'\n').encode()
        receipt=f.publication.receipt;receipt['manifest_id']=m['manifest_id']
        receipt['files']['cohort.json']=dict(bytes=len(raw),sha256=evidence.hashlib.sha256(raw).hexdigest())
        receipt['snapshot_id']=factual_identity({k:v for k,v in receipt.items() if k!='snapshot_id'})
        with self.changed_file(f.publication.root/'cohort.json',raw),self.changed_file(f.publication.root/'publication.json',(stable(receipt)+'\n').encode()):self.refuse()

    def test_withdrawn_live_authority_refuses_before_evidence_read(self):
        with (patch.object(type(self.f.boundary),'authorize',side_effect=ValueError('withdrawn')),
            patch.object(evidence.oracle,'read_candidate_evidence',side_effect=AssertionError('read after revocation'))):
            self.refuse()

    def test_authority_withdrawal_during_native_evidence_inspection_refuses(self):
        active={'revoked':False};original_authorize=type(self.f.boundary).authorize;original_read=evidence.oracle.read_candidate_evidence
        def authorize(boundary,bindings):
            if active['revoked']:raise ValueError('withdrawn')
            return original_authorize(boundary,bindings)
        def read(*args,**kwargs):
            result=original_read(*args,**kwargs);active['revoked']=True;return result
        with patch.object(type(self.f.boundary),'authorize',new=authorize),patch.object(evidence.oracle,'read_candidate_evidence',new=read):self.refuse()

    def test_withdrawal_during_closing_factual_verification_refuses(self):
        active={'revoked':False,'reads':0};original_authorize=type(self.f.boundary).authorize
        original_verify=evidence.factual.verify_factual_publication
        def authorize(boundary,bindings):
            if active['revoked']:raise ValueError('withdrawn')
            return original_authorize(boundary,bindings)
        def verify(*args,**kwargs):
            result=original_verify(*args,**kwargs);active['reads']+=1
            if active['reads']==2:active['revoked']=True
            return result
        with patch.object(type(self.f.boundary),'authorize',new=authorize),patch.object(evidence.factual,'verify_factual_publication',new=verify):self.refuse()

    def test_withdrawal_during_native_reasoning_refuses_successor_result(self):
        first=self.consumer.assess(request()).to_dict();active={'revoked':False}
        original_authorize=type(self.f.boundary).authorize;original_reason=abilities._reason
        def authorize(boundary,bindings):
            if active['revoked']:raise ValueError('withdrawn')
            return original_authorize(boundary,bindings)
        def reason(*args,**kwargs):
            result=original_reason(*args,**kwargs);active['revoked']=True;return result
        with patch.object(type(self.f.boundary),'authorize',new=authorize),patch.object(abilities,'_reason',new=reason):
            self.refuse(req=request(reasoning=hypothesis(first)))

    def test_query_snapshot_drift_during_inspection_refuses(self):
        original_read=evidence.oracle.read_candidate_evidence;old=self.f.query._snapshot_id
        def read(*args,**kwargs):
            result=original_read(*args,**kwargs);self.f.query._snapshot_id='sha256:'+'0'*64;return result
        try:
            with patch.object(evidence.oracle,'read_candidate_evidence',new=read):self.refuse()
        finally:self.f.query._snapshot_id=old

    def test_attachment_substitution_during_inspection_refuses(self):
        other=attach_factual_snapshot(self.f.publication,expected_snapshot_id=self.f.publication.receipt['snapshot_id'])
        original_read=evidence.oracle.read_candidate_evidence;old=self.f.query._catalog_attachment
        def read(*args,**kwargs):
            result=original_read(*args,**kwargs);self.f.query._catalog_attachment=other;return result
        try:
            with patch.object(evidence.oracle,'read_candidate_evidence',new=read):self.refuse()
        finally:self.f.query._catalog_attachment=old

    def test_canonical_parent_file_drift_during_inspection_refuses(self):
        path=self.f.publication.root/'data/canonical/games/magic/printings/existing-receiver-print/printing.json'
        original=path.read_bytes();item=json.loads(original);item['card_id']=card_key(2);original_read=evidence.oracle.read_candidate_evidence
        def read(*args,**kwargs):
            result=original_read(*args,**kwargs);path.write_text(stable(item));return result
        try:
            with patch.object(evidence.oracle,'read_candidate_evidence',new=read):self.refuse()
        finally:path.write_bytes(original)

    def test_serialized_attachment_and_test_authority_are_not_production(self):
        controls=dict(self.f.controls);controls.pop('expected_authorization_scope')
        self.refuse(api.load_candidate_snapshot_interpreter(self.f.query,review_root=ROOT/'reference-reviews',**controls))
        fake=self.f.query.catalog_binding
        self.refuse(api.load_candidate_snapshot_interpreter(fake,review_root=ROOT/'reference-reviews',**self.f.controls))

    def test_native_withholding_and_unresolved_face_cannot_be_overridden(self):
        original=evidence.oracle.read_candidate_evidence
        def modified(*args,**kwargs):
            result=original(*args,**kwargs);item=result['occurrences'][0]
            item['text']['face_boundary']={'kind':'UNRESOLVED'}
            item['evidence_id']='sha256:'+digest({k:v for k,v in item.items() if k!='evidence_id'})
            return result
        with patch.object(evidence.oracle,'read_candidate_evidence',new=modified):
            result=self.consumer.assess(request()).to_dict()
        self.assertEqual(result['status'],'EVIDENCE_UNRESOLVED');self.assertEqual(result['segments'],[])

    def test_interpretation_scope_and_sibling_traits_are_not_manufactured(self):
        req=request(card_key(2),print_key(3),mode='SEGMENTED');result=self.consumer.assess(req).to_dict()
        for change in ('missing-scope','sibling-traits','wrong-segment'):
            reason=hypothesis(result)
            if change=='missing-scope':reason['scope_assumption']=None
            elif change=='sibling-traits':reason['characteristics']['potential_mana']='YES'
            else:reason['segment_id']='sha256:'+'0'*64
            with self.subTest(change=change):self.refuse(req=dict(req,reasoning=reason))

    def test_same_ability_native_repeat_and_unknowns_preserved(self):
        first=self.consumer.assess(request()).to_dict();reason=hypothesis(first)
        reason['state']['same_ability_unresolved']='YES'
        result=self.consumer.assess(request(reasoning=reason)).to_dict()
        self.assertEqual(result['native_conditional_reasoning']['decision'],'SAME_ABILITY_REACTIVATION_PROHIBITED')
        self.assertEqual(result['authority']['actual_mana_output'],'UNKNOWN')
        self.assertEqual(result['authority']['legal_activation'],'NOT_ESTABLISHED')

    def test_replay_freshly_revalidates_live_source_and_authority(self):
        report=self.consumer.assess(request());pin=report.to_dict()['report_id']
        with patch.object(type(self.f.boundary),'authorize',side_effect=ValueError('withdrawn')):
            with self.assertRaises(evidence.CandidateEvidenceError):self.consumer.replay(report.to_json().encode(),expected_report_id=pin)
        path=self.f.factual.publication/'output/assertions.jsonl'
        with self.changed_file(path,path.read_bytes()+b' '),self.assertRaises(evidence.CandidateEvidenceError):
            self.consumer.replay(report.to_json().encode(),expected_report_id=pin)

    def test_coherently_rehashed_proposals_spans_segments_links_and_native_results_refuse(self):
        req=request(card_key(2),print_key(3),mode='SEGMENTED');first=self.consumer.assess(req).to_dict()
        original=self.consumer.assess(dict(req,reasoning=hypothesis(first))).to_dict()
        def proposal(x):x['segments'][0]['proposal']['written_characteristics']['effect']['symbols'][0]['quantity']=8
        def segment(x):x['segments'][0]['segment_id']='sha256:'+'0'*64
        def span(x):x['segments'][0]['proposal']['spans']['cost']['end']+=1
        def mapping(x):x['inspection']['mapping']['provider_card_id']=card_key(99)
        def face(x):x['inspection']['selected_occurrence']['text']['face_boundary']={'kind':'UNRESOLVED'}
        def native(x):x['native_conditional_reasoning']['decision']='UNSUPPORTED_AFFIRMATIVE_RESULT'
        def premises(x):x['request']['reasoning']['state']['priority']='YES'
        def authority(x):x['authority']['semantic_authority']='ACCEPTED'
        for mutate in (proposal,segment,span,mapping,face,native,premises,authority):
            item=deepcopy(original);mutate(item);item=c.seal(api.VERSION,item,'report_id')
            with self.subTest(mutate=mutate.__name__),self.assertRaises(evidence.CandidateEvidenceError):
                self.consumer.replay(c.canonical(item),expected_report_id=item['report_id'])
        with self.assertRaises(evidence.CandidateEvidenceError):
            self.consumer.replay(c.canonical(original),expected_report_id='sha256:'+'0'*64)

    def test_coverage_and_coverage_replay_are_explicit_bounded_and_recomputed(self):
        requests=[request(),request(card_key(2),print_key(3),mode='SEGMENTED'),request('missing','missing')]
        result=self.consumer.assess_many(requests)
        self.assertEqual(result.to_dict()['evaluated_requests'],3)
        self.assertEqual(result.to_dict()['counts']['REFUSED'],1)
        self.assertEqual(self.consumer.replay_coverage(result.to_json().encode(),expected_report_id=result.to_dict()['report_id']).to_dict(),result.to_dict())
        changed=result.to_dict();changed['counts']['REFUSED']=0;changed=c.seal(changed['schema_version'],changed,'report_id')
        with self.assertRaises(evidence.CandidateEvidenceError):self.consumer.replay_coverage(c.canonical(changed),expected_report_id=changed['report_id'])

    def test_closed_request_and_independent_byte_count_budgets(self):
        for change in ({'text':P},{'mode':'UNSUPPORTED'},{'review_status':'accepted'},{'card_id':'x'*8193}):self.refuse(req=dict(request(),**change))
        with self.assertRaises(evidence.CandidateEvidenceError):self.consumer.assess_many([request()]*17)
        with self.assertRaises(evidence.CandidateEvidenceError):self.consumer.assess_many([request(),request()])
        with patch.object(api,'REPORT_BYTES',64):self.refuse()

    def test_native_reopen_and_fresh_consumer_reproduce_exact_selected_context(self):
        before=self.consumer.assess(request())
        attached=reopen_factual_snapshot(self.f.publication.root,expected_snapshot_id=self.f.publication.receipt['snapshot_id'],
            expected_manifest_id=self.f.manifest['manifest_id'],review_boundary=self.f.boundary)
        query=CanonicalQueryEngine.from_attachment(attached)
        reopened=api.load_candidate_snapshot_interpreter(query,review_root=ROOT/'reference-reviews',**self.f.controls)
        self.assertEqual(before.to_dict(),reopened.assess(request()).to_dict())

    def test_derivative_only_inspection_and_replay_do_not_require_original_source(self):
        source=self.f.factual.source;hidden=source.with_name('synthetic-custodian-hold.json');source.rename(hidden)
        try:
            result=self.consumer.assess(request())
            self.consumer.replay(result.to_json().encode(),expected_report_id=result.to_dict()['report_id'])
        finally:hidden.rename(source)

    def test_pending_source_proposals_cannot_become_semantics_or_gameplay(self):
        from gameplay_rules.models import CardGameplaySemantics
        from gameplay_rules.errors import GameplayContractError
        from card_rules_pilot.land_decision import _verify_original
        from factual_admission_fixture import CANARY
        result=self.consumer.assess(request()).to_dict()
        self.assertNotIn(CANARY,stable(result))
        for segment in result['segments']:
            with self.assertRaises(GameplayContractError):CardGameplaySemantics.create(segment['proposal'])
        with self.assertRaises(c.PilotError):_verify_original(result)
        self.assertFalse(result['authority']['canonical_admission'])
        self.assertFalse(result['authority']['current_oracle_verified'])
        self.assertEqual(result['authority']['format_legality'],'NOT_ESTABLISHED')
        self.assertEqual(result['authority']['execution_authority'],'BLOCKED')

    def test_evidence_report_replay_cannot_substitute_record_or_authority(self):
        inspector=self.f.inspector();report=inspector.inspect(card_id='existing-receiver',printing_id='existing-receiver-print').to_dict()
        for field in ('source_record_sha256','notice_sha256','provenance_sha256'):
            item=deepcopy(report);item['selected_occurrence'][field]='0'*64;item=c.seal(evidence.VERSION,item,'inspection_id')
            with self.subTest(field=field),self.assertRaises(evidence.CandidateEvidenceError):
                inspector.replay(c.canonical(item),expected_inspection_id=item['inspection_id'])
        item=deepcopy(report);item['admission_scope']='production';item=c.seal(evidence.VERSION,item,'inspection_id')
        with self.assertRaises(evidence.CandidateEvidenceError):inspector.replay(c.canonical(item),expected_inspection_id=item['inspection_id'])


class PrivateFactualCandidateNativeRefusalTests(unittest.TestCase):
    def build(self,change):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        return SnapshotFixture(temporary,change=change)

    def test_actual_missing_candidate_field_remains_withheld(self):
        def change(doc):
            for part in doc['data'].values():
                for item in part['cards']:
                    if item['identifiers']['scryfallOracleId']==card_key(1):item.pop('text')
        fixture=self.build(change);result=fixture.consumer().assess(request()).to_dict()
        self.assertEqual(result['status'],'WITHHELD');self.assertEqual(result['segments'],[])
        self.assertIn('field_absent',result['inspection']['conditions'])

    def test_actual_conflicting_candidate_text_cannot_override_factual_eligibility(self):
        def change(doc):doc['data']['FJB']['cards'][0]['text']=Q
        fixture=self.build(change);result=fixture.consumer().assess(request()).to_dict()
        self.assertEqual(result['status'],'WITHHELD');self.assertEqual(result['segments'],[])

    def test_actual_ambiguous_face_is_held_before_canonical_admission(self):
        from canonical_import.mtgjson_factual import FactualAdmissionError
        def change(doc):doc['data']['FJA']['cards'][0]['faceName']='Unreviewed Face'
        with self.assertRaises(FactualAdmissionError):self.build(change)

    def test_actual_oversized_verified_field_is_never_prefix_truncated(self):
        def change(doc):
            for part in doc['data'].values():
                for item in part['cards']:
                    if item['identifiers']['scryfallOracleId']==card_key(1):item['text']=P+('x'*8192)
        fixture=self.build(change)
        with self.assertRaises(evidence.CandidateEvidenceError) as failed:fixture.consumer().assess(request())
        self.assertEqual(failed.exception.code,'RESOURCE_BUDGET')

    def test_historical_segmented_public_api_golden_reports_and_replay(self):
        from test_candidate_abilities import CandidateAbilityTests,request as old_request
        old=CandidateAbilityTests('runTest');old.setUp();self.addCleanup(old.doCleanups);consumer=old.build()
        first=consumer.assess(old_request())
        self.assertEqual(first.to_dict()['report_id'],'sha256:528941169f7f6affe25ce185ebcde5769bfcf0738feafd0e2c35a83b259f3ce7')
        native=consumer.assess(old_request(reasoning=hypothesis(first.to_dict())))
        self.assertEqual(native.to_dict()['report_id'],'sha256:8cfc7c0559adea0dc1583974c137621b526ca41e1c317a9ab4388347f2fc2049')
        self.assertEqual(native.to_json(),consumer.replay(native.to_json().encode(),expected_report_id=native.to_dict()['report_id']).to_json())


if __name__=='__main__':unittest.main()
