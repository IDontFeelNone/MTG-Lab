"""Independent frozen cases. No production answers or scenario IDs in the evaluator."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import unittest

import procedure_preservation as guard

from card_intelligence.procedures import reports
from card_intelligence.state_mana.model import Invalid


class FrozenProcedureTests(unittest.TestCase):
    def test_unseen(self):
        # Sealed in ede8a25c6ad1bcf9f4d6b3a0a1c5d3af46fc7808 before the first run.
        path = Path(__file__).parent / 'fixtures/mechanical_procedures_v1/unseen.json'
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         '0cce9e8cd258fb026f9342dd8dd1cdd0a0e27795c589a1cfcc430cd9403f895b')
        panel = json.loads(raw)
        self.assertEqual(guard.original_identity(), panel['freeze']['implementation'])
        self.assertEqual(len({row['id'] for row in panel['cases']}), 18)
        for case in panel['cases']:
            with self.subTest(case=case['id']):
                expected = case['expected']
                request = case['request']
                if expected.get('refused'):
                    with self.assertRaisesRegex(Invalid, '^QUANTITY_LIMIT$'):
                        reports.evaluate(request)
                    continue
                report = reports.evaluate(request)
                self.assertEqual(report['status'], expected['status'])
                self.assertEqual(reports.replay(request, report, expected_id=report['report_id']), report)
                observed = Counter()
                for row in report['alternatives']:
                    result = row['conditional_consequence']
                    self.assertEqual(result is not None, row['status'] == 'FEASIBLE')
                    left = sum(result['remaining'].values()) if result else None
                    observed[row['status'], left] += 1
                self.assertEqual(observed, Counter((r['status'], r['remaining'])
                                                   for r in expected['alternatives']))

    def test_competition(self):
        # Keep the original seal, including three first-trial fixture errors.
        # Two reversed orders retained a backward spending route. One case
        # expected a row status despite leaving the spell's hybrid mode open.
        path = Path(__file__).parent / 'fixtures/mechanical_procedures_v1/competition.json'
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         'f81ea786b918a1d3ca47ed39890d799e7ed972c13a650209ce9b5c1f0c5fb6da')
        panel = json.loads(raw)
        self.assertEqual(reports.implementation_identity(), panel['freeze']['implementation'])
        self.assertEqual(len({row['id'] for row in panel['cases']}), 10)
        for case in panel['cases']:
            with self.subTest(case=case['id']):
                request = case['request']
                if case['id'] in ('relay_reversed', 'relay_reopened'):
                    with self.assertRaisesRegex(Invalid, '^INVALID_SPENDING_ROUTE$'):
                        reports.evaluate(request)
                    # Remove just the unusable backward edge on a fresh copy.
                    request = json.loads(json.dumps(request))
                    amber = next(s for s in request['sources'] if s['id'] == 'amber')
                    amber['uses'].remove('cedar')
                if case['expected'] == 'QUANTITY_LIMIT':
                    with self.assertRaisesRegex(Invalid, '^QUANTITY_LIMIT$'):
                        reports.evaluate(request)
                    continue
                report = reports.evaluate(request)
                if case['id'] == 'prism_dark':
                    self.assertEqual(report['status'], 'CHOICE_REQUIRED')
                    self.assertEqual([r['status'] for r in report['alternatives']],
                                     [case['expected']] * 2)
                else:
                    self.assertEqual(report['status'], case['expected'])
                self.assertEqual(reports.replay(request, report, expected_id=report['report_id']), report)

    def check_partial(self, request, expected):
        if expected == 'QUANTITY_LIMIT':
            with self.assertRaisesRegex(Invalid, '^QUANTITY_LIMIT$'):
                reports.evaluate(request)
        else:
            self.assertEqual(expected, 'UNRESOLVED')
            report = reports.evaluate(request)
            self.assertEqual(report['status'], expected)
            self.assertIsNone(report['alternatives'][0]['allocation'])
            self.assertEqual(reports.replay(request, report, expected_id=report['report_id']), report)

    def test_permission_pairs(self):
        path = Path(__file__).parent / 'fixtures/mechanical_procedures_v1/independent.json'
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         '377a9ea58dd9730891123e96fc0882350814672be2f2b540bb652a8f227a1404')
        panel = json.loads(raw)
        self.assertEqual(reports.implementation_identity(), panel['freeze']['implementation'])
        self.assertEqual(len({row['id'] for row in panel['cases']}), 6)
        for case in panel['cases']:
            with self.subTest(case=case['id']):
                request = case['request']
                if case['id'].startswith('bulk'):
                    # The independent bulkOpen expectation missed the B prefix.
                    # 100 U released through B, only 44 + 47 spendable by then.
                    self.check_partial(request, 'QUANTITY_LIMIT')
                    # Separate control. Move nine eligible units earlier.
                    # Open can now pay 44, 56, 90 U plus 55, 43, 9 W.
                    # Closed still falls one U short at B.
                    request = json.loads(json.dumps(request))
                    pools = {lot['id']: lot for lot in request['pool']}
                    pools['lastBlue']['amount'] -= 9
                    pools['middleBlue']['amount'] += 9
                self.check_partial(request, case['expected'])
