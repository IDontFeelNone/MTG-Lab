"""Synthetic sibling-isolation cases sealed before the first frozen run."""

import hashlib
import json
import unittest
from pathlib import Path

from card_intelligence.transitions import reports


FIXTURE = Path(__file__).parent / "fixtures/mechanical_transitions_v1/isolation_unseen.json"
DIGEST = "97c03c6be39d9dc269e918e246a0e7c1ae065ba152fd230d1b93ddefdb6decce"


class IsolationUnseen(unittest.TestCase):
    def test_sealed_cases(self):
        raw = FIXTURE.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), DIGEST)
        for case in json.loads(raw)["cases"]:
            with self.subTest(case=case["name"]):
                request, expected = case["request"], case["expected"]
                report = reports.evaluate(request, prune=True)
                plans = report["plans"]
                self.assertIsNone(report["stop"])
                self.assertEqual(len(plans), expected["plan_count"])
                self.assertEqual(report["complete"], expected["complete"])
                self.assertEqual(len(report["best"]), expected["best_count"])
                if expected["complete"]:
                    self.assertCountEqual(report["best"], [p["id"] for p in plans])
                for plan in plans:
                    self.assertEqual(plan["order"], expected["commits"])
                    self.assertTrue(reports.detail(request, plan)["verified"])
                if "payment_lots" in expected:
                    lots = [p["decisions"][0]["payment"][0]["lot"] for p in plans]
                    self.assertCountEqual(lots, expected["payment_lots"])
                gap = expected["gap"]
                self.assertEqual(set(report["gaps"]), {gap} if gap else set())
                self.assertTrue(all(n > 0 for n in report["gaps"].values()))
                self.assertEqual(report["status"], expected["status"])
