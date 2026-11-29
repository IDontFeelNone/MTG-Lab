"""Native original-fixture admission/evidence/mechanics/reasoning, never production."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from card_intelligence import candidate_snapshot_v2 as api
from card_intelligence import candidate_evidence_v2 as evidence
from card_intelligence import candidate_snapshot as predecessor
from card_intelligence import candidate_mana as tap
from card_intelligence import candidate_abilities as boundaries
from card_rules_pilot import contract as c
from providers.mtgjson.private_policy import ORACLE_INSPECTION
from private_factual_candidate_fixture import SnapshotFixture,request,card_key,print_key,ROOT
from test_candidate_abilities import hypothesis

T='{T}: Add {G}.'
G='{2}, {T}: Add {C}{C}{C}.'
MIX=T+'\n{1}, {T}: Add {G}{G}.\n{99}, {T}: Add {W}{U}{B}{R}.'


def change(document):
    for part in document['data'].values():
        for row in part['cards']:
            key=row['identifiers']['scryfallOracleId']
            if key==card_key(1):row['text']=G
            elif key==card_key(2):row['text']=MIX
            elif key==card_key(5):row['text']=G+'\n{3}, {T}: Observe αβ.\n'+T
            elif key==card_key(6):row['text']=G+'\nActivate only with an unreviewed condition.'


class NativeGenericSnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary=tempfile.TemporaryDirectory();cls.fixture=SnapshotFixture(cls.temporary,change=change)

    @classmethod
    def tearDownClass(cls):cls.temporary.cleanup()

    def setUp(self):
        self.f=self.fixture;self.consumer=self.load()

    def load(self,**changes):
        return api.load_candidate_snapshot_interpreter_v2(self.fixture.query,review_root=ROOT/'reference-reviews',
            **dict(self.fixture.controls,**changes))

    @contextmanager
    def changed_file(self,path,raw):
        before=path.read_bytes()
        try:path.write_bytes(raw);yield
        finally:path.write_bytes(before)

    def refused(self,req=None,consumer=None):
        with self.assertRaises(evidence.CandidateEvidenceError):
            (consumer or self.consumer).assess(req or request())

    def test_native_differing_namespaces_exact_generic_and_colorless_output(self):
        r=self.consumer.assess(request()).to_dict();self.assertEqual(r['status'],'SUPPORTED_COMPLETE')
        self.assertEqual(r['inspection']['mapping']['canonical_card_id'],'existing-receiver')
        self.assertEqual(r['inspection']['mapping']['provider_card_id'],card_key(1))
        self.assertEqual(r['inspection']['mapping']['provider_printing_id'],print_key(1))
        p=r['segments'][0]['proposal'];cost=p['written_characteristics']['cost'];effect=p['written_characteristics']['effect']
        self.assertEqual(cost['components'][0]['quantity'],2)
        self.assertEqual(cost['components'][0]['kind'],'GENERIC_MANA_REQUIREMENT')
        self.assertEqual(effect['symbols'][0]['symbol'],'C');self.assertEqual(effect['symbols'][0]['quantity'],3)
        self.assertEqual(r['inspection']['admission_scope'],'isolated-test')
        self.assertNotEqual(r['inspection']['factual_source']['publication_id'],r['inspection']['candidate_source']['publication_id'])
        self.assertEqual(r['field']['value'],G)

    def test_existing_card_new_printing_and_dependency_parentage(self):
        r=self.consumer.assess(request('existing-receiver',print_key(2))).to_dict()
        self.assertEqual(r['inspection']['membership']['card_id'],'existing-receiver')
        self.assertEqual(r['inspection']['mapping']['provider_card_id'],card_key(1))
        self.assertEqual(len(self.f.query.related('existing-receiver','card_printings')),2)

    def test_equal_namespaces_mixed_families_and_original_component_spans(self):
        r=self.consumer.assess(request(card_key(2),print_key(3),mode='SEGMENTED')).to_dict()
        self.assertEqual(r['inspection']['mapping']['canonical_card_id'],r['inspection']['mapping']['provider_card_id'])
        self.assertTrue(r['inspection']['mapping']['crosswalk_id'].startswith('sha256:'))
        self.assertEqual(len(r['segments']),3);self.assertEqual(len({s['segment_id'] for s in r['segments']}),3)
        self.assertEqual(''.join(x['value'] for x in r['regions']),MIX)
        for index,segment in enumerate(r['segments']):
            p=segment['proposal'];offset=segment['transformation']['original_field_start']
            for name,s in p['spans'].items():
                relative=segment['transformation']['relative_spans'][name]
                self.assertEqual(s['start'],relative['start']+offset)
                self.assertEqual(s['end'],relative['end']+offset)
            self.assertEqual(p['spans']['whole_passage'],r['regions'][2*index]['span'])
            self.assertEqual(segment['review_criteria']['evidence_refs']['full_oracle_field']['span'],r['field']['span'])
        self.assertEqual(r['segments'][2]['proposal']['written_characteristics']['cost']['components'][0]['quantity'],99)

    def test_native_selected_ability_reasoning_reuses_exact_original_result(self):
        req=request(card_key(2),print_key(3),mode='SEGMENTED');first=self.consumer.assess(req).to_dict()
        h=hypothesis(first,2);r=self.consumer.assess(dict(req,reasoning=h)).to_dict()
        native=r['native_conditional_reasoning']
        self.assertEqual(native['input']['scenario_id'],first['segments'][2]['segment_id'])
        self.assertEqual(native['decision'],'PAYMENT_TIMING_EXCEPTION_APPLIES')
        reasoner=api.load_rules_reasoner(review_root=ROOT/'reference-reviews',expected_context_id=api.CONTEXT_ID)
        self.assertEqual(reasoner.assess(native['input']).to_dict(),native)
        self.assertEqual(r['authority']['payment_feasibility'],'UNKNOWN')
        self.assertEqual(r['authority']['actual_payable_activation_cost'],'UNKNOWN')
        self.assertEqual(r['authority']['actual_mana_output'],'UNKNOWN')

    def test_same_ability_restriction_and_unknowns_are_native(self):
        first=self.consumer.assess(request()).to_dict();h=hypothesis(first)
        h['state']['same_ability_unresolved']='YES'
        r=self.consumer.assess(request(reasoning=h)).to_dict()
        self.assertEqual(r['native_conditional_reasoning']['decision'],'SAME_ABILITY_REACTIVATION_PROHIBITED')
        h['state']['same_ability_unresolved']='UNKNOWN'
        r=self.consumer.assess(request(reasoning=h)).to_dict()
        self.assertEqual(r['native_conditional_reasoning']['decision'],'NEEDS_FACTS')

    def test_opaque_remainder_and_uncertain_boundary_cannot_be_bypassed(self):
        req=request(card_key(5),print_key(7),mode='SEGMENTED');r=self.consumer.assess(req).to_dict()
        self.assertEqual(r['status'],'PARTIAL_SEGMENTATION');self.assertEqual(len(r['segments']),1)
        self.assertTrue(r['regions'][-1]['value'].endswith(T));self.assertIn('αβ',r['regions'][-1]['value'])
        self.assertTrue(r['dependencies']['scope_hypothesis_required']);self.assertIsNone(r['coverage']['total_ability_count'])
        wrong=hypothesis(r);wrong['scope_assumption']=None;self.refused(dict(req,reasoning=wrong))
        native=self.consumer.assess(dict(req,reasoning=hypothesis(r))).to_dict()
        self.assertEqual(native['authority']['semantic_authority'],'NOT_ESTABLISHED')
        uncertain=request(card_key(6),print_key(8),mode='SEGMENTED')
        u=self.consumer.assess(uncertain).to_dict();self.assertEqual(u['segments'],[])
        self.refused(dict(uncertain,reasoning=hypothesis(r)))

    def test_sibling_characteristics_and_unknown_numeric_state_cannot_be_supplied(self):
        req=request(card_key(2),print_key(3),mode='SEGMENTED');r=self.consumer.assess(req).to_dict()
        for kind in ('segment','trait','pool','numeric'):
            h=hypothesis(r)
            if kind=='segment':h['segment_id']='sha256:'+'0'*64
            elif kind=='trait':h['characteristics']['potential_mana']='YES'
            elif kind=='pool':h['state']['available_resources']=3
            else:h['characteristics']['generic_cost']=2
            with self.subTest(kind=kind):self.refused(dict(req,reasoning=h))

    def test_casting_cost_cannot_supply_or_overwrite_activation_cost(self):
        facts=self.f.query.entity('existing-receiver',entity_type='card')
        r=self.consumer.assess(request()).to_dict()
        self.assertEqual(r['segments'][0]['proposal']['written_characteristics']['cost']['literal'],'{2}, {T}')
        # The original fixture's retained casting value is {1}; no input from
        # that fact enters the written activation interpretation.
        self.assertIn('{1}',json.dumps(facts.as_dict()))
        self.assertEqual(r['segments'][0]['proposal']['written_characteristics']['cost']['components'][0]['quantity'],2)

    def test_no_payment_assignment_gameplay_or_accepted_semantics(self):
        from gameplay_rules import costs as payment
        from probability import resource_assignment
        with patch.object(payment,'plan_mana_payment',side_effect=AssertionError('payment invoked')), \
             patch.object(resource_assignment,'assess_resource_assignment',side_effect=AssertionError('assignment invoked')):
            first=self.consumer.assess(request()).to_dict()
            r=self.consumer.assess(request(reasoning=hypothesis(first))).to_dict()
        self.assertFalse(r['authority']['game_actions_performed']);self.assertFalse(r['authority']['payment_executed'])
        self.assertFalse(r['authority']['canonical_admission']);self.assertFalse(r['authority']['admitted_dossier_populated'])
        self.assertEqual(r['authority']['review_status'],'requires_review')
        self.assertEqual(r['authority']['execution_authority'],'BLOCKED')
        self.assertNotIn('nominal_difference',r);self.assertNotIn('net_mana',r)
        from gameplay_rules.models import CardGameplaySemantics
        from gameplay_rules.errors import GameplayContractError
        from card_rules_pilot.land_decision import _verify_original
        with self.assertRaises(GameplayContractError):CardGameplaySemantics.create(r['segments'][0]['proposal'])
        with self.assertRaises(c.PilotError):_verify_original(r)
        self.assertEqual(r['authority']['format_legality'],'NOT_ESTABLISHED')
        self.assertFalse(r['authority']['current_oracle_verified'])

    def test_fresh_replay_and_original_archive_independence(self):
        r=self.consumer.assess(request());pin=r.to_dict()['report_id']
        source=self.f.factual.source;renamed=source.with_name('held-original')
        source.rename(renamed)
        try:
            self.assertEqual(self.consumer.replay(r.to_json().encode(),expected_report_id=pin).to_dict(),r.to_dict())
            self.assertEqual(self.load().assess(request()).to_dict(),r.to_dict())
        finally:renamed.rename(source)
        with self.assertRaises(evidence.CandidateEvidenceError):
            self.consumer.replay(r.to_json().encode(),expected_report_id='sha256:'+'0'*64)

    def test_coherent_rehashes_cannot_substitute_costs_spans_sources_or_native_results(self):
        req=request();first=self.consumer.assess(req).to_dict()
        original=self.consumer.assess(dict(req,reasoning=hypothesis(first))).to_dict()
        def quantity(r):r['segments'][0]['proposal']['written_characteristics']['cost']['components'][0]['quantity']=3
        def literal(r):r['segments'][0]['proposal']['written_characteristics']['cost']['literal']='{3}, {T}'
        def span(r):r['segments'][0]['proposal']['spans']['generic_digits']['end']+=1
        def output(r):r['segments'][0]['proposal']['written_characteristics']['effect']['symbols'][0]['quantity']=8
        def segment(r):r['segments'][0]['segment_id']='sha256:'+'0'*64
        def source(r):r['inspection']['mapping']['provider_card_id']=card_key(99)
        def field(r):r['field']['value']=r['field']['value'].replace('{2}','{3}')
        def premises(r):r['request']['reasoning']['state']['priority']='YES'
        def native(r):r['native_conditional_reasoning']['decision']='NO_MANA_PAYMENT_EXCEPTION'
        def accepted(r):r['authority']['semantic_authority']='ACCEPTED'
        for mutate in (quantity,literal,span,output,segment,source,field,premises,native,accepted):
            value=deepcopy(original);mutate(value);value=c.seal(api.VERSION,value,'report_id')
            with self.subTest(mutate=mutate.__name__),self.assertRaises(evidence.CandidateEvidenceError):
                self.consumer.replay(c.canonical(value),expected_report_id=value['report_id'])

    def test_profile_permissions_pins_and_production_scope_are_independent(self):
        self.refused(consumer=self.load(candidate_profile=self.f.factual.profile))
        denied=replace(self.f.oracle_profile,bases=tuple(replace(b,operations=tuple(
            op for op in b.operations if op!=ORACLE_INSPECTION)) for b in self.f.oracle_profile.bases))
        with patch.object(evidence.oracle,'read_candidate_evidence',side_effect=AssertionError('read after denial')):
            self.refused(consumer=self.load(candidate_profile=denied))
        self.refused(consumer=self.load(expected_authorization_scope='production'))
        self.refused(consumer=self.load(expected_query_snapshot_id='sha256:'+'0'*64))
        self.refused(consumer=self.load(expected_candidate_publication_id='sha256:'+'0'*64))
        self.refused(request('existing-receiver',print_key(3)))

    def test_factual_artifact_and_candidate_report_changes_refuse(self):
        for path in (self.f.factual.publication/'output/assertions.jsonl',self.f.oracle_workspace/'output/report.json'):
            with self.subTest(path=path.name),self.changed_file(path,path.read_bytes()+b'altered'):
                self.refused()

    def test_live_query_drift_during_native_inspection_refuses(self):
        old=self.f.query._snapshot_id;original=evidence.oracle.read_candidate_evidence
        def read(*args,**kwargs):
            result=original(*args,**kwargs);self.f.query._snapshot_id='sha256:'+'0'*64;return result
        try:
            with patch.object(evidence.oracle,'read_candidate_evidence',new=read):self.refused()
        finally:self.f.query._snapshot_id=old

    def test_actual_successor_source_change_refuses_without_rewriting_predecessors(self):
        # Native publication validation runs copied tests against the loaded
        # source root; inspect that implementation rather than a nearby copy.
        path=Path(api.costs.__file__).resolve()
        with self.changed_file(path,path.read_bytes()+b'\n# changed loaded implementation\n'):
            self.refused()
        self.assertEqual(self.consumer.assess(request()).to_dict()['status'],'SUPPORTED_COMPLETE')

    def test_withdrawal_during_reasoning_is_revalidated_before_return(self):
        first=self.consumer.assess(request()).to_dict();active={'revoked':False}
        authorize=type(self.f.boundary).authorize;reason=boundaries._reason
        def check(boundary,bindings):
            if active['revoked']:raise ValueError('withdrawn')
            return authorize(boundary,bindings)
        def calculate(*args,**kwargs):
            result=reason(*args,**kwargs);active['revoked']=True;return result
        with patch.object(type(self.f.boundary),'authorize',new=check),patch.object(boundaries,'_reason',new=calculate):
            self.refused(request(reasoning=hypothesis(first)))

    def test_coverage_replay_versions_bounds_and_report_budget(self):
        requests=[request(),request(card_key(2),print_key(3),mode='SEGMENTED'),request('absent','absent')]
        report=self.consumer.assess_many(requests);r=report.to_dict()
        self.assertEqual(r['schema_version'],api.COVERAGE_VERSION);self.assertEqual(r['counts']['REFUSED'],1)
        self.assertEqual(self.consumer.replay_coverage(report.to_json().encode(),expected_report_id=r['report_id']).to_dict(),r)
        with self.assertRaises(evidence.CandidateEvidenceError):self.consumer.assess_many([request()]*17)
        with self.assertRaises(evidence.CandidateEvidenceError):self.consumer.assess_many([request(),request()])
        with patch.object(api,'REPORT_BYTES',128):self.refused()
        self.refused(dict(request(),text=G))


class NativeGenericEvidenceWithholdingTests(unittest.TestCase):
    def test_native_withheld_and_conflicting_text_cannot_be_interpreted(self):
        for conflict in (False,True):
            def change_evidence(doc):
                change(doc)
                if conflict:doc['data']['FJB']['cards'][0]['text']='{3}, {T}: Add {G}.'
                else:
                    for part in doc['data'].values():
                        for row in part['cards']:
                            if row['identifiers']['scryfallOracleId']==card_key(1):row.pop('text')
            temporary=tempfile.TemporaryDirectory()
            with self.subTest(conflict=conflict),temporary:
                fixture=SnapshotFixture(temporary,change=change_evidence)
                consumer=api.load_candidate_snapshot_interpreter_v2(fixture.query,
                    review_root=ROOT/'reference-reviews',**fixture.controls)
                r=consumer.assess(request()).to_dict()
                self.assertEqual(r['status'],'WITHHELD');self.assertEqual(r['segments'],[])


if __name__=='__main__':unittest.main()
