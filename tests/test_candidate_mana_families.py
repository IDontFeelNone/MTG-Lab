"""Original synthetic passages; pure recognition has no evidence authority."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from card_intelligence import candidate_mana_families as f, candidate_snapshot_v3 as api
from card_intelligence import candidate_mana_costs as fixed, candidate_snapshot_v2 as before
from card_intelligence import candidate_abilities as old
from card_intelligence.candidate_evidence_v2 import CandidateEvidenceError

T='{T}: Add {C}.'
C='{T}: Add one mana of any color.'
G='{2}, {T}: Add one mana of any color.'
PROOF={'original_project_authored_synthetic':True}


class ClosedManaFamilyTests(unittest.TestCase):
    def test_choice_quantities_spans_cardinality_and_pending_derivations(self):
        for cost in ('{T}','{1}, {T}','{2}, {T}','{10}, {T}','{99}, {T}'):
            text=cost+': '+f.INSTRUCTION
            r=f.recognize_passage(text);p=r['proposal'];effect=p['written_characteristics']['effect']
            self.assertEqual(r['family_id'],f.CHOICE);self.assertEqual(r['policy_id'],f.POLICY)
            self.assertEqual(r['contract_version'],f.VERSION)
            self.assertEqual(effect['proposed_kind'],'mana_color_choice')
            self.assertEqual(effect['written_output_quantity']['quantity'],1)
            self.assertEqual(effect['written_alternatives'],list('WUBRG'));self.assertEqual(effect['alternative_count'],5)
            self.assertEqual(effect['choice']['selections'],1);self.assertEqual(effect['choice']['output_units'],1)
            self.assertNotIn('C',effect['written_alternatives']);self.assertNotIn('symbols',effect)
            self.assertEqual(effect['actual_selected_color'],'UNKNOWN')
            self.assertEqual(effect['effective_game_state_alternatives'],'UNKNOWN')
            self.assertFalse(effect['alternatives_derivation']['newly_verified_rules_coverage'])
            self.assertFalse(effect['alternatives_derivation']['semantic_acceptance'])
            expected={'cost':cost,'tap_component':'{T}','effect':f.INSTRUCTION[:-1],
                'instruction':f.INSTRUCTION,'output_quantity':'one','color_choice':'any color','whole_passage':text}
            if cost!='{T}':
                token=cost.split(',')[0];expected.update(generic_token=token,generic_digits=token[1:-1])
                self.assertEqual(p['written_characteristics']['cost']['components'][0]['quantity'],int(token[1:-1]))
            for key,literal in expected.items():
                s=p['spans'][key];self.assertEqual(text.encode()[s['start']:s['end']].decode(),literal)
            self.assertEqual(p['review']['status'],'requires_review');self.assertNotIn('known',p['written_characteristics']['cost'])
            self.assertEqual(p['normalization'],dict(original_text_unchanged=True,operation='NONE'))

    def test_fixed_delegate_and_choice_does_not_fabricate_fixed_output(self):
        original=fixed._recognize
        for text in (T,'{99}, {T}: Add {W}{U}{B}{R}{G}{C}{C}{G}.',G):
            with patch.object(fixed,'_recognize',wraps=original) as call:
                r=f.recognize_passage(text)
                self.assertEqual([x.args for x in call.call_args_list],[(text,)])
            if text!=G:
                self.assertEqual(r['proposal'],original(text)['proposal']);self.assertEqual(r['family_id'],f.FIXED)
        self.assertEqual(f.FAMILIES,(f.FIXED,f.CHOICE))
        for kw in ({'family':'caller'},{'callback':lambda _:True},{'families':[]}):
            with self.assertRaises(TypeError):f.recognize_passage(C,**kw)

    def test_ambiguous_family_refuses_for_complete_and_prefix_dispatch(self):
        with patch.object(f,'_choice_end',return_value=len(T)):
            with self.assertRaises(CandidateEvidenceError):f.recognize_passage(T)
            with self.assertRaises(CandidateEvidenceError):f.passage_end(T,0)

    def test_spacing_and_independent_passage_maxima(self):
        for a in range(9):
            for b in range(9):
                self.assertEqual(f.recognize_passage('{99}, {T}'+' '*a+':'+' '*b+f.INSTRUCTION)['status'],'SUPPORTED_COMPLETE')
        choice='{99}, {T}'+' '*8+':'+' '*8+f.INSTRUCTION
        fixed_text='{99}, {T}'+' '*8+':'+' '*8+'Add '+'{C}'*8+'.'
        self.assertEqual(len(choice.encode()),52);self.assertEqual(len(fixed_text.encode()),55)
        self.assertEqual(f.MAX_CHOICE_BYTES,52);self.assertEqual(f.MAX_PASSAGE_BYTES,55)

    def test_unsupported_effects_and_costs_never_get_proposals(self):
        effects=['Add 1 mana of any color.','add one mana of any color.','Add One mana of any color.',
            'Add one mana of any colour.','Add one mana of any one color.','Add two mana of any one color.',
            'Add two mana in any combination of colors.','Add {W} or {U}.','Add one mana of a chosen color.',
            'Add one mana of any color if a condition holds.','Add mana equal to devotion.',
            'Add {X}.',f.INSTRUCTION+' Then observe.','Add  one mana of any color.',
            'Add one mana of any color!','Add one mana of any color',f.INSTRUCTION+' ',f.INSTRUCTION+'\n']
        for effect in effects:
            for cost in ('{T}','{2}, {T}'):
                with self.subTest(effect=effect,cost=cost):self.assertIsNone(f.recognize_passage(cost+': '+effect)['proposal'])
        costs=['{0}, {T}','{01}, {T}','{100}, {T}','{+1}, {T}','{1.5}, {T}','{1e1}, {T}',
            '{１}, {T}','{C}, {T}','{G}, {T}','{X}, {T}','{S}, {T}','{W/U}, {T}',
            '{W/P}, {T}','{T}, {1}','{2}, {1}, {T}','{1},{T}','{1},  {T}','Sacrifice a fixture, {T}']
        for cost in costs:
            with self.subTest(cost=cost):self.assertIsNone(f.recognize_passage(cost+': '+f.INSTRUCTION)['proposal'])
        for text in (None,'\ud800','x'*8193,C.replace(':',9*' '+':'),C.replace(': ',':\t')):
            self.assertIsNone(f.recognize_passage(text)['proposal'])


class SharedBoundaryTests(unittest.TestCase):
    def material(self,text,**kw):return api._materialize(text,PROOF,'synthetic-implementation',**kw)[0]
    def accounted(self,text,r):
        self.assertEqual(''.join(x['value'] for x in r['regions']),text);position=0
        for region in r['regions']:
            self.assertEqual(position,region['span']['start']);position=region['span']['end']
            self.assertEqual(text.encode()[region['span']['start']:position].decode(),region['value'])
        self.assertEqual(position,len(text.encode()));self.assertEqual(r['coverage']['card_mechanical_completeness'],'NOT_ESTABLISHED')

    def test_both_families_use_same_materializer_and_original_span_mapping(self):
        for text in (T,C,G,T+'\n'+G,G+'\n'+T,C+'\n'+G,T+'\n'+C+'\n'+G,C+'\n'+C):
            with self.subTest(text=text),patch.object(f,'recognize_passage',wraps=f.recognize_passage) as called:
                r=self.material(text);self.accounted(text,r);self.assertEqual(r,self.material(text))
                self.assertEqual(len(r['segments']),text.count('\n')+1)
                self.assertEqual(len({s['segment_id'] for s in r['segments']}),len(r['segments']))
                for segment in r['segments']:
                    p=segment['proposal'];shift=segment['transformation']['original_field_start']
                    self.assertIn(segment['mechanical_family'],f.FAMILIES)
                    self.assertEqual(segment['family_contract'],f.VERSION)
                    for key,span in p['spans'].items():
                        rel=segment['transformation']['relative_spans'][key]
                        self.assertEqual(span['start'],rel['start']+shift);self.assertEqual(span['end'],rel['end']+shift)
                    self.assertEqual(segment['review_criteria']['evidence_refs']['full_oracle_field']['span'],r['field']['span'])
                self.assertTrue(called.called)

    def test_opaque_no_resume_and_utf8_accounting(self):
        text=C+'\n{1}, {T}: Observe αβ.\n'+T
        r=self.material(text);self.accounted(text,r)
        self.assertEqual(len(r['segments']),1);self.assertIsNone(r['coverage']['total_ability_count'])
        self.assertTrue(r['regions'][-1]['value'].endswith(T));self.assertTrue(r['dependencies']['scope_hypothesis_required'])
        self.assertEqual(r['dependencies']['surrounding_effects'],'UNKNOWN')

    def test_uncertain_boundary_quotes_grants_and_continuations(self):
        cases=['Unsupported prefix.\n'+C,C+'\nUnknown continuation.\n'+T,C+'\n\n'+T,
            C+'\r\n'+T,C+' '+T,'A fixture has "'+C+'".',C+'\n(Reminder.)',
            "A fixture's granted ability: "+C,C+'\n'+G[:-1],C+'\n{C}, {T}: Add {G}.',
            ' '+C,C+' ',C+'\nActivate only under a condition.']
        for text in cases:
            with self.subTest(text=text):
                r=self.material(text);self.accounted(text,r);self.assertEqual(r['segments'],[])

    def test_whole_field_mode_cannot_select_substrings(self):
        for text in (C+'\n'+T,C+' Additional effect.',C+'\nActivate only under a condition.'):
            r=self.material(text,whole=True);self.accounted(text,r);self.assertEqual(r['segments'],[])

    def test_count_byte_region_limits_and_predecessor_identity(self):
        for text in ('\n'.join([C]*17),'α'*4097,'x'*8193):
            with self.assertRaises((CandidateEvidenceError,old.CandidateSegmentationError)):self.material(text)
        r=self.material('\n'.join([C]*16)+'\n{T}: Observe.')
        self.assertEqual(len(r['regions']),33);self.assertEqual(len(r['segments']),16)
        self.assertEqual(before.implementation_identity(),before._IMPORTED_IMPLEMENTATION)


if __name__=='__main__':unittest.main()
