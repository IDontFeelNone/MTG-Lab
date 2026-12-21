"""Closed, offline operation policy. Receipts describe checks and never grant access."""
from __future__ import annotations

import json

from evidence.contracts import deterministic_json, sha256_identity
from providers.mtgjson.private_policy import (
    LIMITED_OPERATIONS, RETENTION, PrivateResearchProfile, SourcePolicyError,
)


class Refused(ValueError):
    """Stable diagnostics without caller-provided locators or material."""


def _pin(record):
    return "sha256:" + sha256_identity(record)


def rules_basis():
    """Reconcile the predecessor's verified metadata only. Never a source permit."""
    from card_intelligence.procedures.coverage import report
    dimensions = report()["dimensions"]
    context = dimensions["source_ingestion_and_availability"]
    return dict(historical=context, operation_requirements={
        "acquire": "separate_endpoint_and_material_basis_required",
        "read": "transient_inspection",
        "checksum": "transient_inspection",
        "parse": "transient_inspection",
        "retain_structure": "distinct_derivative_basis_required",
        "retain_raw": "private_raw_retention",
        "retain_derived": "distinct_derivative_basis_required",
        "export_to_model": "ai_model_export",
        "redistribute": "public_source_content_redistribution",
    }, new_source_authority=False, additional_source_units=0, global_denominator=None)


def _receipt(source, release, operation, method, material, basis, evidence, retention):
    record = dict(
        version="research-source-check-v1", source=source, release=release,
        operation=operation, method=method, material=material, basis=basis,
        purpose="single-owner-local-conditional-research", environment="isolated-test",
        processor="native", terms="original-project-material-only",
        evidence=evidence, retention=retention, lifetime="one-call",
        revocation="recheck-on-each-use", export=False, execution=False,
        canonical_authority=False, status="SUPPORTED_IN_SCOPE",
    )
    return dict(record, check_id=_pin(record))


def require(source, release, operation, *, processor="native"):
    """Check exact built-in selectors only. A caller cannot supply a location or a grant."""
    if not all(type(v) is str and 0 < len(v) <= 64
               for v in (source, release, operation, processor)):
        raise Refused("INVALID_SELECTOR")
    if processor != "native":
        raise Refused("PROCESSOR_NOT_ESTABLISHED")
    if source == "history" and release == "land-v1" and operation == "observe":
        return _receipt(source, release, operation, "historical-reference",
                        "authored-observations-and-joins", "historical-project-projection", {
                            "decision_id": "sha256:648ebea0994f5d400664b35db6fcd5bcbc7feadeb0d28e039ecd55ed0c243075",
                            "identity-joins.json": dict(
                                bytes=16444,
                                sha256="fe1a46b234fa5a4e4820348326fa6e8a9ebd73b78f85975d78a1043fb6a09fa8"),
                            "source-bindings.json": dict(
                                bytes=10747,
                                sha256="0270b844d874eb88f0b7b5705198140a2d1e5d4762ada4d3f3ed7d8236162de8"),
                        }, "no-new-source")
    if source == "authored" and release in _PINS and operation in _STRUCTURE:
        return _receipt(source, release, operation, "embedded-fixture",
                        "complete-fictional-rule-fixture", "PROJECT_AUTHORSHIP",
                        dict(sha256=_PINS[release], bytes=343), "structure-only")
    if source == "cr":
        raise Refused("CR_SOURCE_HOLD")
    if source in ("oracle", "mixed", "mtgjson"):
        raise Refused("SOURCE_BASIS_NOT_ESTABLISHED")
    raise Refused("OUTSIDE_REVIEWED_SCOPE")


def require_facts(profile, expected_profile_id):
    """Subcheck for the authenticated child path. No original input access here.

    The independent profile pin comes from the trusted operation binding.
    Authorship remains a trusted fixture property. An arbitrary candidate,
    matching checksum or supplied profile never constitutes canonical authority.
    """
    if (type(profile) is not PrivateResearchProfile
            or type(expected_profile_id) is not str
            or profile.material != "ORIGINAL_PROJECT_FIXTURE"
            or profile.retention_profile != RETENTION
            or profile.retention_mode != "limited-retention"):
        raise Refused("AUTHORED_DERIVATIVE_REQUIRED")
    try:
        profile.require_supported()
        if (profile.receipt()["profile_id"] != expected_profile_id
                or any(b.kind != "PROJECT_AUTHORSHIP"
                       or not set(b.operations) <= set(LIMITED_OPERATIONS)
                       for b in profile.bases)):
            raise Refused("FACTUAL_BASIS_MISMATCH")
    except SourcePolicyError:
        raise Refused("FACTUAL_SCOPE_NOT_ESTABLISHED") from None
    # The exact pinned profile includes the release, controls, retained
    # fields, identifiers, reviewed bases and processing operations.
    return _receipt("authored", expected_profile_id, "assess-derivative",
                    "native-factual-publication", RETENTION, "PROJECT_AUTHORSHIP",
                    {"profile_id": expected_profile_id}, "isolated-limited-retention")


_STRUCTURE = ("read", "checksum", "parse", "retain_structure")
_PINS = {
    "relay-1": "d21ee9824dd7ef4b744ee7cefd67015223b60c650aaf1cdcd341c25a626520a5",
    "relay-2": "ec22f8984097b07936c6fc0ec6ea662c30d56d81ea0f046b09391041ffe1b76a",
}


def _fixture(release):
    raw = b"""Relay relay-1
8. Signals
811. Routing
811.1. Place one bead on the canal.
811.1a. Set a flag for the right bank.
  Move one bead per active flag.
812. Response
812.1. Consult rule 811.1a.
812.1a. Arm the returning pulse.
812.2. Notify the observer per rule 812.1a.
812.3. Defer to rule 812.4.
812.4. Reserved for trial.
812.5. See rule 823.9.
"""
    if release == "relay-2":
        return raw.replace(b"relay-1", b"relay-2").replace(b"Move one", b"Move two")
    return raw


def _load(source, release, processor):
    checks = [require(source, release, op, processor=processor) for op in _STRUCTURE]
    raw = _fixture(release)
    if len(raw) != 343 or sha256_identity(raw) != _PINS[release]:
        raise Refused("FIXTURE_DRIFT")
    from .scope_structure import _parse
    return checks, _parse(raw, release, excluded=("812.4",))


def index(release="relay-1", *, source="authored", processor="native"):
    """Only structural results leave the parser. No raw file, stream or callback intake."""
    checks, structure = _load(source, release, processor)
    result = dict(version="relay-structure-v1", release=release,
                  checks=checks, **structure.report())
    return dict(result, report_id=_pin(result))


def compare(old="relay-1", new="relay-2", *, dependencies=None):
    """Re-evaluate the structural impact of a version change, including transitive links."""
    before, first = _load("authored", old, "native")
    after, second = _load("authored", new, "native")
    if dependencies is None:
        dependencies = {"route": ["812.2"], "pulse": ["811.1"], "defer": ["812.3"]}
    result = dict(
        version="relay-impact-v1", old=old, new=new,
        old_check=before[-1]["check_id"], new_check=after[-1]["check_id"],
        **first.impact(second, dependencies),
    )
    return dict(result, report_id=_pin(result))


def replay(saved, *, expected_id, old, new=None, dependencies=None):
    """Rebuild from independent selectors and compare canonical public report bytes."""
    if (type(saved) is not bytes or len(saved) > 65536 or type(expected_id) is not str
            or (new is None and dependencies is not None)):
        raise Refused("REPLAY_INPUT")
    current = index(old) if new is None else compare(old, new, dependencies=dependencies)
    if expected_id != current["report_id"] or saved != deterministic_json(current).encode():
        raise Refused("REPLAY_MISMATCH")
    return current


if __name__ == "__main__":
    print(json.dumps(dict(source=rules_basis(), first=index(), second=index("relay-2"), impact=compare()),
                     indent=2, sort_keys=True))
