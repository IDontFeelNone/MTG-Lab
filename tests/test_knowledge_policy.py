"""Native post-V1 standing operation exercises on disposable authenticated-host stand-ins."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from evidence.contracts import sha256_identity
from private_research import cohorts
from private_research.scope import Refused
from research_knowledge import cards, local, policy
from test_knowledge_document import sample_release

FIRST, NEXT = "2026-12-01", "2026-12-02"


class Host:
    """Model independent custody by changing the pin only after an explicit test action."""
    def __init__(self, home, source, inputs):
        self.root = Path(home)
        for name in ("checkpoints", "approvals", "inputs"):
            folder = self.root / (".mtglab-" + name)
            folder.mkdir(mode=0o700)
            setattr(self, name, folder)
        self.source = source
        self.processor = policy.implementation()
        scope = dict(policy.PROFILE, source=source, processor=self.processor,
                     material=policy.MATERIALS[source], basis="qualified-determination",
                     evidence="1"*64, conditions="2"*64, owner_scope="3"*64,
                     valid_from=int(time.time())-60, expires=int(time.time())+3600)
        releases = {}
        for d, data in inputs.items():
            sha = sha256_identity(data)
            self.write(self.inputs / sha, data)
            releases[d] = dict(sha256=sha, bytes=len(data), conditions=scope["conditions"],
                               scope=sha256_identity(scope), provenance="4"*64, revoked=False)
        signer = Ed25519PrivateKey.generate()
        self.write(self.checkpoints / (source + "-issuer"), signer.public_key().public_bytes_raw())
        message = b"MTGLAB-STANDING-RESEARCH-V2\x00" + json.dumps(
            scope, separators=(",", ":"), sort_keys=True).encode()
        self.ledger = dict(scope=scope, releases=releases, revoked=False,
                           signature=signer.sign(message).hex())
        self.save()

    @staticmethod
    def write(path, data):
        path.write_bytes(data)
        path.chmod(0o600)

    def save(self, replace_checkpoint=True):
        raw = json.dumps(self.ledger, sort_keys=True).encode()
        self.write(self.approvals / self.source, raw)
        if replace_checkpoint:
            self.write(self.checkpoints / self.source, sha256_identity(raw).encode())

    def home(self):
        return patch.object(local.pwd, "getpwuid", return_value=SimpleNamespace(pw_dir=str(self.root)))


class Standing(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.raw = sample_release(FIRST)
        self.host = Host(t.name, "cr", {FIRST: self.raw, NEXT: sample_release(NEXT).replace(
            b"blue peg", b"violet peg")})

    def test_equivalent_release_and_actual_child(self):
        h = self.host
        before = sorted(h.root.rglob("*"))
        with h.home():
            result = local.inspect_release("cr", NEXT, previous=FIRST)
            self.assertEqual(result["current"], result["previous"])
            self.assertGreater(result["impact"]["affected"], 1)
            self.assertEqual(result["current"]["definitions"], 2)
            self.assertGreater(result["current"]["parsed_units"], 10)
            self.assertEqual(result["impact"]["changed"], 1)
            self.assertEqual(result["impact"]["affected_projections"], 0)
            self.assertEqual(result["impact"]["unresolved_families"], len(cards.rule_dependencies()))
            self.assertFalse(result["current"]["semantic_acceptance"] or result["current"]["execution"])
            self.assertEqual(result, local.inspect_release("cr", NEXT, previous=FIRST))
        self.assertEqual(before, sorted(h.root.rglob("*")))
        self.assertNotIn("violet", json.dumps(result))
        self.assertNotIn(sha256_identity(self.raw), json.dumps(result))

    def test_structural_impact_reaches_the_registry(self):
        # Only numeral relationships are borrowed. The statements are original.
        template = b"""Beacon Circuit Comprehensive Rules
Effective December DAY, 2026
Contents
1. Entry
100. Begin
4. Handshake
405. Turns
6. Signaling
605. Flashes
Glossary
Credits
1. Entry
100. Begin
100.1. Choose a board.
4. Handshake
405. Turns
405.6. Turn the prism.
405.6c Return control.
6. Signaling
605. Flashes
605.1. Load the disk.
605.1a Insert a bead.
605.3. Rotate the disk.
605.3a See rule 605.3b.
605.3b Shine the lamp.
605.3c Seal the entry.
Glossary
Bead
A blue disk.
Credits
Authored locally.
"""
        a = local.document._parse(template.replace(b"DAY", b"1"), FIRST)
        b = local.document._parse(template.replace(b"DAY", b"2").replace(
            b"Shine the lamp", b"Dim the lamp"), NEXT)
        delta = local._impact(a, b)
        self.assertFalse(delta["semantic_acceptance"])
        self.assertEqual(delta["unresolved_families"], 0)
        self.assertGreater(delta["affected_projections"], 0)
        self.assertLess(delta["affected_families"], delta["tracked_families"])
        self.assertNotIn("subjects", delta)

    def test_unresolved_basis_does_not_prevent_original_implementation(self):
        h = self.host
        h.ledger["scope"]["basis"] = "NOT_ESTABLISHED"
        h.save()
        with h.home(), patch.object(local.subprocess, "run", side_effect=AssertionError):
            with self.assertRaises(Refused):
                local.inspect_release("cr", FIRST)
        self.assertIn("Sol Ring", cards.families())
        decisions = policy.decisions()
        self.assertEqual(decisions["original_functional_implementation"], "SUPPORTED")
        self.assertEqual(decisions["external_processor"], "NOT_GRANTED")
        self.assertEqual(decisions["real_execution"], "NOT_GRANTED")
        # A review record or computed result cannot act as a live grant.
        with self.assertRaises(ValueError), patch.object(cohorts, "admit_factual_cohort",
                                                        side_effect=AssertionError):
            cohorts.commit(h.ledger, None, True, expected_parent=None, expected_manifest_id="x")

    def test_authority_precedes_open_and_transfer(self):
        h = self.host
        clean = json.dumps(h.ledger)
        old_open = os.open

        def control_only(path, *args, **kwargs):
            self.assertNotIn(h.inputs, Path(path).parents)
            return old_open(path, *args, **kwargs)

        for place, key, value in (("scope", "expires", 1), ("scope", "environment", "cloud"),
                                  ("scope", "transfer", "ai"), ("scope", "processor", "other"),
                                  ("row", "conditions", "d"*64), ("row", "revoked", True),
                                  ("ledger", "revoked", True), ("row", "provenance", ""),
                                  ("row", "scope", "b"*64), ("row", "bytes", 8*1024**2+1)):
            h.ledger = json.loads(clean)
            {"scope": h.ledger["scope"], "row": h.ledger["releases"][NEXT],
             "ledger": h.ledger}[place][key] = value
            h.save()
            with self.subTest(key=key), h.home(), patch("os.open", side_effect=control_only), \
                    patch.object(local.subprocess, "run", side_effect=AssertionError):
                with self.assertRaises(Refused):
                    local.inspect_release("cr", NEXT, previous=FIRST)
        h.ledger = json.loads(clean)
        h.save(False)
        with self.assertRaisesRegex(Refused, "CHECKPOINT"), h.home():
            local.inspect_release("cr", FIRST)
        h.save()
        with h.home(), patch.object(local.subprocess, "run", side_effect=AssertionError):
            for arg in ("ai", "public", "retain", "scryfall", "admit"):
                with self.subTest(arg=arg), self.assertRaises(Refused):
                    local.inspect_release(arg, FIRST)
            for value in ("../", FIRST + " ", "2026-12-32", None, True):
                with self.subTest(d=value), self.assertRaises(Refused):
                    local.inspect_release("cr", value)

    def test_forged_authority_and_recomputed_manifest(self):
        h = self.host
        scope = h.ledger["scope"]
        scope["evidence"] = "d"*64
        h.ledger["releases"][FIRST]["scope"] = sha256_identity(scope)
        h.ledger["signature"] = Ed25519PrivateKey.generate().sign(policy.review_message(scope)).hex()
        h.save()
        with h.home(), patch.object(local.subprocess, "run", side_effect=AssertionError):
            with self.assertRaisesRegex(Refused, "NOT_AUTHENTICATED"):
                local.inspect_release("cr", FIRST)

    def test_revoke_during_processor_and_output_injection(self):
        h = self.host

        def revoke(*args, **kw):
            h.ledger["revoked"] = True
            h.save()
            return SimpleNamespace(returncode=0, stderr=b"", stdout=b'{"current":{"rules":1}}')

        with h.home(), patch.object(local.subprocess, "run", side_effect=revoke):
            with self.assertRaisesRegex(Refused, "REVOKED"):
                local.inspect_release("cr", FIRST)
        for d in ({"rules": "forbidden"}, {"raw": 1}, {"source": []}, {"rules": -1}):
            with self.assertRaises(Refused):
                local._counts(d)

    def test_failed_cli_and_file_controls(self):
        h = self.host
        src = h.inputs / sha256_identity(self.raw)
        marker = b"PrivateOrchid"
        src.write_bytes(marker + self.raw[len(marker):])
        output = io.StringIO()
        with h.home(), contextlib.redirect_stdout(output):
            self.assertEqual(local.main(["cr", FIRST]), 2)
        self.assertEqual(json.loads(output.getvalue()), {"refused": "LOCAL_PROCESSOR_REFUSED"})
        self.assertNotIn(marker.decode(), output.getvalue())
        src.chmod(0o644)
        with self.assertRaises(Refused):
            policy._private_file(src, len(self.raw))
        src.chmod(0o600)
        alias = h.root / "other"
        alias.hardlink_to(src)
        with self.assertRaises(Refused):
            policy._private_file(src, len(self.raw))
        src.unlink()
        src.symlink_to(alias)
        with self.assertRaises(Refused):
            policy._private_file(src, len(self.raw))
