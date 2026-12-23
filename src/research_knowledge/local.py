"""Private offline study CLI. No URL, uploaded bytes, file, actor or approval arguments."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import pwd
import resource
import subprocess
import sys

from private_research.isolation import contain
from . import policy, population, document, cards
from .policy import Refused, _require, CR, BULK

_COUNTS = frozenset("""
    chapters sections rules subrules definitions appendices parsed_units unparsed_units
    continuations references resolved_references unresolved_references exceptions
    dependency_edges structural_gaps semantic_acceptance execution
    inserted deleted changed renumber_candidates checked_renumbers affected
    refresh_all_release_bindings records identified_cards distinct_printings
    unlinked_rows supported_groups eligible_printings excluded_rows quarantined_groups
    faces candidate_cards candidate_families semantic_acceptances admitted
    added_groups removed_groups changed_groups reparented_printings invalidated_groups
    reusable_observations updated_candidates tracked_families affected_families
    retained_affected_projections retained_unresolved_projections
    reachable_affected_projections reachable_unresolved_projections
    unresolved_families affected_projections unresolved_projections candidate_reviews candidate_missing candidate_changed
""".split())


def _counts(values):
    _require(type(values) is dict and values and values.keys() <= _COUNTS
             and all(type(n) in (int, bool) and 0 <= n <= 100_000_000
                     for n in values.values()), "OUTPUT_SCOPE")
    return values


class _Reader:
    """Bind each pass over a seekable private descriptor to the full release."""
    def __init__(self, stream, release):
        self.stream = stream
        self.release = release
        self.digest = hashlib.sha256()
        self.total = 0

    def read(self, n):
        chunk = self.stream.read(n)
        self.total += len(chunk)
        _require(self.total <= self.release.size, "SIZE_CHANGED")
        self.digest.update(chunk)
        return chunk

    def verify(self):
        _require(self.total == self.release.size and self.digest.hexdigest() == self.release.sha256,
                 "SOURCE_IDENTITY")


def _process(home, release, families):
    path = home / ".mtglab-inputs" / release.sha256
    stream, stamp = policy._private_file(path, release.size)
    with stream:
        _require(stamp[2] == release.size)
        reader = _Reader(stream, release)
        if release.source == CR:
            raw = reader.read(release.size)
            reader.verify()
            result = document._parse(raw, release.date)
        else:
            while reader.read(262144):
                pass
            reader.verify()
            stream.seek(0)
            reader = _Reader(stream, release)
            result = population.analyze(reader, release.date, families=families)
            reader.verify()
        _require(stamp == policy._regular(path, release.size), "MUTATED_INPUT")
        return result


def _impact(old, new):
    """Only numeric, conservative invalidation hints may leave the process."""
    impact = old.impact(new, cards.rule_dependencies())
    checks = impact.pop("subjects")
    changed = {k for k, v in checks.items() if v["impacted"]}
    missing = {k for k, v in checks.items() if v["unavailable"]}
    direct = cards.families().values()
    reachable = cards.projection_families().values()
    hints = old.impact(new, cards.review_map())["subjects"]

    def projections(rows, field, roster=direct):
        affected = {key for key, row in rows.items() if row[field]}
        return sum(not affected.isdisjoint(row) for row in roster)

    return dict(impact, candidate_reviews=len(hints),
                candidate_missing=sum(bool(x["unavailable"]) for x in hints.values()),
                candidate_changed=sum(bool(x["impacted"]) for x in hints.values()),
                tracked_families=len(checks), affected_families=len(changed),
                unresolved_families=len(missing),
                retained_affected_projections=projections(checks, "impacted"),
                retained_unresolved_projections=projections(checks, "unavailable"),
                reachable_affected_projections=projections(hints, "impacted", reachable),
                reachable_unresolved_projections=projections(hints, "unavailable", reachable),
                affected_projections=projections(hints, "impacted"),
                unresolved_projections=projections(hints, "unavailable"))


def _execute(home, source, dates, expected):
    """Child-only entry point. No ambient request handles, inherited I/O or network."""
    contain()
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    processor = policy.implementation()
    if source == BULK:
        lookup = cards.families()
    else:
        lookup = None

    def live():
        current = policy._authorize(home, source, dates, processor)
        _require(current[0].scope_pin == expected)
        return current

    # A single operation covers every included unit. Revalidate at each
    # protected file boundary, never require a per-reference authority token.
    indexes = [_process(home, live()[i], lookup) for i in range(len(dates))]
    result = dict(current=_counts(indexes[-1].report()))
    if len(indexes) == 2:
        old, new = indexes
        if source == CR:
            impact = _impact(old, new)
        else:
            impact = old.impact(new)
        result.update(previous=_counts(old.report()), impact=_counts(impact))
    live()
    _require(processor == policy.implementation(), "PROCESSOR_CHANGED")
    return result


_CHILD = """
import os, sys, json
sys.path.insert(0, sys.argv[1])
try:
    from pathlib import Path
    from research_knowledge.local import _execute
    source, dates, expected = json.load(sys.stdin)
    result = _execute(Path.cwd(), source, tuple(dates), expected)
    sys.stdout.write(json.dumps(result, sort_keys=True))
except BaseException:
    os._exit(70)
"""


def _launch(home, source, dates):
    processor = policy.implementation()
    releases = policy._authorize(home, source, dates, processor)
    src = str(Path(__file__).resolve().parents[1])
    run = subprocess.run(
        [sys.executable, "-I", "-B", "-c", _CHILD, src],
        cwd=home, env={"LANG": "C.UTF-8", "OPENBLAS_NUM_THREADS": "1"},
        close_fds=True, input=json.dumps([source, dates, releases[0].scope_pin]).encode(),
        capture_output=True, timeout=120, check=False)
    _require(run.returncode == 0 and not run.stderr and len(run.stdout) <= 8192,
             "LOCAL_PROCESSOR_REFUSED")
    result = json.loads(run.stdout, object_pairs_hook=policy.unique)
    _require(type(result) is dict and set(result) == (
        {"current"} if len(dates) == 1 else {"current", "previous", "impact"}))
    for record in result.values():
        _counts(record)
    _require(policy.implementation() == processor and
             policy._authorize(home, source, dates, processor) == releases)
    return result


def inspect_release(source, release, *, previous=None):
    """Aggregate-only local release study. Retain the exact operation pin independently."""
    dates = (release,) if previous is None else (previous, release)
    policy.selectors(source, dates)
    try:
        # The authenticated host selects this control domain, never argv or HOME.
        home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
        return _launch(home, source, dates)
    except Refused:
        raise
    except (OSError, KeyError, ValueError, OverflowError, RecursionError, subprocess.SubprocessError):
        raise Refused("LOCAL_EVIDENCE_UNAVAILABLE") from None


def main(args):
    try:
        if args == ["processor"]:
            result = {"processor": policy.implementation()}
        else:
            _require(len(args) in (2, 3), "EXPECTED_SOURCE_AND_ONE_OR_TWO_DATES")
            result = inspect_release(args[0], args[-1], previous=args[1] if len(args) == 3 else None)
    except Refused as exc:
        print(json.dumps({"refused": str(exc)}))
        return 2
    except Exception:
        print('{"refused":"UNAVAILABLE"}')
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
