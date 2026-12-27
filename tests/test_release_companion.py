"""Disposable authored host only. No real provider, private files or credentials."""
from contextlib import redirect_stdout
import io
import json
import os
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from evidence.contracts import sha256_identity
from research_knowledge import local, policy, population
from release_intelligence import companion, companion_scryfall as links
from test_knowledge_document import sample_release
from test_knowledge_policy import FIRST, NEXT, Host
from test_knowledge_population import as_data, row


def cli(*args):
    out = io.StringIO()
    with redirect_stdout(out):
        code = companion.main(args)
    return code, out.getvalue()


def pair(printing):
    return dict(row(1, printing, "Dawn // Night"), layout="transform",
                card_faces=[dict(object="card_face", name=n) for n in ("Dawn", "Night")])


def crosswalk(rows):
    data = as_data(rows)
    index = population.analyze(io.BytesIO(data), FIRST)
    return links._map(index, io.BytesIO(data))


class Mapping(unittest.TestCase):
    def test_provider_namespace_parent_order_printings_and_minimization(self):
        rows = [pair(10), dict(pair(11), lang="ja", oracle_text="private-canary"), row(2, 20)]
        result = crosswalk(rows)
        self.assertEqual(result, crosswalk(rows[::-1]))
        parent = "scryfall.oracle." + rows[0]["oracle_id"]
        card = result.cards[parent]
        self.assertEqual([(f.card, f.position, f.name) for f in card.faces],
                         [(parent, 0, "Dawn"), (parent, 1, "Night")])
        self.assertEqual(set(card.printings), {"scryfall.printing." + r["id"] for r in rows[:2]})
        printing = card.printings["scryfall.printing." + rows[1]["id"]]
        self.assertEqual((printing.card, printing.set_code, printing.collector_number,
                          printing.language), (parent, "bcn", "11", "ja"))
        self.assertFalse(hasattr(printing, "oracle_text"))
        self.assertEqual(result.report()["faces"], 3)
        self.assertEqual(result.report()["eligible_printings"], 3)
        self.assertNotIn("Dawn", repr(result))

    def test_all_affected_siblings_quarantined_in_both_orders(self):
        base = [pair(10), pair(11), row(2, 20), row(3, 30)]
        for extra in (row(2, 10), row(2, 21, "ＤＡＷＮ // night"),
                      dict(row(2, 21), collector_number="10", set="BCN"),
                      dict(row(2, 21), id=base[0]["oracle_id"])):
            for rows in (base+[extra], [extra]+base):
                report = links._validate(crosswalk(rows).report())
                self.assertEqual((report["quarantined_groups"], report["eligible_printings"],
                                  report["excluded_rows"]), (2, 1, 4))

    def test_unsupported_layout_invalid_slot_unlinked_and_missing_sibling(self):
        explicit = pair(12)
        explicit["card_faces"][0]["oracle_id"] = row(2, 20)["oracle_id"]
        for bad in (explicit, dict(pair(12), lang=""), dict(pair(12), card_faces=[]),
                    dict(pair(12), collector_number=" "), dict(pair(12), layout="other"),
                    dict(pair(12), id=links._NIL), dict(pair(12), name="Night // Dawn")):
            rows = [pair(10), pair(11), bad, dict(row(4, 40), oracle_id=None),
                    dict(row(3, 30), layout="other"), row(2, 20)]
            report = links._validate(crosswalk(rows).report())
            self.assertEqual(report["quarantined_groups"], 2)
            self.assertEqual(report["unlinked_rows"], 1)
            self.assertEqual(report["supported_groups"], 1)
            self.assertEqual(report["excluded_rows"], 5)


class LocalHost(unittest.TestCase):
    def host(self, source, inputs):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        host = Host(folder.name, source, inputs)
        self.enterContext(host.home())
        return host

    def test_real_rule_worker_latest_then_pair_and_unchanged_host(self):
        h = self.host("cr", {NEXT: sample_release(NEXT).replace(b"blue peg", b"pink peg"),
                             FIRST: sample_release(FIRST)})
        before = {p: p.read_bytes() for p in h.root.rglob("*") if p.is_file()}
        with patch.dict(os.environ, {"HOME": "/not/the/owner"}):
            result = companion.study("compare", "cr")
            self.assertEqual(result["impact"]["changed"], 1)
            self.assertFalse(result["impact"]["execution"])
            with patch("builtins.input", return_value="4"):
                code, output = cli()
            self.assertEqual(code, 0)
            self.assertIn('"parsed_units"', output)
            self.assertNotIn('"previous"', output)
            for marker in ("pink peg", FIRST, NEXT, str(h.root), "Beacon Circuit"):
                self.assertNotIn(marker, output)
        self.assertEqual(before, {p: p.read_bytes() for p in h.root.rglob("*") if p.is_file()})

    def test_real_crosswalk_and_order_independent_digest_check(self):
        marker = "private-canary"
        data = as_data([pair(10), pair(11), dict(row(2, 20), oracle_text=marker),
                        dict(row(3, 30), layout="other")])
        h = self.host("scryfall", {NEXT: data})
        path = h.inputs / sha256_identity(data)
        inventory = sorted(h.root.rglob("*"))
        result = companion.study("crosswalk", "scryfall")
        self.assertEqual(result, {"current": dict(
            records=4, identified_cards=3, supported_groups=2, unlinked_rows=0,
            quarantined_groups=1, eligible_printings=3, excluded_rows=1,
            faces=3, admitted=0, semantic_acceptances=0)})
        self.assertEqual(inventory, sorted(h.root.rglob("*")))
        self.assertEqual(path.read_bytes(), data)
        path.write_bytes(data.replace(marker.encode(), b"PRIVATE-CANARY"))
        # Same length, different digest. Metadata preflight must not read the body.
        old_open = os.open

        def controls_only(file, *args, **kw):
            self.assertNotEqual(file, path)
            return old_open(file, *args, **kw)

        with patch("os.open", side_effect=controls_only):
            code, output = cli("check", "scryfall")
        self.assertEqual(code, 0)
        self.assertIn("Contents unverified", output)
        code, output = cli("crosswalk", "scryfall")
        self.assertEqual(code, 2)
        self.assertIn("LOCAL_PROCESSOR_REFUSED", output)
        for secret in (marker, "Dawn", path.name, str(h.root), NEXT, "current"):
            self.assertNotIn(secret, output)

    def test_no_fallback_or_protected_metadata_before_live_checks(self):
        h = self.host("cr", {FIRST: sample_release(FIRST), NEXT: sample_release(NEXT)})
        clean = json.dumps(h.ledger)
        regular = policy._regular

        def controls_only(path, *args):
            self.assertNotIn(h.inputs, path.parents)
            return regular(path, *args)

        with patch.object(companion.subprocess, "run", side_effect=AssertionError) as worker, \
                patch.object(policy, "_regular", side_effect=controls_only):
            for key, value, message in (("revoked", True, "RELEASE_REVOKED"),
                                        ("conditions", "d"*64, "MATERIAL_CHANGE")):
                h.ledger = json.loads(clean)
                h.ledger["releases"][NEXT][key] = value
                h.save()
                with self.assertRaisesRegex(policy.Refused, message):
                    companion.study("inspect", "cr")
            h.ledger = json.loads(clean)
            h.ledger["scope"]["processor"] = "altered"
            h.save()
            with self.assertRaises(policy.Refused):
                companion.study("check", "cr")
            h.ledger = json.loads(clean)
            h.save(False)
            with self.assertRaisesRegex(policy.Refused, "CHECKPOINT_MISMATCH"):
                companion.study("inspect", "cr")
            h.ledger["releases"]["malformed"] = {}
            h.save()
            with self.assertRaises(policy.Refused):
                companion.study("inspect", "cr")
            worker.assert_not_called()

    def test_no_wrong_provider_grant_or_unsafe_path(self):
        data = as_data([pair(10)])
        h = self.host("scryfall", {FIRST: data})
        path = h.inputs / sha256_identity(data)
        with patch.object(companion.subprocess, "run") as worker:
            with self.assertRaisesRegex(policy.Refused, "NEED_TWO_RELEASES"):
                companion.study("compare", "scryfall")
            path.chmod(0o644)
            with self.assertRaisesRegex(policy.Refused, "UNSAFE_PRIVATE_INPUT"):
                companion.study("crosswalk", "scryfall")
            path.chmod(0o600)
            (h.root / "alias").hardlink_to(path)
            with self.assertRaisesRegex(policy.Refused, "UNSAFE_PRIVATE_INPUT"):
                companion.study("crosswalk", "scryfall")
            h.ledger["scope"]["source"] = "mtgjson"
            h.save()
            with self.assertRaisesRegex(policy.Refused, "STUDY_SCOPE_MISMATCH"):
                companion.study("crosswalk", "scryfall")
            worker.assert_not_called()

    def test_native_study_rejects_forged_numeric_authority(self):
        self.host("cr", {FIRST: sample_release(FIRST)})
        for values in ({"execution": True}, {"admitted": 1}, {"semantic_acceptances": 1},
                       {"semantic_acceptance": 1}, {"secret": 0}):
            with patch.object(local, "inspect_release", return_value={"current": values}), \
                    self.assertRaisesRegex(policy.Refused, "OUTPUT_SCOPE"):
                companion.study("inspect", "cr")

    def test_worker_transport_forged_output_and_revocation_at_return(self):
        data = as_data([pair(10)])
        h = self.host("scryfall", {FIRST: data})
        clean = crosswalk([pair(10)]).report()
        for bad in (dict(clean, admitted=1), dict(clean, faces=True),
                    dict(clean, records=999), dict(clean, private="canary"),
                    dict(clean, semantic_acceptances=1)):
            fake = SimpleNamespace(returncode=0, stdout=json.dumps(bad).encode(), stderr=b"")
            with patch.object(companion.subprocess, "run", return_value=fake):
                code, output = cli("crosswalk", "scryfall")
                self.assertEqual(code, 2)
                self.assertIn("OUTPUT_SCOPE", output)
                self.assertNotIn("canary", output)

        def revoke(cmd, **kw):
            self.assertEqual(cmd[1:4], ["-I", "-B", "-c"])
            self.assertEqual(set(kw["env"]), {"LANG", "OPENBLAS_NUM_THREADS"})
            self.assertTrue(kw["close_fds"])
            self.assertNotIn(data, kw["input"])
            self.assertNotIn(sha256_identity(data), str(cmd))
            h.ledger["revoked"] = True
            h.save()
            return SimpleNamespace(returncode=0, stdout=json.dumps(clean).encode(), stderr=b"")

        with patch.object(companion.subprocess, "run", side_effect=revoke):
            with self.assertRaisesRegex(policy.Refused, "STUDY_REVOKED"):
                companion.study("crosswalk", "scryfall")


class Interface(unittest.TestCase):
    def test_public_guide_and_setup_have_no_host_dependent_inputs(self):
        with patch.object(companion.pwd, "getpwuid", side_effect=AssertionError), \
                patch.object(policy, "_control", side_effect=AssertionError):
            code, html = cli("phone")
            self.assertEqual(code, 0)
            self.assertIn("width=device-width", html)
            self.assertIn("default-src 'none'", html)
            for forbidden in ("<script", "<input", "<form", "://", "href=", "src="):
                self.assertNotIn(forbidden, html)
            for _, args in companion._CHOICES:
                self.assertIn("companion " + " ".join(args) + "</code>", html)
            code, text = cli("setup")
            self.assertEqual(code, 0)
            self.assertIn(policy.implementation(), text)

    def test_closed_choices_and_no_echo(self):
        with patch.object(companion.pwd, "getpwuid") as host:
            for args in (("inspect", "/sensitive"), ("crosswalk", "mtgjson"), ("crosswalk", "cr"),
                         ("check", "scryfall", "--approve"), ("admit", "cr"), ("setup", "token")):
                code, text = cli(*args)
                self.assertEqual(code, 2)
                self.assertIn("INVALID_CHOICE", text)
                self.assertNotIn(args[-1], text)
            host.assert_not_called()
        with patch.object(companion, "study", side_effect=policy.Refused("sensitive")):
            code, text = cli("inspect", "cr")
            self.assertEqual(code, 2)
            self.assertNotIn("sensitive", text)
