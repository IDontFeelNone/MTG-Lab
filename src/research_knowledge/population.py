"""Private, transient Scryfall default-card population reconciliation.

No download, source retention, Oracle interpretation, or promotion. Stream only
already authorized complete inputs. Family matches are *candidates* by name.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
import codecs
import json
import re

from .policy import BULK, LIMITS, _date, _require, unique, Refused

ROW = 2 << 20
MAX_PRINTINGS = 500_000
MAX_GROUPS = 150_000
_UUID = re.compile("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def _uuid(value):
    return type(value) is str and _UUID.fullmatch(value) is not None


def _text(value):
    return type(value) is str and 0 < len(value) <= 512 and value.isprintable()


def _invalid(_):
    raise Refused("MALFORMED_POPULATION")


def _rows(stream):
    """Consume exactly one JSON array, enforcing per-record and stream limits."""
    utf8 = codecs.getincrementaldecoder("utf-8-sig")()
    decoder = json.JSONDecoder(object_pairs_hook=unique, parse_constant=_invalid)
    pending = ""
    total = 0
    state = "start"
    while True:
        chunk = stream.read(65536)
        total += len(chunk)
        _require(total <= LIMITS[BULK], "BULK_LIMIT")
        pending += utf8.decode(chunk, final=not chunk)
        off = 0
        while off < len(pending):
            char = pending[off]
            if char in " \r\n\t":
                off += 1
                continue
            if state == "start" and char == "[":
                state = "record"
            elif state == "separator" and char == "]":
                state = "end"
            elif state == "separator" and char == ",":
                state = "record"
            elif state == "record" and char == "{":
                try:
                    row, end = decoder.raw_decode(pending, off)
                except json.JSONDecodeError:
                    if chunk and len(pending)-off <= ROW:
                        break
                    _invalid(None)
                _require(len(pending[off:end].encode("utf-8")) <= ROW, "ROW_LIMIT")
                yield row
                state, off = "separator", end
                continue
            else:
                _invalid(None)
            off += 1
        pending = pending[off:]
        if not chunk:
            _require(state == "end" and not pending, "INCOMPLETE_POPULATION")
            return


@dataclass(repr=False)
class _Group:
    identity: tuple
    families: frozenset[str]
    printings: dict[str, bytes] = field(default_factory=dict)
    conflicted: bool = False


@dataclass(repr=False)
class _Population:
    release: str
    groups: dict[str, _Group]
    printing_to_card: dict[str, str]
    records: int
    unlinked: int

    def report(self):
        ok = [g for g in self.groups.values() if not g.conflicted]
        eligible = sum(len(g.printings) for g in ok)
        return dict(records=self.records, identified_cards=len(self.groups),
                    distinct_printings=len(self.printing_to_card), unlinked_rows=self.unlinked,
                    supported_groups=len(ok), eligible_printings=eligible,
                    excluded_rows=self.records-eligible,
                    quarantined_groups=len(self.groups)-len(ok),
                    faces=sum(len(g.identity[2]) for g in ok),
                    candidate_cards=sum(bool(g.families) for g in ok),
                    candidate_families=len({f for g in ok for f in g.families}),
                    semantic_acceptances=0, admitted=0)

    def impact(self, newer):
        _require(type(newer) is _Population and self.release < newer.release)
        left, right = self.groups, newer.groups
        changed = {k for k in left.keys() & right.keys() if left[k] != right[k]}
        a, b = self.printing_to_card, newer.printing_to_card
        moved = {p for p in a.keys() & b.keys() if a[p] != b[p]}
        # Neither side of a reassignment may inherit the other subject's evidence.
        affected = changed | (left.keys() ^ right.keys()) | {m[p] for p in moved for m in (a,b)}
        return dict(added_groups=len(right.keys()-left.keys()),
                    removed_groups=len(left.keys()-right.keys()),
                    changed_groups=len(changed), reparented_printings=len(moved),
                    invalidated_groups=len(affected), reusable_observations=sum(
                        k not in affected and not g.conflicted for k,g in left.items()),
                    updated_candidates=sum(k in affected and bool(g.families)
                                           and not g.conflicted for k,g in right.items()),
                    semantic_acceptances=0)


def _observe(row, lookup):
    name, layout = row.get("name"), row.get("layout")
    if not _text(name) or not _text(layout):
        return None
    if "card_faces" in row:
        faces = row["card_faces"]
        if (type(faces) is not list or not 2 <= len(faces) <= 8 or
                not all(type(f) is dict and f.get("object") == "card_face"
                        and _text(f.get("name")) for f in faces)):
            return None
        names = tuple(f["name"] for f in faces)
        if name != " // ".join(names):
            return None
    else:
        if " // " in name or layout in ("split", "transform", "adventure",
                                        "modal_dfc", "double_faced_token", "flip"):
            return None
        names = (name,)
    # An individual face match is insufficient for the whole card.
    return (name, layout, names), lookup.get(name, frozenset())


def analyze(stream, release, *, families=None):
    """In-memory analysis only. For file input use local.inspect_release."""
    _require(_date(release))
    lookup = {}
    if families is not None:
        _require(type(families) is dict and len(families) <= MAX_GROUPS)
        for name, values in families.items():
            _require(_text(name) and type(values) in (tuple, list, frozenset, set)
                     and 0 < len(values) <= 64 and all(_text(x) for x in values))
            lookup[name] = frozenset(values)
    groups, owners, slots, names = {}, {}, {}, {}
    bad = set()
    unlinked = count = 0
    try:
        for count, row in enumerate(_rows(stream), 1):
            _require(count <= MAX_PRINTINGS, "PRINTING_LIMIT")
            _require(row.get("object") == "card" and _uuid(row.get("id")), "PRINTING_ID")
            card, printing = row.get("oracle_id"), row["id"]
            if card is None:
                unlinked += 1
            else:
                _require(_uuid(card), "CARD_ID")
            if printing in owners:
                bad.update((owners[printing], card))
            else:
                owners[printing] = card
            slot = tuple(row.get(key) for key in ("set", "collector_number", "lang"))
            if not all(_text(v) for v in slot):
                bad.add(card)
            elif slot in slots:
                bad.update((slots[slot], card))
            else:
                slots[slot] = card
            obs = _observe(row, lookup)
            if obs is not None:
                name = obs[0][0]
                if names.setdefault(name, card) != card:
                    bad.update((card, names[name]))
            if card is None:
                continue
            if obs is None:
                bad.add(card)
                obs = (("", "", ()), frozenset())
            if card not in groups:
                _require(len(groups) < MAX_GROUPS, "GROUP_LIMIT")
                groups[card] = _Group(*obs)
            group = groups[card]
            if group.identity != obs[0]:
                bad.add(card)
            # Conservative full-row drift check stays in memory. Even an
            # unrelated field edit can require re-evaluation. Emit counts only.
            group.printings[printing] = sha256(json.dumps(
                row, sort_keys=True, separators=(",", ":"), allow_nan=False,
                ensure_ascii=False).encode()).digest()
    except (ValueError, OverflowError, RecursionError):
        raise Refused("MALFORMED_POPULATION") from None
    for card in (bad | (groups.keys() & owners.keys())) - {None}:
        groups[card].conflicted = True
    for collision in groups.keys() & owners.keys():
        if owners[collision]:
            groups[owners[collision]].conflicted = True
    return _Population(release, groups, owners, count, unlinked)
