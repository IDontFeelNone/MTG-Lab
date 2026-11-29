"""Original passages exercise the closed grammar and actual-source geometry."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from card_intelligence import candidate_mana as tap
from card_intelligence import candidate_abilities as old
from card_intelligence import candidate_mana_costs as costs
from card_intelligence import candidate_snapshot_v2 as api
from card_intelligence.candidate_evidence_v2 import CandidateEvidenceError

T='{T}: Add {G}.'
G='{2}, {T}: Add {C}{C}{C}.'
PROOF=dict(original_project_fixture=True)


class GenericManaGrammarTests(unittest.TestCase):
    def test_quantities_symbols_and_predecessor_suffix_reuse(self):
        original=tap._recognize
        for n in (1,2,3,10,99):
            for symbols in ('{G}','{C}{C}{C}','{W}{U}{B}{R}','{W}{U}{B}{R}{G}{C}{G}{C}'):
                text='{'+str(n)+'}, {T}: Add '+symbols+'.'
                with patch.object(tap,'_recognize',wraps=original) as called:
                    value=costs._recognize(text)
                    self.assertIn(text[len(str(n))+4:], [x.args[0] for x in called.call_args_list])
                self.assertEqual(value['status'],'SUPPORTED_COMPLETE')
                proposal=value['proposal'];cost=proposal['written_characteristics']['cost']
                self.assertEqual(cost['components'][0]['quantity'],n)
                self.assertEqual(cost['components'][0]['kind'],'GENERIC_MANA_REQUIREMENT')
                self.assertEqual(cost['actual_payable_cost'],'UNKNOWN')
                self.assertEqual(proposal['written_characteristics']['effect']['written_output_tokens']['quantity'],len(symbols)//3)
                self.assertEqual(proposal['review']['status'],'requires_review')

    def test_original_cost_components_digit_spans_and_suffix_transformation(self):
        text='{10}, {T}  :   Add {G}{G}.';p=costs._recognize(text)['proposal'];raw=text.encode()
        for name,literal in dict(cost='{10}, {T}',generic_token='{10}',generic_digits='10',
            tap_component='{T}',effect='Add {G}{G}',mana='{G}{G}',whole_passage=text).items():
            s=p['spans'][name];self.assertEqual(raw[s['start']:s['end']].decode(),literal)
        self.assertEqual(p['written_characteristics']['cost']['component_order'],[0,1])
        self.assertEqual(p['written_characteristics']['cost']['components'][0]['derivation']['operation'],'PARSE_BOUNDED_ASCII_DECIMAL')
        trans=p['suffix_transformation'];offset=trans['suffix_start']
        for key in ('effect','mana'):
            before=trans['predecessor_relative_spans'][key];after=p['spans'][key]
            self.assertEqual((after['start'],after['end']),(before['start']+offset,before['end']+offset))
        self.assertTrue(p['normalization']['original_text_unchanged'])
        self.assertEqual(p['normalization']['canonical_spelling'],'{10}, {T}: Add {G}{G}.')

    def test_tap_family_reuses_original_reading_without_inventing_zero_cost(self):
        old_reading=deepcopy(tap._recognize(T));p=costs._recognize(T)['proposal']
        self.assertEqual(p['proposed_rules_characteristics'],old_reading['proposal']['proposed_rules_characteristics'])
        self.assertEqual([x['kind'] for x in p['written_characteristics']['cost']['components']],['TAP_SYMBOL'])
        self.assertNotIn('known',p['written_characteristics']['cost'])
        self.assertEqual(tap._recognize(T),old_reading)

    def test_maximum_55_byte_passage_and_exact_spacing(self):
        maximum='{99}, {T}'+' '*8+':'+' '*8+'Add '+'{C}'*8+'.'
        self.assertEqual(len(maximum.encode()),costs.MAX_PASSAGE_BYTES)
        self.assertEqual(costs._recognize(maximum)['status'],'SUPPORTED_COMPLETE')
        for before in range(9):
            for after in range(9):
                self.assertEqual(costs._recognize('{3}, {T}'+' '*before+':'+' '*after+'Add {W}{U}.')['status'],'SUPPORTED_COMPLETE')

    def test_every_unsupported_cost_spelling_and_additional_component(self):
        costs_list=['{0}','{00}','{01}','{100}','{999999999999999999999}','{+1}','{-1}',
            '{1.5}','{1e1}','{１}','{١}','{W}','{U}','{B}','{R}','{G}','{C}',
            '{W/U}','{W/P}','{S}','{X}','{2}{1}','{2}, {1}',
            'Pay 2 life','Sacrifice a fixture','Discard a fixture']
        passages=[x+', {T}: Add {G}.' for x in costs_list]
        passages+=['{T}, {2}: Add {G}.','{2},{T}: Add {G}.','{2},  {T}: Add {G}.',
            '{2} , {T}: Add {G}.','{2}; {T}: Add {G}.','{2},\t{T}: Add {G}.',
            '{2}, {T}, Pay 1 life: Add {G}.','{2}, {T} : Add {G}. Extra effect.']
        for text in passages:
            with self.subTest(text=text):self.assertIsNone(costs._recognize(text)['proposal'])

    def test_output_position_is_distinct_from_colorless_cost(self):
        self.assertEqual(costs._recognize(G)['status'],'SUPPORTED_COMPLETE')
        self.assertIn('UNSUPPORTED_EXPLICIT_COLORLESS_COST',costs._recognize('{C}, {T}: Add {G}.')['diagnostics'])
        self.assertIn('UNSUPPORTED_COLORED_COST',costs._recognize('{G}, {T}: Add {C}.')['diagnostics'])
        self.assertIn('UNSUPPORTED_OUTPUT_SYMBOL',costs._recognize('{2}, {T}: Add {Q}.')['diagnostics'])

    def test_unsupported_output_suffixes_whitespace_quotes_and_truncation(self):
        tails=['Add {X}.','Add {G} for each marker.','Add {G} if a condition holds.',
            'Add one mana of any color.','Add {G}. Then observe.','Add {G}',
            'Add '+'{G}'*9+'.','Add {G} .','Add  {G}.','Add\t{G}.','Add {G}.\n'+T]
        passages=['{2}, {T}: '+t for t in tails]+[' '+G,G+' ',G+'\n',G+'\r\n',
            '"'+G+'"','A token has "'+G+'".','{2}, {T}'+9*' '+': Add {G}.',
            '{2}, {T}: '+9*' '+'Add {G}.']
        for text in passages:
            with self.subTest(text=text):self.assertIsNone(costs._recognize(text)['proposal'])
        self.assertIsNone(costs._recognize(None)['proposal'])
        self.assertIsNone(costs._recognize('\ud800')['proposal'])
        self.assertIsNone(costs._recognize('x'*8193)['proposal'])


class GenericBoundaryTests(unittest.TestCase):
    def material(self,text,**kwargs):return api._materialize(text,PROOF,'original-synthetic-implementation',**kwargs)[0]

    def assert_accounted(self,material,text):
        self.assertEqual(''.join(r['value'] for r in material['regions']),text)
        position=0;raw=text.encode()
        for r in material['regions']:
            self.assertEqual(r['span']['start'],position);position=r['span']['end']
            self.assertEqual(raw[r['span']['start']:position].decode(),r['value'])
        self.assertEqual(position,len(raw))
        self.assertEqual(material['coverage']['card_mechanical_completeness'],'NOT_ESTABLISHED')

    def test_mixed_sequences_order_distinct_identities_and_exact_component_offsets(self):
        for text in (T,G,T+'\n'+G,G+'\n'+T,G+'\n'+G,T+'\n'+G+'\n'+T):
            with self.subTest(text=text):
                m=self.material(text);self.assert_accounted(m,text)
                self.assertEqual(len(m['segments']),text.count('\n')+1)
                self.assertEqual(len({s['segment_id'] for s in m['segments']}),len(m['segments']))
                for segment in m['segments']:
                    p=segment['proposal'];span=p['spans']['cost']
                    self.assertEqual(text.encode()[span['start']:span['end']].decode(),p['written_characteristics']['cost']['literal'])
                    self.assertNotEqual(segment['review_criteria']['evidence_refs']['full_oracle_field'],None)
                self.assertEqual(m,self.material(text))

    def test_opaque_remainder_never_certifies_later_supported_abilities(self):
        for header in ('{T}','{2}, {T}'):
            text=G+'\n'+header+': Observe αβ.\n'+T
            m=self.material(text);self.assert_accounted(m,text)
            self.assertEqual(len(m['segments']),1)
            self.assertEqual(m['status'],'PARTIAL_SEGMENTATION')
            self.assertTrue(m['regions'][-1]['value'].endswith(T))
            self.assertIsNone(m['coverage']['total_ability_count'])
            self.assertTrue(m['dependencies']['scope_hypothesis_required'])

    def test_uncertain_boundaries_and_unsupported_headers_hold_whole_field(self):
        cases=['Unknown prefix.\n'+G,G+'\nUnknown continuation.\n'+T,
            G+'\n{C}, {T}: Add {G}.',G+'\n{100}, {T}: Add {G}.',
            G+'\n\n'+T,G+'\r\n'+T,G+' '+T,G+'\nActivate only with a condition.',
            'A fixture has "'+G+'".',G+'\n(Reminder.)',G+'\n'+T[:-1],
            "A fixture's granted ability: "+G,G+'\n{2}, {T}: Add {G}}.']
        for text in cases:
            with self.subTest(text=text):
                m=self.material(text);self.assert_accounted(m,text);self.assertEqual(m['segments'],[])

    def test_whole_field_mode_never_promotes_supported_substrings(self):
        for text in (G+'\n'+T,G+' Extra effect.',G+'\nActivate only with a condition.'):
            m=self.material(text,whole=True);self.assert_accounted(m,text);self.assertEqual(m['segments'],[])

    def test_count_field_and_region_resource_limits(self):
        for text in ('\n'.join([G]*17),'\n'.join([T]*17),'α'*4097):
            with self.subTest(length=len(text)),self.assertRaises((CandidateEvidenceError,old.CandidateSegmentationError)):
                self.material(text)
        text='\n'.join([G]*16)+'\n{T}: Observe.'
        m=self.material(text);self.assertEqual(len(m['regions']),33);self.assert_accounted(m,text)


if __name__=='__main__':unittest.main()
