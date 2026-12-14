"""Conditional timing conclusions never establish devotion or actual output."""
import json
from pathlib import Path
import unittest

from card_intelligence import rules_reasoning as timing
from card_intelligence.state_mana.rules import dependencies
from card_rules_pilot import contract


ROOT = Path(__file__).resolve().parents[1]
# The expanded writer runs copied tests with the installed Python source.
# Exercise the consumer at its installed root and replay at the catalog root.
REVIEW = Path(timing.__file__).resolve().parents[2] / 'reference-reviews'
DEFINITION = 'sha256:' + '7' * 64
FEATURES = frozenset({'quantity', 'objects', 'controller', 'symbols', 'choice', 'color'})


def declared():
    sample = json.loads((ROOT / 'tests/fixtures/rules_reasoning_v1/payment.json').read_bytes())
    return {field: sample[field] for field in ('state', 'characteristics')}


class ConditionalTiming(unittest.TestCase):
    def test_gaps_follow_features(self):
        result = dependencies(review_root=REVIEW, definition_id=DEFINITION, features=FEATURES)
        self.assertIsNone(result['conditional'])
        self.assertEqual(set(result['assumptions']), FEATURES)
        self.assertEqual(set(result['missing_evidence']), FEATURES | {'devotion'})
        other = {'activation_cost', 'mana_value', 'owner', 'types', 'zone', 'subtypes'}
        replacement = dependencies(review_root=REVIEW, definition_id=DEFINITION, features=other)
        self.assertEqual(set(replacement['missing_evidence']), other)
        self.assertNotIn('symbols', replacement['assumptions'])

    def test_native_evidence_and_replay(self):
        facts = declared()
        data = dependencies(review_root=REVIEW, definition_id=DEFINITION, features=FEATURES, premises=facts)
        native = data['conditional']
        self.assertEqual(native['input']['scenario_id'], DEFINITION)
        self.assertEqual(native['input']['state']['current_mana_output'], 'ZERO')
        self.assertEqual(native['classification']['status'], 'QUALIFIES')
        self.assertEqual(native['decision'], 'PAYMENT_TIMING_EXCEPTION_APPLIES')
        self.assertEqual(native['evidence']['context_id'], data['context_id'])
        refs = native['evidence']['references']
        self.assertEqual([r['reference'] for r in refs],
                         ['605.1a', '605.2', '605.3a', '605.3c', '606.2', '115.6', '614.15'])
        self.assertEqual(refs[0]['rule_id'],
                         'sha256:636589285118095428a73c1245f5136efce8a129bba67e87f7abec7f142d8a06')
        self.assertFalse(native['evidence']['fresh_source_verification'])
        self.assertEqual(data['authority']['devotion'], 'NOT_ESTABLISHED')
        self.assertEqual(data['authority']['actual_output'], 'UNKNOWN')
        self.assertEqual(data['authority']['execution_authority'], 'BLOCKED')
        self.assertEqual(data['context_id'], timing.CONTEXT_ID)
        consumer = timing.load_rules_reasoner(review_root=ROOT / 'reference-reviews',
                                              expected_context_id=data['context_id'])
        self.assertEqual(consumer.validate_report(native).to_dict(), native)
        native['authority']['legal_activation'] = 'APPROVED'
        forged = contract.seal(timing.VERSION, native, 'report_id')
        with self.assertRaises(timing.RulesReasoningError):
            consumer.validate_report(forged)

    def test_no_transfer_between_premises(self):
        facts = declared()
        snapshots = []
        for repeat, decision in [('YES', 'SAME_ABILITY_REACTIVATION_PROHIBITED'),
                                 ('UNKNOWN', 'NEEDS_FACTS')]:
            facts['state']['same_ability_unresolved'] = repeat
            report = dependencies(review_root=REVIEW, definition_id=DEFINITION,
                                  features=FEATURES, premises=facts)
            self.assertEqual(report['conditional']['decision'], decision)
            snapshots.append(report['conditional'])
        self.assertEqual(snapshots[0]['input']['state']['same_ability_unresolved'], 'YES')
        self.assertNotEqual(snapshots[0]['report_id'], snapshots[1]['report_id'])

    def test_reject_substitutions(self):
        facts = declared()
        facts['characteristics']['chosen_targets'] = 1
        for mutation in (dict(features={'devotion'}), dict(features={'accept_rules'}),
                         dict(definition_id='unbound'), dict(review_root=ROOT),
                         dict(premises=dict(declared(), decision='APPROVED')),
                         dict(premises=dict(declared(), evidence_context_id=timing.CONTEXT_ID)),
                         dict(premises=facts)):
            with self.subTest(mutation=mutation), self.assertRaises(contract.PilotError):
                dependencies(**dict(dict(review_root=REVIEW, definition_id=DEFINITION,
                                         features=FEATURES), **mutation))
