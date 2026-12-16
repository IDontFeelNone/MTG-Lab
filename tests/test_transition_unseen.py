"""Compare against the twenty independent predictions sealed before execution."""

import hashlib
import json
import unittest
from pathlib import Path

from card_intelligence.transitions import reports


FIXTURE = Path(__file__).parent / "fixtures/mechanical_transitions_v1/unseen.json"
DIGEST = "9233795966cde69a7739b2ca9401252b26eb5e85b3fe9696170d561033a2c390"


def payment(row):
    lot = row["lot"]
    if ":" in lot:  # Each releasing label has just one component and one use.
        lot = "@" + lot.split(":")[0]
    return f"{row['action']} {lot} {row['requirement']} {row['amount']}"


def projection(plan, fields):
    final = plan["final"]
    objects = {obj["id"]: obj for obj in final["objects"]}
    steps = plan["decisions"]
    result = {
        "order": plan["order"],
        "pay": sorted(payment(row) for step in steps for row in step.get("payment", [])),
        "life": final["life"],
        "remaining": {x["id"]: x["amount"] for x in final["pool"] if x["amount"]},
        # The history retains multiplicity even for two instances of one listener.
        "resolved": [s["resolve"].split(":")[-1] for s in steps if "resolve" in s],
        "gens": {key: final["generations"][key] for key in fields.get("gens", {})},
    }
    for name, field in (("zones", "zone"), ("controllers", "controller"), ("tapped", "tapped")):
        result[name] = {key: objects[key][field] for key in fields.get(name, {})}
    return {key: result[key] for key in fields}


class UnseenTransitions(unittest.TestCase):
    def test_predictions(self):
        data = FIXTURE.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), DIGEST)
        cases = json.loads(data)["cases"]
        self.assertEqual(len(cases), 20)
        for name, case in cases.items():
            with self.subTest(case=name):
                query, expected = case["query"], case["expect"]
                result = reports.evaluate(query)
                self.assertEqual(result["status"], expected["status"], case["rationale"])
                self.assertIs(result["complete"], expected.get("complete", False))
                plans = result["plans"]
                ids = [p["id"] for p in plans]
                self.assertEqual(len(ids), len(set(ids)))
                self.assertEqual(len(result["best"]), expected.get("ties", 0))
                self.assertCountEqual(result["best"], ids)
                predictions = expected["plans"]
                self.assertEqual(len(plans), len(predictions))
                if not plans:
                    continue
                for plan in plans:
                    self.assertEqual(plan["final"]["stack"], [])
                    audit = reports.detail(query, plan)
                    self.assertIs(audit["verified"], True)
                    self.assertEqual(audit["plan_id"], plan["id"])
                self.assertCountEqual(
                    [projection(p, predictions[0]) for p in plans],
                    [dict(p, pay=sorted(p["pay"])) for p in predictions],
                )
                if name == "coupons":
                    # Equal six-life projections must select different spend events.
                    choices = [tuple(p["decisions"][0]["listeners"]) for p in plans]
                    pair = next(c for c in choices if len(c) == 2)
                    self.assertNotEqual(*pair)
                    self.assertCountEqual(choices, [pair, pair[:1], pair[1:]])
