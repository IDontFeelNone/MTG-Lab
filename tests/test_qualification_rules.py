"""Qualification can inform a hypothesis without supplying rules evidence."""
import json
from pathlib import Path
import unittest

from card_intelligence import rules_reasoning as timing
from card_intelligence.mana_qualification.rules import dependencies
from card_rules_pilot import contract

ROOT = Path(__file__).resolve().parents[1]
CONTEXT = 'sha256:59eb902055e8f597f9b0761ac176ad37406365c53a87098e3dcf621a1c5df478'
DEFINITION = 'sha256:' + '4' * 64


def facts():
    sample = json.loads((ROOT / 'tests/fixtures/rules_reasoning_v1/payment.json').read_bytes())
    return {key: sample[key] for key in ('characteristics', 'state')}


class Evidence(unittest.TestCase):
    def test_scope(self):
        inputs = frozenset({'objects', 'controller', 'qualification', 'policy', 'conditional',
                            'variable', 'mixed', 'independent_choices', 'comparison'})
        families = {'colored', 'colorless', 'generic', 'snow', 'variable', 'unsupported',
                    'hybrid', 'numeric_hybrid', 'phyrexian', 'hybrid_phyrexian'}
        data = dependencies(definition_id=DEFINITION, features=inputs, families=families)
        self.assertEqual(data['context_id'], CONTEXT)
        self.assertIsNone(data['conditional'])
        self.assertEqual(set(data['assumptions']), inputs | {'symbols', 'choice'})
        self.assertEqual(set(data['missing_evidence']), inputs | {'symbols', 'choice', 'devotion'})
        self.assertEqual(list(data['symbol_families']), sorted(families))
        for name, item in data['symbol_families'].items():
            with self.subTest(family=name):
                self.assertEqual(item['status'], 'MISSING_SYMBOL_DEFINITION' if name == 'unsupported'
                                 else 'HYPOTHETICAL')
                self.assertTrue(item['missing_evidence'])
                self.assertTrue(item['assumption'])
        authority = data['authority']
        for field in ('devotion', 'legal_choice', 'legal_activation', 'effective_characteristics'):
            self.assertEqual(authority[field], 'NOT_ESTABLISHED')
        for field in ('new_rules_admitted', 'payment_performed', 'choices_performed',
                      'canonical_admission', 'semantic_acceptance'):
            self.assertIs(authority[field], False)
        self.assertEqual(authority['execution_authority'], 'BLOCKED')
        self.assertEqual(authority['actual_output'], 'UNKNOWN')

    def test_timing(self):
        declared = facts()
        # Invoke the installed reader, then independently validate the result
        # against the exercising checkout, which can be a disposable copy.
        data = dependencies(definition_id=DEFINITION, features={'quantity', 'policy'},
                            families={'hybrid', 'unsupported'}, premises=declared)
        native = data['conditional']
        self.assertEqual(native['decision'], 'PAYMENT_TIMING_EXCEPTION_APPLIES')
        self.assertEqual(native['input']['scenario_id'], DEFINITION)
        self.assertEqual(native['input']['state']['current_mana_output'], 'ZERO')
        self.assertEqual([r['reference'] for r in native['evidence']['references']],
                         ['605.1a', '605.2', '605.3a', '605.3c', '606.2', '115.6', '614.15'])
        self.assertFalse(native['evidence']['fresh_source_verification'])
        verifier = timing.load_rules_reasoner(review_root=ROOT / 'reference-reviews',
                                               expected_context_id=CONTEXT)
        self.assertEqual(verifier.validate_report(native).to_dict(), native)
        declared['state']['same_ability_unresolved'] = 'UNKNOWN'
        other = dependencies(definition_id=DEFINITION, features={'quantity'},
                             families=set(), premises=declared)
        self.assertEqual(other['conditional']['decision'], 'NEEDS_FACTS')
        self.assertEqual(native['input']['state']['same_ability_unresolved'], 'NO')
        self.assertNotIn('devotion', other['missing_evidence'])
        native['evidence']['context_id'] = DEFINITION
        forged = contract.seal(timing.VERSION, native, 'report_id')
        with self.assertRaises(timing.RulesReasoningError):
            verifier.validate_report(forged)

    def test_refusals(self):
        query = dict(definition_id=DEFINITION, features={'quantity'}, families={'colored'})
        for change in (dict(families=['colored']), dict(families={True}),
                       dict(families={'life_paid'}), dict(features={'legal_payment'}),
                       dict(features={'devotion'}), dict(features=set()), dict(definition_id=''),
                       dict(premises=dict(facts(), policy='APPROVED')),
                       dict(premises=dict(facts(), evidence_context_id=CONTEXT))):
            with self.subTest(change=change), self.assertRaises(contract.PilotError):
                dependencies(**dict(query, **change))
