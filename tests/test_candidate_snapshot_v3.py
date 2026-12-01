"""Native synthetic admission-to-choice interpretation, conditional rules and replay."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
import tempfile
import unittest
from unittest.mock import patch
from card_intelligence import candidate_snapshot_v3 as api,candidate_mana_families as families
from card_intelligence import candidate_evidence_v2 as evidence,candidate_abilities as boundaries
from card_intelligence import candidate_snapshot_v2 as previous,candidate_snapshot as compatibility
from card_rules_pilot import contract as c
from providers.mtgjson.private_policy import ORACLE_INSPECTION
from private_factual_candidate_fixture import SnapshotFixture,request,card_key,print_key,ROOT
from test_candidate_abilities import hypothesis

C='{T}: Add one mana of any color.'
G='{2}, {T}: Add one mana of any color.'
T='{T}: Add {C}{C}.'
MIX=T+'\n{1}, {T}: Add one mana of any color.\n{99}, {T}: Add {W}{U}{B}{R}.'


def change(document):
    for part in document['data'].values():
        for row in part['cards']:
            key=row['identifiers']['scryfallOracleId']
            if key==card_key(1):row['text']=G
            elif key==card_key(2):row['text']=MIX
            elif key==card_key(5):row['text']=C+'\n{3}, {T}: Observe αβ.\n'+T
            elif key==card_key(6):row['text']=C+'\nActivate only under an unreviewed condition.'


class NativeChoiceSnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary=tempfile.TemporaryDirectory();cls.fixture=SnapshotFixture(cls.temporary,change=change)
    @classmethod
    def tearDownClass(cls):cls.temporary.cleanup()
    def setUp(self):self.f=self.fixture;self.consumer=self.load()
    def load(self,**changes):
        return api.load_candidate_snapshot_interpreter_v3(self.f.query,review_root=ROOT/'reference-reviews',
            **dict(self.f.controls,**changes))
    def refused(self,req=None,consumer=None):
        with self.assertRaises(evidence.CandidateEvidenceError):(consumer or self.consumer).assess(req or request())
    @contextmanager
    def changed_file(self,path,raw):
        old=path.read_bytes()
        try:path.write_bytes(raw);yield
        finally:path.write_bytes(old)

    def test_native_differing_identities_choice_cardinality_and_existing_card_new_printings(self):
        r=self.consumer.assess(request()).to_dict()
        self.assertEqual(r['status'],'SUPPORTED_COMPLETE');self.assertEqual(r['inspection']['admission_scope'],'isolated-test')
        self.assertEqual(r['inspection']['mapping']['canonical_card_id'],'existing-receiver')
        self.assertEqual(r['inspection']['mapping']['provider_card_id'],card_key(1))
        p=r['segments'][0]['proposal'];effect=p['written_characteristics']['effect']
        self.assertEqual(p['written_characteristics']['cost']['components'][0]['quantity'],2)
        self.assertEqual(effect['written_output_quantity']['quantity'],1)
        self.assertEqual(effect['written_alternatives'],list('WUBRG'));self.assertEqual(effect['choice']['selections'],1)
        self.assertNotIn('symbols',effect);self.assertEqual(r['field']['value'],G)
        other=self.consumer.assess(request('existing-receiver',print_key(2))).to_dict()
        self.assertEqual(other['inspection']['membership']['card_id'],'existing-receiver')
        self.assertEqual(len(self.f.query.related('existing-receiver','card_printings')),2)
        self.assertNotEqual(r['inspection']['factual_source']['publication_id'],r['inspection']['candidate_source']['publication_id'])

    def test_equal_identities_both_effects_use_same_assembly_and_full_field_evidence(self):
        req=request(card_key(2),print_key(3),mode='SEGMENTED')
        with patch.object(api,'_materialize',wraps=api._materialize) as assembly:
            r=self.consumer.assess(req).to_dict();self.assertEqual(assembly.call_count,1)
        self.assertEqual(r['inspection']['mapping']['canonical_card_id'],r['inspection']['mapping']['provider_card_id'])
        self.assertTrue(r['inspection']['mapping']['crosswalk_id'].startswith('sha256:'))
        self.assertEqual([s['mechanical_family'] for s in r['segments']],[families.FIXED,families.CHOICE,families.FIXED])
        self.assertEqual(''.join(x['value'] for x in r['regions']),MIX)
        self.assertEqual(len({s['segment_id'] for s in r['segments']}),3)
        for segment in r['segments']:
            p=segment['proposal'];start=segment['transformation']['original_field_start']
            for key,span in p['spans'].items():
                rel=segment['transformation']['relative_spans'][key]
                self.assertEqual(span['start'],rel['start']+start);self.assertEqual(span['end'],rel['end']+start)
            refs=segment['review_criteria']['evidence_refs']
            self.assertEqual(refs['full_oracle_field']['span'],r['field']['span'])
            self.assertNotEqual(refs['full_oracle_field']['span'],refs['selected_passage']['span'])

    def test_native_selected_choice_reasoning_exact_result_and_unknowns(self):
        req=request(card_key(2),print_key(3),mode='SEGMENTED');initial=self.consumer.assess(req).to_dict()
        r=self.consumer.assess(dict(req,reasoning=hypothesis(initial,1))).to_dict();native=r['native_conditional_reasoning']
        self.assertEqual(native['input']['scenario_id'],initial['segments'][1]['segment_id'])
        self.assertEqual(native['decision'],'PAYMENT_TIMING_EXCEPTION_APPLIES')
        reasoner=api.load_rules_reasoner(review_root=ROOT/'reference-reviews',expected_context_id=api.CONTEXT_ID)
        self.assertEqual(reasoner.assess(native['input']).to_dict(),native)
        for key in ('actual_selected_color','effective_game_state_alternatives','payment_feasibility',
                    'available_resources','actual_payable_activation_cost','actual_mana_output'):
            self.assertEqual(r['authority'][key],'UNKNOWN')
        self.assertEqual(r['authority']['color_choice_legality'],'NOT_ESTABLISHED')
        self.assertFalse(r['authority']['new_color_rules_verified'])
        self.assertFalse(r['segments'][1]['proposal']['written_characteristics']['effect']['alternatives_derivation']['newly_verified_rules_coverage'])

    def test_same_ability_restriction_and_missing_state_remain_native(self):
        first=self.consumer.assess(request()).to_dict();h=hypothesis(first)
        h['state']['same_ability_unresolved']='YES'
        self.assertEqual(self.consumer.assess(request(reasoning=h)).to_dict()['native_conditional_reasoning']['decision'],
            'SAME_ABILITY_REACTIVATION_PROHIBITED')
        h['state']['same_ability_unresolved']='UNKNOWN'
        self.assertEqual(self.consumer.assess(request(reasoning=h)).to_dict()['native_conditional_reasoning']['decision'],'NEEDS_FACTS')

    def test_opaque_scope_and_uncertain_boundary_cannot_be_bypassed(self):
        req=request(card_key(5),print_key(7),mode='SEGMENTED');r=self.consumer.assess(req).to_dict()
        self.assertEqual(r['status'],'PARTIAL_SEGMENTATION');self.assertEqual(len(r['segments']),1)
        self.assertTrue(r['regions'][-1]['value'].endswith(T));self.assertIn('αβ',r['regions'][-1]['value'])
        self.assertTrue(r['dependencies']['scope_hypothesis_required']);self.assertIsNone(r['coverage']['total_ability_count'])
        h=hypothesis(r);h['scope_assumption']=None;self.refused(dict(req,reasoning=h))
        self.consumer.assess(dict(req,reasoning=hypothesis(r)))
        uncertain=request(card_key(6),print_key(8),mode='SEGMENTED')
        self.assertEqual(self.consumer.assess(uncertain).to_dict()['segments'],[])
        self.refused(dict(uncertain,reasoning=hypothesis(r)))

    def test_no_sibling_traits_numeric_payment_or_choice_state_can_be_injected(self):
        req=request(card_key(2),print_key(3),mode='SEGMENTED');r=self.consumer.assess(req).to_dict()
        for kind in ('segment','trait','pool','quantity','color'):
            h=hypothesis(r,1)
            if kind=='segment':h['segment_id']='sha256:'+'0'*64
            elif kind=='trait':h['characteristics']['potential_mana']='YES'
            elif kind=='pool':h['state']['available_resources']=5
            elif kind=='quantity':h['characteristics']['generic_cost']=1
            else:h['state']['selected_color']='G'
            with self.subTest(kind=kind):self.refused(dict(req,reasoning=h))

    def test_authority_containment_no_payment_assignment_or_execution(self):
        from gameplay_rules import costs as payment
        from probability import resource_assignment
        with patch.object(payment,'plan_mana_payment',side_effect=AssertionError('payment invoked')), \
             patch.object(resource_assignment,'assess_resource_assignment',side_effect=AssertionError('assignment invoked')):
            first=self.consumer.assess(request()).to_dict()
            r=self.consumer.assess(request(reasoning=hypothesis(first))).to_dict()
        for key in ('choice_executed','payment_executed','canonical_admission','game_actions_performed',
                    'admitted_dossier_populated','current_oracle_verified'):
            self.assertFalse(r['authority'][key])
        self.assertEqual(r['authority']['review_status'],'requires_review')
        self.assertEqual(r['authority']['execution_authority'],'BLOCKED')
        self.assertEqual(r['authority']['format_legality'],'NOT_ESTABLISHED')
        from gameplay_rules.models import CardGameplaySemantics
        from gameplay_rules.errors import GameplayContractError
        from card_rules_pilot.land_decision import _verify_original
        with self.assertRaises(GameplayContractError):CardGameplaySemantics.create(r['segments'][0]['proposal'])
        with self.assertRaises(c.PilotError):_verify_original(r)
        self.assertNotIn('net_mana',r);self.assertNotIn('mana_fixing_score',r)
        facts=self.f.query.entity('existing-receiver',entity_type='card').as_dict()
        self.assertIn('{1}',str(facts))
        self.assertEqual(r['segments'][0]['proposal']['written_characteristics']['cost']['literal'],'{2}, {T}')

    def test_fresh_replay_restart_and_original_source_not_needed(self):
        r=self.consumer.assess(request());pin=r.to_dict()['report_id']
        source=self.f.factual.source;renamed=source.with_name('held-original');source.rename(renamed)
        try:
            with patch.object(api,'_materialize',wraps=api._materialize) as recompute:
                self.assertEqual(self.consumer.replay(r.to_json().encode(),expected_report_id=pin).to_dict(),r.to_dict())
                self.assertEqual(recompute.call_count,1)
            self.assertEqual(self.load().assess(request()).to_dict(),r.to_dict())
        finally:renamed.rename(source)
        with self.assertRaises(evidence.CandidateEvidenceError):
            self.consumer.replay(r.to_json().encode(),expected_report_id='sha256:'+'0'*64)

    def test_coherent_rehash_substitutions_all_recompute_and_refuse(self):
        req=request(card_key(2),print_key(3),mode='SEGMENTED');first=self.consumer.assess(req).to_dict()
        original=self.consumer.assess(dict(req,reasoning=hypothesis(first,1))).to_dict()
        effect=['segments',1,'proposal','written_characteristics','effect']
        changes=[(['segments',1,'mechanical_family'],families.FIXED),(['choice_policy'],'forged'),
            (effect+['written_output_quantity','quantity'],5),(effect+['written_alternatives'],list('WUBRGC')),
            (effect+['written_alternatives'],list('WUBR')),(effect+['alternative_count'],6),
            (effect+['choice','selections'],5),(effect+['choice','output_units'],5),
            (effect+['choice','shared_color_vs_independent_units'],'INDEPENDENT'),
            (effect+['actual_selected_color'],'G'),(['segments',1,'proposal','spans','color_choice','start'],0),
            (['segments',1,'segment_id'],'sha256:'+'0'*64),(['field','sha256'],'0'*64),
            (['inspection','mapping','provider_card_id'],card_key(99)),(['inspection','occurrence','evidence_id'],'forged'),
            (['request','reasoning','state','priority'],'YES'),
            (['native_conditional_reasoning','decision'],'NO_MANA_PAYMENT_EXCEPTION'),
            (['authority','semantic_authority'],'ACCEPTED')]
        for path,new in changes:
            value=deepcopy(original);target=value
            for key in path[:-1]:
                if isinstance(target,dict) and key not in target:target[key]={}
                target=target[key]
            target[path[-1]]=new;value=c.seal(api.VERSION,value,'report_id')
            with self.subTest(path=path),self.assertRaises(evidence.CandidateEvidenceError):
                self.consumer.replay(c.canonical(value),expected_report_id=value['report_id'])

    def test_permissions_bindings_and_production_authority_cannot_be_substituted(self):
        for controls in (dict(candidate_profile=self.f.factual.profile),dict(expected_authorization_scope='production'),
                        dict(expected_query_snapshot_id='sha256:'+'0'*64),dict(expected_candidate_publication_id='sha256:'+'0'*64)):
            self.refused(consumer=self.load(**controls))
        denied=replace(self.f.oracle_profile,bases=tuple(replace(b,operations=tuple(
            op for op in b.operations if op!=ORACLE_INSPECTION)) for b in self.f.oracle_profile.bases))
        with patch.object(evidence.oracle,'read_candidate_evidence',side_effect=AssertionError('read after denial')):
            self.refused(consumer=self.load(candidate_profile=denied))
        self.refused(request('existing-receiver',print_key(3)))
        self.refused(dict(request(),text=C));self.refused(dict(request(),family='caller'))

    def test_factual_candidate_tampering_and_source_implementation_drift(self):
        for path in (self.f.factual.publication/'output/assertions.jsonl',self.f.oracle_workspace/'output/report.json',
                     api.evidence._ROOT/'card_intelligence/candidate_mana_families.py'):
            with self.subTest(path=path.name),self.changed_file(path,path.read_bytes()+b' altered'):
                self.refused()

    def test_query_drift_during_inspection_and_withdrawal_during_reasoning(self):
        old=self.f.query._snapshot_id;read=evidence.oracle.read_candidate_evidence
        def drift(*args,**kwargs):
            r=read(*args,**kwargs);self.f.query._snapshot_id='sha256:'+'0'*64;return r
        try:
            with patch.object(evidence.oracle,'read_candidate_evidence',new=drift):self.refused()
        finally:self.f.query._snapshot_id=old
        first=self.consumer.assess(request()).to_dict();active={'withdrawn':False}
        authorize=type(self.f.boundary).authorize;reason=boundaries._reason
        def check(boundary,bindings):
            if active['withdrawn']:raise ValueError('withdrawn')
            return authorize(boundary,bindings)
        def withdraw(*args,**kw):
            r=reason(*args,**kw);active['withdrawn']=True;return r
        with patch.object(type(self.f.boundary),'authorize',new=check),patch.object(boundaries,'_reason',new=withdraw):
            self.refused(request(reasoning=hypothesis(first)))

    def test_coverage_replay_bounds_and_report_size_refusal(self):
        requests=[request(),request(card_key(2),print_key(3),mode='SEGMENTED'),request('absent','absent')]
        doc=self.consumer.assess_many(requests);r=doc.to_dict()
        self.assertEqual(r['schema_version'],api.COVERAGE_VERSION);self.assertEqual(r['counts']['REFUSED'],1)
        self.assertEqual(self.consumer.replay_coverage(doc.to_json().encode(),expected_report_id=r['report_id']).to_dict(),r)
        for requests in ([request()]*17,[request(),request()]):
            with self.assertRaises(evidence.CandidateEvidenceError):self.consumer.assess_many(requests)
        with patch.object(api,'REPORT_BYTES',128):self.refused()
        self.refused(dict(request(),evidence_id='x'*8193))

    def test_predecessor_compatibility_and_generic_replay_original_interfaces(self):
        req=request(card_key(2),print_key(3),mode='SEGMENTED')
        for load in (compatibility.load_candidate_snapshot_interpreter,previous.load_candidate_snapshot_interpreter_v2):
            old=load(self.f.query,review_root=ROOT/'reference-reviews',**self.f.controls)
            doc=old.assess(req);r=doc.to_dict()
            self.assertNotEqual(r['schema_version'],api.VERSION)
            self.assertEqual(old.replay(doc.to_json().encode(),expected_report_id=r['report_id']).to_dict(),r)
            expected=0 if load is compatibility.load_candidate_snapshot_interpreter else 1
            self.assertEqual(len(r['segments']),expected)


class NativeChoiceWithheldTests(unittest.TestCase):
    def test_native_missing_and_conflicting_candidate_text_withheld(self):
        for conflict in (False,True):
            def change_evidence(document):
                change(document)
                if conflict:document['data']['FJB']['cards'][0]['text']=C
                else:
                    for part in document['data'].values():
                        for row in part['cards']:
                            if row['identifiers']['scryfallOracleId']==card_key(1):row.pop('text')
            temporary=tempfile.TemporaryDirectory()
            with self.subTest(conflict=conflict),temporary:
                fixture=SnapshotFixture(temporary,change=change_evidence)
                consumer=api.load_candidate_snapshot_interpreter_v3(fixture.query,review_root=ROOT/'reference-reviews',**fixture.controls)
                r=consumer.assess(request()).to_dict();self.assertEqual(r['status'],'WITHHELD');self.assertEqual(r['segments'],[])


if __name__=='__main__':unittest.main()
