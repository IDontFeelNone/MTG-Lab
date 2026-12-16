"""Reproduce baseline counts and challenge the actual historical consumers."""
from collections import Counter
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from card_intelligence.mana_qualification import reports as qualification
from card_intelligence.procedures import coverage
from card_intelligence.state_mana import reports as state_mana
from card_intelligence.state_mana.model import Invalid
from card_rules_pilot.behavior_context import CONTEXT_REFERENCES
from card_rules_pilot.land_context import read_context
from gameplay_rules.models import STATE_SCHEMAS_BY_PROFILE
from gameplay_rules.session import replay_session
from gameplay_rules.snapshots import load_card_semantics, load_rules_snapshot


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_bytes())


class MechanicalCoverage(unittest.TestCase):
    def setUp(self):
        self.report = coverage.report()
        self.dimensions = self.report['dimensions']

    def test_bounded_independent_denominators(self):
        self.assertEqual(self.report['scope'], 'BASELINE_ONLY')
        self.assertIsNone(self.report['global_cr_denominator'])
        self.assertFalse(self.report['real_execution_authorized'])
        self.assertLess(len(json.dumps(self.report)), 40960)
        self.assertEqual(self.report, coverage.report())
        expected = dict(source_ingestion_and_availability=1, structured_rules=104,
                        semantic_interpretation=104, deterministic_evaluation=3,
                        integrated_gameplay=5, independent_interactions=9)
        self.assertEqual({k: v['denominator'] for k, v in self.dimensions.items()}, expected)
        for row in self.dimensions.values():
            self.assertEqual(len(row['members']), row['denominator'])
            self.assertEqual(Counter(row['members'].values()), Counter(row['counts']))
        self.dimensions.clear()
        self.assertEqual(len(coverage.report()['dimensions']), 6)

    def test_closed_inputs(self):
        with patch.object(coverage, '_ROOT', ROOT / 'tests'):
            with self.assertRaises(ValueError):
                coverage.report()
        with patch.dict(coverage._PROJECTIONS, {'foundational-projection': '0' * 64}):
            with self.assertRaises(ValueError):
                coverage.report()

    def test_artifact_and_inventory(self):
        source = self.dimensions['source_ingestion_and_availability']
        self.assertEqual(source['counts']['BLOCKED_BY_EVIDENCE_OR_AUTHORITY'], 1)
        self.assertFalse(source['content_retained'] or source['fresh_verification'])
        self.assertEqual(len(source['operations']), 8)
        self.assertEqual(set(source['operations'].values()), {'NOT_ESTABLISHED'})
        self.assertEqual(source['binding']['byte_length'], 977752)
        self.assertEqual(source['binding']['effective_date'], '2026-09-25')
        self.assertEqual(source['binding']['artifact_hash'],
            'sha256:8d860e451f20f38865b725b42d82feb714c725373dd8f3b32b8652b3eeb070ca')
        inventory = self.dimensions['structured_rules']
        self.assertEqual(inventory['projection_count'], 16)
        sizes, refs, spans, ids = [], [], set(), set()
        for path, group in inventory['projections'].items():
            record = read(path)
            ids.add(record['projection_id'])
            keys = [rule['source_anchor']['rule_reference'] for rule in record['rules']]
            self.assertEqual(group['references'], keys)
            refs.extend(keys)
            sizes.append(len(keys))
            for rule in record['rules']:
                bounds = rule['source_anchor']
                spans.add((bounds['byte_start'], bounds['byte_end']))
        self.assertEqual(len(ids), 16)
        self.assertEqual(sorted(sizes), sorted([20, 12, 7, 12, 12, 5, 13, 3, 1, 3, 1, 1, 1, 2, 7, 4]))
        self.assertEqual(len(spans), 104)
        self.assertEqual(len(set(refs)), len(refs))
        self.assertEqual(set(refs), set(inventory['members']))
        self.assertIn('603', inventory['targets_without_exact_unit'])
        self.assertNotIn('605', refs)
        self.assertEqual(inventory['direct_dependency_references']['605.4'], ['603'])

    def test_semantics_context_does_not_imply_closure(self):
        semantic = self.dimensions['semantic_interpretation']
        partial = {k for k, v in semantic['members'].items() if v == 'PARTIALLY_SUPPORTED'}
        self.assertEqual(partial, set(CONTEXT_REFERENCES))
        retained = read_context(ROOT / 'reference-reviews')['retained_rules']
        self.assertEqual(retained['context_id'], semantic['context_id'])
        self.assertEqual(partial, set(retained['references']))
        self.assertEqual(retained['semantic_closure'], 'OPEN')
        self.assertEqual(retained['execution_authority'], 'BLOCKED')
        for gap in retained['unresolved_frontiers']:
            self.assertNotIn(gap['target'], self.dimensions['structured_rules']['members'])
        self.assertEqual(semantic['counts']['FULLY_SUPPORTED'], 0)
        self.assertEqual(semantic['counts']['UNVERIFIED'], 80)

    def test_state_mana_definitions(self):
        row = self.dimensions['deterministic_evaluation']
        data = read(row['evidence'])
        self.assertEqual(row['members'], dict(borrowed='PARTIALLY_SUPPORTED',
                                              routes='FULLY_SUPPORTED', alien='UNSUPPORTED'))
        for case in data['cases']:
            with self.subTest(case=case['why']):
                request = dict(definition=data['definitions'][case['definition']],
                               state=dict(objects=[data['objects'][key]
                                                   for key in data['states'][case['state']]]),
                               choice=case['choice'], premises=None)
                if case.get('blocked') in ('UNEXPECTED_OR_MISSING_FIELDS', 'UNSUPPORTED_OPERATION'):
                    with self.assertRaises(Invalid) as error:
                        state_mana.evaluate(request)
                    self.assertEqual(error.exception.code, case['blocked'])
                    continue
                result = state_mana.evaluate(request)
                self.assertEqual(result['implementation_id'], row['freeze']['implementation'])
                alternative, = result['evaluation']['alternatives']
                if 'gross' in case:
                    self.assertEqual(result['status'], 'EVALUATED')
                    self.assertEqual({alternative['output']: alternative['quantity']}, case['gross'])
                else:
                    self.assertEqual(result['status'], 'UNRESOLVED')
                    self.assertIsNone(alternative['quantity'])

    def test_fictional_sessions(self):
        row = self.dimensions['integrated_gameplay']
        self.assertEqual(set(row['members']), set(STATE_SCHEMAS_BY_PROFILE))
        for profile, details in row['histories'].items():
            with self.subTest(profile=profile):
                directory = (ROOT / details['evidence']).parent
                if directory.name == 'gameplay_session_v0':
                    directory = directory.with_name('gameplay_rules')
                rules = load_rules_snapshot(directory / 'rules-snapshot.json')
                semantics = [load_card_semantics(p) for p in sorted(directory.glob('*.semantics.json'))]
                session = replay_session(rules, semantics, read(details['evidence']),
                                         expected_session_id=details['session_id'])
                self.assertEqual(session.report()['execution_profile'], profile)
                self.assertTrue(any(e['transitions'] for e in session.report()['entries']))

    def test_prior_interactions_against_independent_expectations(self):
        row = self.dimensions['independent_interactions']
        data = read(row['evidence'])
        self.assertEqual(qualification.implementation_identity(), row['tested_implementation'])
        self.assertEqual(row['counts']['FULLY_SUPPORTED'], 5)
        self.assertEqual(row['counts']['UNSUPPORTED'], 4)

        def request(definition, case):
            return dict(definition=definition, **{k: case[k] for k in
                        ('state', 'bindings', 'variables', 'premises')})

        for group in data['compositions']:
            self.assertEqual(row['members'][group['id']], 'FULLY_SUPPORTED')
            for case in group['cases']:
                with self.subTest(group=group['id'], case=case['id']):
                    result = qualification.evaluate(request(group['definition'], case))
                    alternatives = [
                        dict(bindings=r['bindings'], amounts=[c['quantity'] for c in r['components']],
                             totals=r['totals'], resolved=r['resolved'])
                        for r in result['evaluation']['alternatives']]
                    self.assertEqual(dict(status=result['status'], alternatives=alternatives),
                                     case['expected'])
        for case in data['unsupported']:
            self.assertEqual(row['members'][case['id']], 'UNSUPPORTED')
            code = 'UNSUPPORTED_MEASURE' if case['definition']['policies'] else 'UNSUPPORTED_OPERATION'
            with self.assertRaisesRegex(ValueError, '^' + code + '$'):
                qualification.evaluate(request(case['definition'], case))
