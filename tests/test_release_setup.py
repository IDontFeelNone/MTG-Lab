"""Disposable authorizations and authored originals only. No real account changes."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from evidence.contracts import sha256_identity
from release_intelligence import companion, setup
from research_knowledge import policy
from test_knowledge_document import sample_release
from test_knowledge_policy import FIRST, NEXT, Host
from test_knowledge_population import as_data, row


class Wizard(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(setup.pwd, "getpwuid",
                                       return_value=SimpleNamespace(pw_dir=str(self.home))))
        self.enterContext(patch.dict(os.environ, {"HOME": "/wrong-account"}))
        self.checkpoints = self.home / ".mtglab-checkpoints"
        self.active = self.home / ".mtglab-approvals"
        self.inbox = self.home / ".mtglab-inbox"
        self.inputs = self.home / ".mtglab-inputs"
        self.steps = []

    def call(self, *args, choices=(), status=0):
        out = io.StringIO()
        with redirect_stdout(out), patch("builtins.input", side_effect=choices) as choose:
            result = setup.main(args)
        self.steps.append((len(args) > 0, choose.call_count))
        text = out.getvalue()
        self.assertEqual(result, status, text)
        for private in (str(self.home), FIRST, NEXT, "Beacon Circuit", "private-canary"):
            self.assertNotIn(private, text)
        return text

    def stage(self, source="cr", data=None):
        # This fixture simulates the already authenticated accountable channel.
        raw = sample_release(FIRST) if data is None else data
        host = Host(self.enterContext(tempfile.TemporaryDirectory()), source, {FIRST: raw})
        setup._prepare(self.home)
        for path in host.checkpoints.iterdir():
            path.rename(self.checkpoints / path.name)
        (host.approvals / source).rename(self.inbox / source)
        (host.inputs / sha256_identity(raw)).rename(self.inputs / (source + ".pending"))
        return host

    def publish_update(self, host):
        host.save()
        (host.checkpoints / host.source).replace(self.checkpoints / host.source)
        (host.approvals / host.source).replace(self.inbox / host.source)

    def test_unprovisioned_through_study_renewal_and_stop(self):
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertIn(policy.implementation(), self.call(choices=["1"]))
        self.assertEqual({p.name for p in self.home.iterdir()}, set(setup._FOLDERS))
        self.assertTrue(all(stat.S_IMODE(p.stat().st_mode) == 0o700 for p in self.home.iterdir()))
        host = self.stage()
        original = self.inputs / "cr.pending"
        inode = original.stat().st_ino
        issuer = self.checkpoints / "cr-issuer"
        original_key = issuer.read_bytes()
        self.call(choices=["2"])
        first = self.inputs / sha256_identity(sample_release(FIRST))
        self.assertEqual(first.stat().st_ino, inode)
        self.assertFalse(original.exists())
        self.assertIn('"parsed_units"', self.call(choices=["4"]))
        self.assertEqual(self.steps, [(False, 1)] * 3)

        # One equivalent release, unchanged operation and original signature.
        new = sample_release(NEXT)
        host.write(original, new)
        host.ledger["releases"][NEXT] = dict(host.ledger["releases"][FIRST],
                                              sha256=sha256_identity(new), bytes=len(new))
        self.publish_update(host)
        self.assertIn("CHECKPOINT_MISMATCH", self.call("check", "cr", status=2))
        self.call("install", "cr")
        self.assertIn('"parsed_units"', self.call("inspect", "cr"))
        self.assertEqual(self.steps[-2:], [(True, 0)] * 2)
        self.assertEqual(issuer.read_bytes(), original_key)
        self.assertEqual(first.read_bytes(), sample_release(FIRST))
        self.assertEqual((self.inputs / sha256_identity(new)).read_bytes(), new)

        # A local stop does not change the issuer or delete an original.
        pin = (self.checkpoints / "cr").read_bytes()
        self.call(choices=["8", ""])
        self.assertTrue((self.checkpoints / "cr").exists())
        self.call(choices=["8", "STOP"])
        self.assertEqual(self.steps[-1], (False, 2))
        self.call("revoke", "cr")
        self.assertFalse((self.checkpoints / "cr").exists())
        self.assertEqual((self.checkpoints / "cr-stopped").read_bytes(), pin)
        self.assertEqual(issuer.read_bytes(), original_key)
        for command in ("install", "recover", "inspect"):
            self.assertIn("MISSING_REGISTER", self.call(command, "cr", status=2))

    def test_real_bulk_worker_substitution_and_interruption_recovery(self):
        data = as_data([dict(row(1, 1), oracle_text="private-canary")])
        self.stage("scryfall", data)
        candidate = self.inputs / "scryfall.pending"
        candidate.write_bytes(data.replace(b"canary", b"CANARY"))
        self.assertIn("VERIFY_FAILED", self.call("install", "scryfall", status=2))
        self.assertFalse((self.active / "scryfall").exists())
        self.assertTrue(candidate.exists())
        candidate.write_bytes(data)
        with patch.object(os, "replace", side_effect=InterruptedError("private-canary")):
            self.assertIn("UNAVAILABLE", self.call("install", "scryfall", status=2))
        self.assertEqual((self.inputs / sha256_identity(data)).read_bytes(), data)
        self.assertFalse(candidate.exists())
        self.assertFalse((self.active / "scryfall").exists())
        self.assertTrue((self.inbox / "scryfall").exists())
        self.call(choices=["7"])
        self.assertEqual(self.steps[-1], (False, 1))
        inventory = {p: p.stat().st_ino for p in self.home.rglob("*")}
        self.call("recover", "scryfall")
        self.assertEqual(inventory, {p: p.stat().st_ino for p in self.home.rglob("*")})
        self.assertIn('"records": 1', self.call("inspect", "scryfall"))

    def test_independent_renewal_after_stop_and_interruption_after_publication(self):
        host = self.stage()
        key = Ed25519PrivateKey.generate()
        host.write(self.checkpoints / "cr-issuer", key.public_key().public_bytes_raw())
        scope = host.ledger["scope"]

        def issue():
            host.ledger["signature"] = key.sign(policy.review_message(scope)).hex()
            host.ledger["releases"][FIRST]["scope"] = sha256_identity(scope)
            self.publish_update(host)

        issue()
        self.call("install", "cr")
        self.call("revoke", "cr")
        # The prior register alone cannot reactivate the withdrawn checkpoint.
        (self.active / "cr").rename(self.inbox / "cr")
        self.assertIn("MISSING_REGISTER", self.call("recover", "cr", status=2))
        scope["expires"] += 60
        issue()
        sync = setup._sync

        def interrupt(directory):
            if directory == self.active:
                raise InterruptedError
            sync(directory)

        with patch.object(setup, "_sync", side_effect=interrupt):
            self.assertIn("UNAVAILABLE", self.call("install", "cr", status=2))
        self.assertFalse((self.inbox / "cr").exists())
        self.assertTrue((self.active / "cr").exists())
        self.call("recover", "cr")
        self.assertEqual(len(list(self.inputs.iterdir())), 1)

    def test_verify_live_authority_before_input_and_before_commit(self):
        host = self.stage()
        real_regular = policy._regular

        def controls_only(path, limit):
            self.assertNotIn(self.inputs, path.parents)
            return real_regular(path, limit)

        with patch.object(policy, "_regular", side_effect=controls_only), \
                patch.object(setup, "_verify") as verify:
            host.ledger["revoked"] = True
            host.save(False)
            (host.approvals / "cr").replace(self.inbox / "cr")
            self.assertIn("CHECKPOINT_MISMATCH", self.call("install", "cr", status=2))
            self.publish_update(host)
            self.assertIn("STUDY_REVOKED", self.call("install", "cr", status=2))
            host.ledger["revoked"] = False
            host.ledger["releases"][NEXT] = dict(host.ledger["releases"][FIRST], revoked=True)
            self.publish_update(host)
            self.assertIn("RELEASE_REVOKED", self.call("install", "cr", status=2))
            del host.ledger["releases"][NEXT]
            signature = host.ledger["signature"]
            host.ledger["signature"] = "0" * 128
            self.publish_update(host)
            self.assertIn("STUDY_NOT_AUTHENTICATED", self.call("install", "cr", status=2))
            host.ledger["signature"] = signature
            self.publish_update(host)
            with patch.object(policy.time, "time", return_value=host.ledger["scope"]["expires"]):
                self.assertIn("STUDY_NOT_CURRENT", self.call("install", "cr", status=2))
            verify.assert_not_called()

        def during_verification(*args):
            host.ledger["revoked"] = True
            self.publish_update(host)

        with patch.object(setup, "_verify", side_effect=during_verification):
            self.assertIn("STUDY_REVOKED", self.call("install", "cr", status=2))
        self.assertFalse((self.active / "cr").exists())
        self.assertTrue((self.inputs / "cr.pending").exists())

    def test_unsafe_slots_contention_and_forged_worker(self):
        self.stage()
        path = self.inputs / "cr.pending"
        with setup._locked():
            self.assertIn("BUSY", self.call("install", "cr", status=2))
        with patch.object(setup, "_verify") as verify:
            path.chmod(0o644)
            self.assertIn("UNSAFE_PRIVATE_INPUT", self.call("install", "cr", status=2))
            path.chmod(0o600)
            alias = self.home / "alias"
            alias.hardlink_to(path)
            self.assertIn("UNSAFE_PRIVATE_INPUT", self.call("recover", "cr", status=2))
            alias.unlink()
            path.rename(alias)
            path.symlink_to(alias)
            self.assertIn("UNSAFE_PRIVATE_INPUT", self.call("install", "cr", status=2))
            path.unlink()
            alias.rename(path)
            duplicate = self.inputs / sha256_identity(sample_release(FIRST))
            Host.write(duplicate, b"private-canary")
            self.assertIn("DUPLICATE_INPUT", self.call("install", "cr", status=2))
            with self.assertRaisesRegex(policy.Refused, "DUPLICATE_INPUT"):
                setup._place(path, duplicate)
            self.assertEqual(duplicate.read_bytes(), b"private-canary")
            duplicate.unlink()
            verify.assert_not_called()
        for output in (b"", b"verified private-canary"):
            fake = SimpleNamespace(returncode=0, stdout=output, stderr=b"")
            with patch.object(setup.subprocess, "run", return_value=fake):
                self.assertIn("VERIFY_FAILED", self.call("install", "cr", status=2))
        self.assertTrue(path.exists())
        self.assertFalse((self.active / "cr").exists())

    def test_closed_interface_no_authority_or_git_writes(self):
        self.call(choices=[""])
        for args in (("prepare", "private-canary"), ("install", "mtgjson"), ("recover", "../"),
                     ("install", "cr", "--pin"), ("revoke", "scryfall", "--approve")):
            self.assertIn("INVALID_CHOICE", self.call(*args, status=2))
        (self.home / ".git").write_text("private-canary")
        with patch.object(companion, "_worker") as worker:
            self.assertIn("PRIVATE_PATH_REQUIRED", self.call("prepare", status=2))
            worker.assert_not_called()
        self.assertEqual(tuple(self.home.iterdir()), (self.home / ".git",))
