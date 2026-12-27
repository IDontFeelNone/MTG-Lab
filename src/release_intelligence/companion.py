"""Guided local V2 study. No authorization, path, credentials or material on argv."""
from __future__ import annotations

import json
import os
from pathlib import Path
import pwd
import resource
import subprocess
import sys

from evidence.contracts import sha256_identity
from private_research.isolation import contain
from research_knowledge import local, policy
from research_knowledge.policy import BULK, CR, Refused, _require
from . import companion_scryfall as scryfall

_CHOICES = (
    ("Check installed processor", ("setup",)),
    ("Check rules input", ("check", CR)),
    ("Check card input", ("check", BULK)),
    ("Study latest rules", ("inspect", CR)),
    ("Study latest cards", ("inspect", BULK)),
    ("Compare last two rules releases", ("compare", CR)),
    ("Compare last two card releases", ("compare", BULK)),
    ("Check card identity links", ("crosswalk", BULK)),
    ("Test supported source observations", ("recognize", BULK)),
    ("Identify projections needing rules review", ("impact", CR)),
    ("Reassess observations across two card releases", ("reassess", BULK)),
)


def _latest(home, source, count):
    """Discover selectors only. Never authorize a release using discovery."""
    try:
        checkpoint = policy._control(home / ".mtglab-checkpoints" / source).decode("ascii").strip()
        raw = policy._control(home / ".mtglab-approvals" / source)
    except FileNotFoundError:
        raise Refused("MISSING_REGISTER") from None
    _require(policy._hex(checkpoint) and sha256_identity(raw) == checkpoint, "CHECKPOINT_MISMATCH")
    register = json.loads(raw.decode("utf-8"), object_pairs_hook=policy.unique)
    _require(type(register) is dict)
    rows = register.get("releases")
    _require(type(rows) is dict and 1 <= len(rows) <= 128 and all(map(policy._date, rows)))
    _require(len(rows) >= count, "NEED_TWO_RELEASES")
    # No fallback to an earlier release on expiry, revocation or missing input.
    return tuple(sorted(rows)[-count:]), checkpoint


def _preflight(home, source, dates, processor, checkpoint):
    try:
        records = policy._authorize(home, source, dates, processor)
    except FileNotFoundError:
        raise Refused("MISSING_CONTROL") from None
    _require(records[0].scope_pin == checkpoint, "CHECKPOINT_MISMATCH")
    inputs = home / ".mtglab-inputs"
    try:
        policy._private(inputs)
        for release in records:
            stamp = policy._regular(inputs / release.sha256, release.size)
            _require(stamp[2] == release.size, "UNSAFE_PRIVATE_INPUT")
    except FileNotFoundError:
        raise Refused("MISSING_INPUT") from None
    return records


def _child(processor, date, pin, mode):
    """Fresh interpreter only. Apply the same Linux limits before any input."""
    contain()
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    _require(processor == policy.implementation(), "PROCESSOR_CHANGED")
    if date is None:
        _require(pin is None)
        return {"isolated": True}
    home = Path.cwd()

    from . import inference
    if mode == 'impact':
        def checked():
            records = policy._authorize(home, CR, tuple(date), processor)
            _require(len(records)==2 and all(r.scope_pin==pin for r in records))
            return records
        old,new = checked()
        first = local._process(home,old,None)
        _require(checked()==(old,new))
        impact = inference._impact(first,local._process(home,new,None))
        _require(checked()==(old,new) and processor==policy.implementation())
        return impact

    _require(mode in ('crosswalk','recognize','reassess'))
    dates = tuple(date) if mode=='reassess' else (date,)
    _require(len(dates)==(2 if mode=='reassess' else 1))

    def live():
        records = policy._authorize(home, BULK, dates, processor)
        _require(all(r.scope_pin==pin for r in records), "CHECKPOINT_MISMATCH")
        return records

    releases = live()

    def analyze(release, prior):
        _require(live()==releases)
        index = local._process(home, release, None)
        _require(live()==releases)
        path = home / ".mtglab-inputs" / release.sha256
        stream, stamp = policy._private_file(path, release.size)
        with stream:
            reader = local._Reader(stream, release)
            result = scryfall._map(index, reader)
            reader.verify()
            _require(stamp == policy._regular(path, release.size), "MUTATED_INPUT")
        counts = scryfall._validate(result.report())
        if mode=='crosswalk':
            return counts
        _require(live()==releases)
        stream, original = policy._private_file(path, release.size)
        with stream:
            _require(original==stamp)
            reader = local._Reader(stream, release)
            if mode=='recognize':
                from .batches import _preview
                value = dict(inference._reduce(reader,result,release=release.sha256),
                             **_preview(result,release.date,release.sha256))
            else:
                value = inference._assess(reader,result,release=release.sha256,
                                          previous=None if prior is None else prior[0])
            reader.verify()
            _require(stamp==policy._regular(path,release.size),'MUTATED_INPUT')
        return value

    first = analyze(releases[0], None)
    value = (inference._movement(first, analyze(releases[1], first))
             if mode=='reassess' else first)
    _require(processor==policy.implementation() and live()==releases)
    return value


_WORKER = """
import sys, os, json
sys.path.insert(0, sys.argv[1])
try:
    from release_intelligence.companion import _child
    result = _child(*json.load(sys.stdin))
    sys.stdout.write(json.dumps(result, sort_keys=True))
except BaseException:
    os._exit(70)
"""


def _worker(processor, home=None, date=None, pin=None, mode=None):
    src = str(Path(__file__).resolve().parents[1])
    run = subprocess.run(
        [sys.executable, "-I", "-B", "-c", _WORKER, src],
        cwd=home or src, env={"LANG": "C.UTF-8", "OPENBLAS_NUM_THREADS": "1"},
        close_fds=True, input=json.dumps([processor, date, pin, mode]).encode(),
        capture_output=True, timeout=120, check=False)
    _require(run.returncode == 0 and not run.stderr and len(run.stdout) <= 1024,
             "LOCAL_PROCESSOR_REFUSED")
    result = json.loads(run.stdout, object_pairs_hook=policy.unique)
    if date is None:
        _require(type(result) is dict and set(result) == {"isolated"}
                 and result["isolated"] is True, "OUTPUT_SCOPE")
        return result
    if mode=='reassess':
        from . import inference
        return inference._validate_movement(result)
    if mode in ('impact','recognize'):
        from . import inference
        return inference._validate(result,mode=='impact',plan=mode=='recognize')
    return scryfall._validate(result)


def _no_authority(result):
    """A numeric aggregate must never announce promotion or execution."""
    for values in result.values():
        for key, value in local._counts(values).items():
            if key in ("admitted", "semantic_acceptances"):
                _require(type(value) is int and value == 0, "OUTPUT_SCOPE")
            elif key in ("execution", "semantic_acceptance"):
                _require(value is False, "OUTPUT_SCOPE")


def _study(action, source):
    _require(type(action) is type(source) is str and
             (action, source) in {args for _, args in _CHOICES}, "INVALID_CHOICE")
    home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
    processor = policy.implementation()
    dates, pin = _latest(home, source, 2 if action in ("compare","impact","reassess") else 1)
    before = _preflight(home, source, dates, processor, pin)
    if action == "check":
        _worker(processor)
        result = {"metadata_checked": True}
    elif action in ("recognize","crosswalk","impact","reassess"):
        result = {"current": _worker(processor, home, dates if action in ("impact","reassess") else dates[0], pin, action)}
        if action == 'reassess':
            from .inference import SUMMARY
            # Keep the established summary view after validating the full receipt.
            counts = result['current']
            result = {'current': {k: counts[k] for k in SUMMARY},
                      'accounting': {k: v for k, v in counts.items() if k not in SUMMARY}}
    else:
        result = local.inspect_release(source, dates[-1],
                                       previous=dates[0] if len(dates) == 2 else None)
        _no_authority(result)
    _require(policy.implementation() == processor, "PROCESSOR_CHANGED")
    _require(_preflight(home, source, dates, processor, pin) == before, "CHECKPOINT_MISMATCH")
    return result


def study(action, source):
    """Check custody or run a counts-only study under the current OS account."""
    try:
        return _study(action, source)
    except Refused:
        raise
    except (OSError, KeyError, ValueError, OverflowError, RecursionError, subprocess.SubprocessError):
        raise Refused("UNAVAILABLE") from None


_HINTS = {
    "INVALID_CHOICE": "Choose a listed action. No paths, flags or dates are accepted.",
    "MISSING_REGISTER": "Have the trusted host check its register and independent checkpoint.",
    "MISSING_CONTROL": "Check the independent issuer key and live controls with the host.",
    "MISSING_INPUT": "Check custody of the previously authorized local copy.",
    "CHECKPOINT_MISMATCH": "Reconcile with the independent checkpoint. Never repin from this file.",
    "NEED_TWO_RELEASES": "Comparison requires two pinned releases. Use inspect for one.",
    "STUDY_NOT_CURRENT": "Check the trusted clock and standing decision lifetime.",
    "STUDY_REVOKED": "The study was revoked. Stop using this scope.",
    "RELEASE_REVOKED": "The selected release was revoked. No older release was substituted.",
    "STUDY_NOT_AUTHENTICATED": "Have the trusted channel verify the issuer and decision.",
    "MATERIAL_CHANGE": "Reassess changed release conditions before use.",
    "PROCESSOR_CHANGED": "Restart on a stable, independently bound installation.",
    "LOCAL_PROCESSOR_REFUSED": "Check offline Linux isolation, resource limits and exact input.",
    "OUTPUT_SCOPE": "Untrusted output withheld. Verify the host installation.",
    "PRIVATE_PATH_REQUIRED": "Use private owner-only folders outside Git without links.",
    "UNSAFE_PRIVATE_INPUT": "Check owner, size, links and private file permissions.",
    "STUDY_SCOPE_MISMATCH": "Verify operation, processor binding and release evidence.",
    "UNAVAILABLE": "Check the trusted host and V2 controls. No results released.",
}


def phone_guide():
    """Offline public command chooser. Never reads any host or study status."""
    entries = "".join(
        f"<details><summary>{title}</summary><code>PYTHONPATH=src python -B "
        f"-m release_intelligence.companion {' '.join(args)}</code></details>"
        for title, args in _CHOICES)
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline';
base-uri 'none'; form-action 'none'">
<title>MTG Lab | Local study</title>
<style>body{margin:2rem auto;padding:0 1rem;max-width:32rem;color:#162b39;
font:1rem/1.5 system-ui;background:#f4f7f7}summary{padding:1rem;cursor:pointer;
font-weight:600}details{margin:.65rem 0;background:white;border-radius:.8rem}
code{display:block;padding:1rem;overflow-wrap:anywhere;user-select:all;color:#075848}</style>
<h1>Local study</h1><p>Choose a task to see its command. Run it from the project
on the approved offline Linux host. Keep all results there.</p>
<p>This guide has no connection to the host. No files, keys or results belong here.</p>
""" + entries + "</html>"


def main(args):
    try:
        if not args:
            print("Local study · private Linux host")
            for i, (title, _) in enumerate(_CHOICES, 1):
                print(f"{i}  {title}")
            choice = input("Number or Enter to cancel > ")
            if not choice:
                return 0
            _require(choice in tuple(str(i) for i in range(1, len(_CHOICES)+1)), "INVALID_CHOICE")
            args = _CHOICES[int(choice)-1][1]
        if tuple(args) == ("phone",):
            print(phone_guide())
            return 0
        if tuple(args) == ("setup",):
            processor = policy.implementation()
            _worker(processor)
            _require(policy.implementation() == processor, "PROCESSOR_CHANGED")
            print("Offline worker started. Installed processor")
            print(processor)
            print("1  Establish the material and host basis through your trusted channel.")
            print("2  Bind this installation and the release to existing V2 controls.")
            print("3  Keep only the authorized copy in private custody.")
            print("4  Run check cr or check scryfall. See docs/RELEASE_COMPANION.md.")
            return 0
        _require(len(args) == 2, "INVALID_CHOICE")
        result = study(*args)
        if args[0] == "check":
            print("Controls, isolation and file metadata checked. Contents unverified.")
            print(f"Next local action is inspect {args[1]}")
        else:
            print("Private study only. No admission, export or execution.")
            print(json.dumps(result, sort_keys=True, indent=2))
        return 0
    except Refused as exc:
        code = str(exc) if str(exc) in _HINTS else "UNAVAILABLE"
    except Exception:
        code = "UNAVAILABLE"
    print(f"Stopped ({code}). {_HINTS[code]}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
