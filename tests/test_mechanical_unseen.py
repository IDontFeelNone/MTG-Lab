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
