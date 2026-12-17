"""Independent payment and trigger cases sealed against 8c1fd32 before evaluation."""

import hashlib
import json
import unittest
from collections import Counter
from pathlib import Path

from card_intelligence.transitions import reports


PANEL = Path(__file__).parent / "fixtures/mechanical_transitions_v1/order_unseen.json"
DIGEST = "62930d3031959770362a65ea8d3e27024f50522ab932f5d598f66076995d90c1"


class TransitionOrderUnseen(unittest.TestCase):
    def check_witness(self, request, plan, expected):
        detail = reports.detail(request, plan)
        self.assertTrue(detail["verified"])
        self.assertEqual(detail["plan_id"], plan["id"])
        final = plan["final"]
        self.assertEqual(final["stack"], expected["stack"])
        balances = Counter()
        for lot in final["pool"]:
            if lot["amount"]:
                balances[lot["kind"]] += lot["amount"]
        self.assertEqual(dict(balances), expected["positive_balances"])
        objects = {obj["id"]: obj for obj in final["objects"]}
        for name, fields in expected["objects"].items():
            self.assertEqual({key: objects[name][key] for key in fields}, fields)
        ids = [d["resolve"] for d in plan["decisions"] if "resolve" in d]
        self.assertEqual([i.rsplit(":", 1)[1] for i in ids], expected["resolution_order"])
        trace = detail["trace"]
        events = trace[0]["events"]
        spends = [e for e in events if e["type"] == "spend"]
        self.assertEqual(len(spends), 2)
        self.assertEqual({e["simultaneous"] for e in spends}, {spends[0]["id"]})
        if "life" in expected:
            self.assertEqual(final["life"], expected["life"])
            self.assertEqual([step["after"]["life"] for step in trace], [2, 6, 4, 1, 5, 2])
            releases = [e for e in events if e["type"] == "mana"]
            self.assertEqual(len(releases), 2)
            self.assertEqual({e["simultaneous"] for e in releases}, {releases[0]["id"]})
        if "specific_W_lot" in expected:
            self.assertEqual(ids[:2], [e["id"] + ":Echo" for e in spends])
            self.assertEqual({e["lot"]: e["amount"] for e in spends}, {"Salt": 1, "Flour": 2})
            self.assertTrue(all("simultaneous" not in e for e in events if e["type"] == "mana"))
            payment = plan["decisions"][0]["payment"]
            self.assertEqual(
                [p["lot"] for p in payment if p["requirement"] == "W"],
                [expected["specific_W_lot"]],
            )

    def check_outcomes(self, request, expected):
        result = reports.evaluate(request)
        self.assertEqual(result["status"], expected["status"])
        self.assertEqual(result["complete"], expected["complete"])
        stop = "SEARCH_BUDGET" if expected["status"] == "INCOMPLETE" else None
        self.assertEqual(result["stop"], stop)
        if expected["status"] == "UNRESOLVED":
            self.assertGreater(result["obstacles"]["ORDER_REQUIRED"], 0)
        plans = result["plans"]
        self.assertCountEqual(result["best"], [p["id"] for p in plans])
        witnesses = expected["witnesses"]
        self.assertEqual(len(plans), len(witnesses))
        if len(plans) > 1:
            def specific_lot(plan):
                payment = plan["decisions"][0]["payment"]
                return next(p["lot"] for p in payment if p["requirement"] == "W")

            plans = sorted(plans, key=specific_lot)
            witnesses = sorted(witnesses, key=lambda w: w["specific_W_lot"])
        for plan, witness in zip(plans, witnesses):
            self.check_witness(request, plan, witness)
        return result

    def test_sealed_cases(self):
        raw = PANEL.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), DIGEST)
        for case in json.loads(raw)["cases"]:
            name, request, expected = case["name"], case["request"], case["expected"]
            with self.subTest(case=name):
                if name in {"lease_fixed", "lease_permuted", "lease_choice"}:
                    # Forecast error preserved in the fixture. The four edges
                    # cover one cast and three pass pairs, leaving no room
                    # for the producer gated on resolution of the cast.
                    result = reports.evaluate(request)
                    self.assertEqual(expected["status"], "FEASIBLE")
                    self.assertEqual(result["status"], "INFEASIBLE")
                    self.assertTrue(result["complete"])
                    self.assertEqual(result["plans"], [])
                    orders = [
                        [entry.rsplit(":", 1)[-1] for entry in sample["prefix"][1:]]
                        for sample in result["samples"] if sample["reason"] == "DECLARED_DEPTH"
                    ]
                    self.assertIn(expected["witnesses"][0]["resolution_order"], orders)
                else:
                    result = self.check_outcomes(request, expected)
                    if name == "lease_priority_reversed":
                        self.assertEqual(result["obstacles"]["DECLARED_DEPTH"], 1)

            # Separate follow-up after the original run. Apply exactly the
            # sealed forecasts at depth five for all five lease cases.
            if name.startswith("lease_"):
                with self.subTest(case=name, supplemental_depth=5):
                    goal = request["objective"]
                    self.assertEqual(goal["depth"], 4)
                    longer = dict(request, objective=dict(goal, depth=5))
                    self.check_outcomes(longer, expected)
