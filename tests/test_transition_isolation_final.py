"""Independent target and listener challenges sealed before evaluation."""

import hashlib
import json
import unittest
from copy import deepcopy
from pathlib import Path

from card_intelligence.transitions import reports


FIXTURE = Path(__file__).parent / "fixtures/mechanical_transitions_v1/isolation_final.json"
SHA256 = "0608248214bd23c0085bfee3e71cd89384ee028d4552c620092c7e819dcaa8e4"


class TransitionIsolationFinal(unittest.TestCase):
    def test_sealed_histories(self):
        data = FIXTURE.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), SHA256)
        for case in json.loads(data):
            with self.subTest(case=case["name"]):
                request = case["request"]
                expected = case["expected"]
                report = reports.evaluate(deepcopy(request))
                self.assertEqual(report["status"], expected["status"], case["why"])
                gap = expected["gap"]
                self.assertEqual(set(report["gaps"]), {gap} if gap else set())
                self.assertEqual(report["complete"], gap is None)
                plans = report["plans"]
                best = [] if gap else [plan["id"] for plan in plans]
                self.assertCountEqual(report["best"], best)

                histories = []
                for plan in plans:
                    audit = reports.detail(deepcopy(request), plan)
                    self.assertIs(audit["verified"], True)
                    self.assertEqual(audit["plan_id"], plan["id"])
                    self.assertEqual(audit["input_id"], report["input_id"])
                    first, *passes = plan["decisions"]
                    payment, = first["payment"]
                    self.assertEqual(payment["amount"], 1)
                    self.assertLessEqual(len(first["costs"]), 1)
                    self.assertEqual(plan["final"]["stack"], [])
                    histories.append({
                        "lot": payment["lot"],
                        "tap": first["costs"][0] if first["costs"] else None,
                        "resolved": [step["resolve"].rsplit(":", 1)[-1] for step in passes],
                    })
                self.assertCountEqual(histories, expected["histories"], case["why"])
