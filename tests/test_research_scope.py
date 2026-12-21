"""Relay is an original synthetic game. All parentage and dependency oracles are manual."""
from dataclasses import replace
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

import factual_admission_fixture as fixture
from private_research import scope, scope_structure


class OperationPolicy(unittest.TestCase):
    def test_preflight_before_any_io_parser_or_processor(self):
        class Hostile(str):
            def __eq__(self, other):
                raise AssertionError("unexpected comparison")
            def __fspath__(self):
                raise AssertionError("unexpected locator")

        with (patch("builtins.open", side_effect=AssertionError),
              patch("io.open", side_effect=AssertionError),
              patch("os.open", side_effect=AssertionError),
              patch("subprocess.Popen", side_effect=AssertionError),
              patch.object(scope, "_fixture", side_effect=AssertionError),
              patch.object(scope, "sha256_identity", side_effect=AssertionError),
              patch.object(scope_structure, "_parse", side_effect=AssertionError)):
            for source in ("cr", "mixed", "oracle", "mtgjson", "history", Hostile("authored")):
                for operation in ("acquire", "read", "checksum", "parse", "retain_structure",
                                  "retain_raw", "export_to_model", "redistribute"):
                    with self.subTest(source=source, operation=operation):
                        with self.assertRaises(scope.Refused):
                            scope.require(source, "relay-1", operation)
                with self.assertRaises(scope.Refused):
                    scope.index(source=source)
            for release in (Hostile("relay-1"), Path("relay-1"), "relay-1\x00", True, "/bad"):
                with self.assertRaises(scope.Refused):
                    scope.index(release)
            for processor in (Hostile("native"), "service", "ai", "backup", None):
                with self.assertRaises(scope.Refused):
                    scope.index(processor=processor)

    def test_operation_isolation(self):
        granted = scope.require("history", "land-v1", "observe")
        self.assertFalse(granted["execution"] or granted["export"] or granted["canonical_authority"])
        granted["execution"] = True
        self.assertFalse(scope.require("history", "land-v1", "observe")["execution"])
        for args in (("history", "land-v1", "read"), ("history", "land-v1", "parse"),
                     ("history", "land-v2", "observe"), ("authored", "relay-1", "execute"),
                     ("authored", "relay-1", "export"), ("authored", "relay-1", "observe")):
            with self.subTest(args=args), self.assertRaises(scope.Refused):
                scope.require(*args)
        old = scope.rules_basis()
        self.assertEqual(set(old["historical"]["operations"].values()), {"NOT_ESTABLISHED"})
        self.assertFalse(old["new_source_authority"])
        self.assertIsNone(old["global_denominator"])
        with self.assertRaisesRegex(scope.Refused, "CR_SOURCE_HOLD"):
            scope.index(old["historical"]["binding"]["effective_date"], source="cr")

    def test_only_scoped_derivative(self):
        with TemporaryDirectory() as root:
            profile = fixture.Fixture(root).profile
            pin = profile.receipt()["profile_id"]
            checked = scope.require_facts(profile, pin)
            self.assertEqual(checked["evidence"], dict(profile_id=pin))
            self.assertFalse(checked["canonical_authority"])
            basis, = profile.bases
            for other, expected in (
                (profile, "stale"),
                (profile.receipt(), pin),
                (replace(profile, retention_mode="retained-source"), pin),
                (replace(profile, material="MIXED_MTGJSON_RELEASE"), pin),
                (replace(profile, retention_profile="private-oracle-evidence-v1"), pin),
                (replace(profile, bases=(replace(basis, disposition="NOT_ESTABLISHED"),)), pin),
            ):
                with self.assertRaises(scope.Refused):
                    scope.require_facts(other, expected)
            host_only = replace(profile, bases=(replace(basis, kind="INTERNAL_POLICY"),))
            with self.assertRaises(scope.Refused):
                scope.require_facts(host_only, host_only.receipt()["profile_id"])


class Relay(unittest.TestCase):
    def test_versioned_index_without_source(self):
        one = scope.index()
        self.assertEqual([one[name] for name in ("chapters", "sections", "units", "included",
                                                 "closed_links")], [1, 2, 8, 7, 5])
        self.assertEqual(one["missing"], ["823.9"])
        self.assertEqual(one["excluded"], ["812.4"])
        self.assertEqual(one["unavailable"], ["812.3", "812.5"])
        nodes = {node["number"]: node for node in one["nodes"]}
        self.assertNotIn("812.4", nodes)
        self.assertEqual(nodes["811.1a"]["parent"], "811.1")
        self.assertEqual(nodes["811.1a"]["continuations"], 1)
        self.assertEqual(nodes["812.1"]["links"], ["811.1a"])
        self.assertFalse(one["semantic_acceptance"] or one["execution"])
        for fragment in ("Signals", "Routing", "bead", "canal", "bank", "Reserved"):
            self.assertNotIn(fragment, json.dumps(one))
        self.assertEqual(one, scope.index())
        self.assertNotEqual(one["report_id"], scope.index("relay-2")["report_id"])

    def test_direct_inherited_and_transitive_invalidation(self):
        for old, new in (("relay-1", "relay-2"), ("relay-2", "relay-1")):
            report = scope.compare(old, new)
            self.assertEqual(report["changed"], ["811.1a"])
            self.assertEqual(report["affected"], ["811.1a", "812.1", "812.1a", "812.2"])
            self.assertTrue(report["refresh_all_release_bindings"])
            self.assertEqual(report["subjects"]["route"]["impacted"], ["812.2"])
            self.assertEqual(report["subjects"]["pulse"]["impacted"], [])
            self.assertEqual(report["subjects"]["defer"]["unavailable"], ["812.3"])
        self.assertFalse(scope.compare(new="relay-1")["affected"])
        for dependencies in ({}, {str(i): ["812.1"] for i in range(33)}, ["812.1"],
                             {"x": ["812.1", "812.1"]}, {"x": ["8"]}, {"x": [None]}):
            with self.assertRaises(scope.Refused):
                scope.compare(dependencies=dependencies)

    def test_replay_is_fresh_and_bound_to_subjects(self):
        deps = {"signal": ["812.1"]}
        report = scope.compare(dependencies=deps)
        saved = json.dumps(report, separators=(",", ":"), sort_keys=True).encode()
        controls = dict(old="relay-1", new="relay-2", expected_id=report["report_id"], dependencies=deps)
        self.assertEqual(report, scope.replay(saved, **controls))
        for patch_fields in (dict(new="relay-1"), dict(dependencies={"signal": ["812.2"]}),
                             dict(expected_id="wrong"), dict(old="relay-2")):
            with self.assertRaises(scope.Refused):
                scope.replay(saved, **(controls | patch_fields))
        report.pop("report_id")
        report["execution"] = True
        forged = scope._pin(report)
        body = json.dumps(dict(report, report_id=forged), separators=(",", ":"), sort_keys=True).encode()
        with self.assertRaises(scope.Refused):
            scope.replay(body, **(controls | {"expected_id": forged}))

    def test_malformed_fixtures_and_drift(self):
        one = scope._fixture("relay-1")
        with (patch.object(scope, "_fixture", return_value=one),
              patch.object(scope_structure, "_parse", side_effect=AssertionError)):
            with self.assertRaisesRegex(scope.Refused, "FIXTURE_DRIFT"):
                scope.index("relay-2")
        malformed = (
            one.replace(b"relay-1", b"relay-2"),
            one.replace(b"811.1. Place", b"811.2. Place"),
            one.replace(b"811.1. Place", b"811.01. Place"),
            one.replace(b"812.3. Defer", b"812.2. Defer"),
            one.replace(b"812.3. Defer", b"812.9. Defer"),
            one.replace(b"812.3. Defer", b"812.3. " + b"a"*257),
            one.replace(b"8. Signals", b"  Signals"),
            one.replace(b"  Move", b"   Move"),
            one.replace(b"  Move", b"  812.3. Move"),
            one.replace(b"rule 823.9", b"rule 823.X"),
            one.replace(b"rule 823.9", b"rule 823.9 and 812.4"),
            one.replace(b"rule 823.9", b"rule 823.9 and rule 823.9"),
            one.replace(b"rule 823.9", b"rule 823.9.1"),
            one.replace(b"\n", b"\r\n"), one[:-1], one + b"\xff\n", one*200,
            one + b"9. End\n", one + b"912. End\n",
        )
        for i, raw in enumerate(malformed):
            with self.subTest(i=i), self.assertRaises(scope.Refused):
                scope_structure._parse(raw, "relay-1")
        for excluded in (("812.4", "812.4"), ("8",), ("823.9",)):
            with self.assertRaises(scope.Refused):
                scope_structure._parse(one, "relay-1", excluded=excluded)

    def test_reference_closure_matches_forward_walk(self):
        # Enumerate all 4^3 three-node graphs with one edge per node, including
        # a missing target. A forward walk is independent of reverse closure.
        labels = ("811.1", "811.2", "811.3")
        for targets in product((*labels, "811.4"), repeat=3):
            edges = dict(zip(labels, targets))
            text = "Relay walk\n8. Signals\n811. Canal\n" + "".join(
                f"{node}. See rule {dest}.\n" for node, dest in edges.items())
            unbound = []
            affected = []
            for root in labels:
                current = root
                seen = set()
                while current in edges and current not in seen:
                    seen.add(current)
                    current = edges[current]
                if current not in edges:
                    unbound.append(root)
                if "811.2" in seen:
                    affected.append(root)
            before = scope_structure._parse(text.encode(), "walk")
            changed = text.replace("Relay walk", "Relay next").replace("811.2. See", "811.2. Apply")
            after = scope_structure._parse(changed.encode(), "next")
            with self.subTest(targets=targets):
                self.assertEqual(before.report()["unavailable"], unbound)
                self.assertEqual(before.impact(after, {"x": list(labels)})["affected"], affected)

    def test_cycle_and_capacity(self):
        base = b"Relay key\n8. Signals\n811. Route\n"
        cycle = base + b"811.1. See rule 811.2.\n811.2. See rule 811.1 and rule 813.7.\n"
        result = scope_structure._parse(cycle, "key").report()
        self.assertEqual(result["unavailable"], ["811.1", "811.2"])
        self.assertEqual(result["closed_links"], 0)
        raw = base + b"".join(f"811.{i}. Pulse.\n".encode() for i in range(1, 255))
        self.assertEqual(scope_structure._parse(raw, "key").report()["units"], 254)
        with self.assertRaises(scope.Refused):
            scope_structure._parse(raw + b"811.255. Extra.\n", "key")
