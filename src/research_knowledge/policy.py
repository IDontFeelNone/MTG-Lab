"""Source policy V2. The authenticated operating account owns the trust store.

A release selector is never a trust input. No real determination ships here.
The operation includes inspection of the entire material, including incidentals.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import json
import os
from pathlib import Path
import re
import stat
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from evidence.contracts import deterministic_json, sha256_identity
from private_research.scope import Refused

CR = "cr"
BULK = "scryfall"
LIMITS = {CR: 8 << 20, BULK: 2 << 30}
MATERIALS = {CR: "official-complete-rules-txt", BULK: "default-cards-complete-mixed-json"}
PROFILE = {
    "version": "standing-study-v2",
    "purpose": "single-owner-private-noncommercial-study",
    "method": "legitimately-received-local-copy",
    "environment": "owner-private-linux-offline",
    "processing": "complete-inspection-integrity-transient-index-comparison",
    "retention": "existing-private-input-no-new-copies-private-counts-only",
    "transfer": "none",
}
BASES = ("qualified-determination", "applicable-license", "specific-permission")


def decisions():
    """Independent dispositions under this adapter. No authority flows between rows."""
    return {
        "acquire": "REQUIRES_SEPARATE_ACCESS_BASIS",
        "local_processing": "REQUIRES_LIVE_STANDING_SCOPE",
        "retention": "REQUIRES_MATERIAL_SPECIFIC_BASIS",
        "external_processor": "NOT_GRANTED",
        "original_functional_implementation": "SUPPORTED",
        "semantic_acceptance": "INDEPENDENT_REVIEW",
        "canonical_admission": "SEPARATE_AUTHENTICATED_DESTINATION_REQUIRED",
        "analytical_computation": "SUPPORTED_ON_DECLARED_PREMISES",
        "real_execution": "NOT_GRANTED",
    }


def _require(condition, code="STUDY_SCOPE_MISMATCH"):
    if not condition:
        raise Refused(code)


def _hex(value):
    return type(value) is str and re.fullmatch("[a-f0-9]{64}", value) is not None


def _date(value):
    try:
        return type(value) is str and len(value) == 10 and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def selectors(source, dates):
    _require(type(source) is str and source in LIMITS and type(dates) is tuple
             and 1 <= len(dates) <= 2 and all(_date(d) for d in dates)
             and tuple(sorted(set(dates))) == dates, "INVALID_STUDY_SELECTOR")


def unique(pairs):
    data = dict(pairs)
    _require(len(data) == len(pairs), "AMBIGUOUS_FIELD")
    return data


def implementation():
    """Use the existing private research processor closure, not an output-supplied ID."""
    from private_research.cohorts import implementation as inventory, _LOADED
    latest = inventory()
    _require(latest == _LOADED, "PROCESSOR_CHANGED")
    return latest


def _private(folder: Path):
    _require(folder.is_absolute() and '..' not in folder.parts)
    for directory in (folder, *folder.parents):
        info = directory.lstat()
        _require(not (info.st_mode & 0o022) or (info.st_mode & stat.S_ISVTX),
                 "INSECURE_PARENT")
        git = directory / ".git"
        _require(stat.S_ISDIR(info.st_mode) and not git.is_file() and not git.is_symlink()
                 and not (git / "HEAD").is_file(),
                 "PRIVATE_PATH_REQUIRED")
    info = folder.stat()
    _require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700,
             "PRIVATE_PATH_REQUIRED")


def _stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _regular(path, size):
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
             and info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) in (0o400, 0o600)
             and 0 < info.st_size <= size, "UNSAFE_PRIVATE_INPUT")
    return _stamp(info)


def _private_file(path, size):
    _private(path.parent)
    before = _regular(path, size)
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    if before != _stamp(os.fstat(fd)):
        os.close(fd)
        raise Refused("PRIVATE_INPUT_CHANGED")
    return os.fdopen(fd, "rb"), before


def _control(path):
    stream, stamp = _private_file(path, 65536)
    with stream:
        raw = stream.read(65537)
        _require(_regular(path, 65536) == stamp and len(raw) == stamp[2])
        return raw


@dataclass(frozen=True, repr=False)
class _Input:
    source: str
    date: str
    sha256: str
    size: int
    scope_pin: str


def review_message(scope):
    """One detached signature per independently established standing operation."""
    return b"MTGLAB-STANDING-RESEARCH-V2\x00" + deterministic_json(scope).encode()


def _authorize(home, source, dates, processor):
    """Fresh trusted-host access check, including the material-change test.

    The independent checkpoint authenticates the complete local register.
    Its custody and the basis behind its claims are host prerequisites.
    """
    selectors(source, dates)
    anchor = _control(home / ".mtglab-checkpoints" / source).decode("ascii").strip()
    _require(_hex(anchor), "NO_STANDING_AUTHORITY")
    raw = _control(home / ".mtglab-approvals" / source)
    _require(sha256_identity(raw) == anchor, "CHECKPOINT_MISMATCH")
    ledger = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    _require(type(ledger) is dict and set(ledger) == {"scope", "signature", "releases", "revoked"})
    _require(ledger["revoked"] is False, "STUDY_REVOKED")
    scope = ledger["scope"]
    _require(type(scope) is dict and set(scope) == set(PROFILE) | {
        "source", "material", "basis", "evidence", "conditions", "processor",
        "owner_scope", "valid_from", "expires"})
    _require(all(scope[k] == v for k, v in PROFILE.items()))
    _require(scope["source"] == source and scope["material"] == MATERIALS[source]
             and scope["basis"] in BASES and scope["processor"] == processor
             and all(_hex(scope[k]) for k in ("evidence", "conditions", "owner_scope")))
    _require(type(scope["valid_from"]) is type(scope["expires"]) is int
             and scope["valid_from"] <= time.time() < scope["expires"], "STUDY_NOT_CURRENT")
    issuer = _control(home / ".mtglab-checkpoints" / (source + "-issuer"))
    _require(len(issuer) == 32 and type(ledger["signature"]) is str and
             re.fullmatch("[0-9a-f]{128}", ledger["signature"]), "INVALID_AUTHORITY_FORMAT")
    try:
        Ed25519PublicKey.from_public_bytes(issuer).verify(
            bytes.fromhex(ledger["signature"]), review_message(scope))
    except (InvalidSignature, ValueError):
        raise Refused("STUDY_NOT_AUTHENTICATED") from None
    releases = ledger["releases"]
    _require(type(releases) is dict and 1 <= len(releases) <= 128)
    result = []
    for release in dates:
        row = releases.get(release)
        _require(type(row) is dict and set(row) == {
            "sha256", "bytes", "conditions", "provenance", "scope", "revoked"},
            "NO_RELEASE_EVIDENCE")
        _require(row["revoked"] is False, "RELEASE_REVOKED")
        _require(row["scope"] == sha256_identity(scope)
                 and row["conditions"] == scope["conditions"], "MATERIAL_CHANGE")
        _require(all(_hex(row[k]) for k in ("sha256", "provenance"))
                 and type(row["bytes"]) is int and 0 < row["bytes"] <= LIMITS[source])
        result.append(_Input(source, release, row["sha256"], row["bytes"], anchor))
    _require(len({x.sha256 for x in result}) == len(result), "DUPLICATED_RELEASE")
    return tuple(result)
