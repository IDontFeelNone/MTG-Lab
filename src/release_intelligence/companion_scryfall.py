"""Transient Scryfall identity candidates. No file selectors, grant or publication API."""
from __future__ import annotations

from dataclasses import dataclass
import re

from query.engine import normalize_name
from research_knowledge import population
from research_knowledge.policy import _require

_TWO_FACES = frozenset(("transform", "modal_dfc", "split", "adventure", "flip"))
_NIL = "00000000-0000-0000-0000-000000000000"


@dataclass(frozen=True, slots=True, repr=False)
class _Face:
    card: str
    position: int
    name: str


@dataclass(frozen=True, slots=True, repr=False)
class _Printing:
    card: str
    set_code: str
    collector_number: str
    language: str


@dataclass(frozen=True, slots=True, repr=False)
class _Card:
    name: str
    layout: str
    faces: tuple[_Face, ...]
    printings: dict[str, _Printing]


@dataclass(frozen=True, slots=True, repr=False)
class _Candidates:
    cards: dict[str, _Card]
    rows: int
    unlinked: int
    quarantined: int

    def report(self):
        count = sum(len(card.printings) for card in self.cards.values())
        return dict(records=self.rows, unlinked_rows=self.unlinked,
                    identified_cards=len(self.cards) + self.quarantined,
                    supported_groups=len(self.cards), quarantined_groups=self.quarantined,
                    eligible_printings=count, excluded_rows=self.rows - count,
                    faces=sum(len(card.faces) for card in self.cards.values()),
                    semantic_acceptances=0, admitted=0)


def _map(index, stream):
    """Join an already checked population to a second pass over the same input.

    The caller verifies both complete passes against the same pinned release.
    Use the PR282 conflict census, including excluded rows. Resolve additional
    normalized collisions before exposing even one candidate to the reducer.
    """
    _require(type(index) is population._Population)
    bad = {key for key, group in index.groups.items() if group.conflicted}
    names, slots, printings = {}, {}, {}

    def claim(table, value, card):
        previous = table.setdefault(value, card)
        if previous != card:
            bad.update((previous, card))

    count = 0
    for count, row in enumerate(population._rows(stream), 1):
        _require(count <= index.records)
        card, printing = row.get("oracle_id"), row["id"]
        name = row.get("name")
        if population._text(name):
            claim(names, normalize_name(name), card)
        fields = tuple(row.get(k) for k in ("set", "collector_number", "lang"))
        if not all(population._text(v) for v in fields):
            bad.add(card)
            continue
        slot = tuple(map(normalize_name, fields))
        # Repeating a normalized printing slot within one Card is also
        # ambiguous. Retain both owners for cross-group quarantine.
        if slot in slots:
            bad.update((slots[slot],card))
        else:
            slots[slot] = card
        if card is None or card in bad:
            continue
        code, collector, language = fields
        if (card == _NIL or printing == _NIL or not re.fullmatch("[a-z0-9]{1,16}", code)
                or not re.fullmatch("[a-z]{2,3}", language)
                or not collector.strip() or collector != collector.strip()
                or any("id" in f or "oracle_id" in f for f in row.get("card_faces", ()))):
            # An explicit independent face ID requires its own reconciliation.
            # Never discard that claim and match by face position alone.
            bad.add(card)
            continue
        _require(index.printing_to_card[printing] == card)
        # Source namespacing is deliberate. These are neither canonical IDs
        # nor MTGJSON UUIDs. No facts beyond the identity fields are retained.
        printings.setdefault(card, {})["scryfall.printing." + printing] = _Printing(
            "scryfall.oracle." + card, code, collector, language)

    _require(count == index.records)
    result = {}
    for card, group in index.groups.items():
        if card in bad:
            continue
        name, layout, faces = group.identity
        if not ((layout == "normal" and len(faces) == 1)
                or (layout in _TWO_FACES and len(faces) == 2)):
            continue
        if (any(not face.strip() or face != face.strip() or " // " in face for face in faces)
                or len(set(map(normalize_name, faces))) != len(faces)):
            continue
        key = "scryfall.oracle." + card
        ordered = tuple(_Face(key, i, face) for i, face in enumerate(faces))
        _require(len(printings[card]) == len(group.printings))
        result[key] = _Card(name, layout, ordered, printings[card])
    return _Candidates(result, count, index.unlinked, len(index.groups) - len(result))


def _validate(report):
    """Exact numeric egress contract. Positive authority is never representable."""
    expected = {"records", "unlinked_rows", "identified_cards", "supported_groups",
                "quarantined_groups", "eligible_printings", "excluded_rows", "faces",
                "semantic_acceptances", "admitted"}
    _require(type(report) is dict and set(report) == expected
             and all(type(v) is int and 0 <= v <= population.MAX_PRINTINGS
                     for v in report.values()), "OUTPUT_SCOPE")
    cards = report["supported_groups"]
    _require(0 < report["records"] == report["eligible_printings"] + report["excluded_rows"]
             and cards + report["quarantined_groups"] == report["identified_cards"]
             <= population.MAX_GROUPS
             and cards <= report["faces"] <= 2 * cards
             and cards <= report["eligible_printings"]
             and bool(cards) == bool(report["eligible_printings"])
             and report["unlinked_rows"] + report["quarantined_groups"] <= report["excluded_rows"]
             and report["semantic_acceptances"] == report["admitted"] == 0, "OUTPUT_SCOPE")
    return report
