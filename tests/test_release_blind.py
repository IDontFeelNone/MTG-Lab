"""Independent engineering hypotheses for the 25 named subjects.

These are hand-authored observations in the input vocabulary, not transcriptions
or evidence of a human rules review. The target is the stated slice only.
In particular, four conditional cases assume a life decrement in a setting
where the distinction from damage is declared out of scope. Literal damage
is challenged separately. No claim is made about arbitrary English parsing.
"""

from collections import Counter
from copy import deepcopy
import unittest

from release_intelligence.recognition import recognize


HISTORICAL = {"Birds of Paradise", "Palladium Myr"}


def _case(name, family, types, observations, expected, *, toughness=None,
          exclusions=(), status=None, note=""):
    request = dict(name=name, types=types.split(), abilities=list(observations),
                   exclusions=list(exclusions))
    if toughness is not None:
        request["toughness"] = toughness
    return dict(subject=name, family=family, request=request, note=note,
                expected=expected, status=status or (
                    "recognized" if expected is not None else "unsupported"))


def _mana(kinds, amount=1, **other):
    return dict(op="mana", tap=True, amount=amount, kinds=kinds, **other)


def _cantrip():
    return dict(op="draw", on="self_enter")


def _pain(name, types, choice, kinds):
    # A deliberately lossy scenario, always paired with a literal negative.
    return _case(name, "conditional mana", types, [
        "tap: produce 1 of C",
        f"tap: produce 1 of {choice} and lose 1 life",
    ], [_mana("C"), _mana(kinds, loss=1)],
        exclusions=["damage", "damage-prevention", "damage-triggers"],
        note="Assume unmodified life loss only. The source actually deals damage.")


SUBJECTS = [
    _case("Tundra", "mana", "land", ["tap: produce 1 of W/U"], [_mana("WU")],
          exclusions=["land-subtypes"],
          note="Model the mana choices available from the two basic land types."),
    _case("Steam Vents", "mana", "land", ["tap: produce 1 of U/R"], [_mana("UR")],
          exclusions=["land-subtypes", "entry-life-payment", "enters-tapped"],
          note="Already on the battlefield and available to tap."),
    _pain("Battlefield Forge", "land", "R/W", "RW"),
    _case("Arcane Encyclopedia", "activated draw", "artifact",
          ["pay 3, tap: draw 1"], [dict(op="draw", tap=True, cost=["3"])]),
    _case("Prophetic Prism", "draw and filtering", "artifact", [
        "when this enters: draw 1", "pay 1, tap: produce 1 of any color",
    ], [_cantrip(), _mana("WUBRG", cost=["1"])]),
    _case("Cloudkin Seer", "entry draw", "creature",
          ["when this enters: draw 1"], [_cantrip()], toughness=1,
          exclusions=["flying"]),
    _case("Dusk Legion Zealot", "ordered entry", "creature",
          ["when this enters: draw 1 then lose 1 life"], None, toughness=1,
          note="Drawing before losing life must not be silently reversed."),
    _case("Avacyn's Pilgrim", "mana", "creature", ["tap: produce 1 of W"],
          [_mana("W")], toughness=1),
    _case("Birds of Paradise", "mana", "creature", ["tap: produce 1 of any color"],
          [_mana("WUBRG")], toughness=1, exclusions=["flying"]),
    _case("Spellskite", "redirection", "artifact creature",
          ["pay U or 2 life: redirect one target of a spell or ability to this"],
          None, toughness=4),
    _case("Festering Goblin", "temporary modifier", "creature",
          ["when this dies: target creature gets -1/-1 until end of turn"],
          None, toughness=1),
    _case("Lightning Bolt", "nonpermanent", "instant",
          ["deal 3 to any target"], None),
    _pain("Karplusan Forest", "land", "R/G", "RG"),
    _pain("Adarkar Wastes", "land", "W/U", "WU"),
    _pain("Talisman of Dominance", "artifact", "U/B", "UB"),
    _case("Guardian Idol", "animation", "artifact", [
        "tap: produce 1 of C",
        "pay 2: this becomes a 2/2 artifact creature until end of turn",
    ], None, status="partial", exclusions=["enters-tapped"],
        note="The supported mana sibling alone is insufficient."),
    _case("Wall of Blossoms", "entry draw", "creature",
          ["when this enters: draw 1"], [_cantrip()], toughness=4,
          exclusions=["defender"]),
    _case("Runed Servitor", "multiplayer draw", "artifact creature",
          ["when this dies: each player draws 1"], None, toughness=2),
    _case("Blasting Station", "sacrifice and untap", "artifact", [
        "tap, sacrifice a creature: deal 1 to any target",
        "when a creature enters: you may untap this",
    ], None),
    _case("Ruby Medallion", "cost modification", "artifact",
          ["red spells you cast cost 1 less"], None),
    _case("Goblin Bombardment", "sacrifice", "enchantment",
          ["sacrifice a creature: deal 1 to any target"], None),
    _case("Sky Diamond", "mana", "artifact", ["tap: produce 1 of U"],
          [_mana("U")], exclusions=["enters-tapped"]),
    _case("Palladium Myr", "mana", "artifact creature", ["tap: produce 2 of C"],
          [_mana("C", 2)], toughness=2),
    _case("Moss Diamond", "mana", "artifact", ["tap: produce 1 of G"],
          [_mana("G")], exclusions=["enters-tapped"]),
    _case("Goblin Piker", "no observations", "creature", [], None, toughness=1,
          note="There is no positive evidence for an ability."),
]


def _variant(subject, label, lines, expected=None, status=None, **changes):
    row = deepcopy(next(item for item in SUBJECTS if item["subject"] == subject))
    row.update(note=label, expected=expected, status=status or (
        "recognized" if expected is not None else "unsupported"))
    row["request"].update(abilities=lines, **changes)
    return row


ADVERSE = [
    _variant("Tundra", "simultaneous mana", ["tap: produce W and U"]),
    _variant("Tundra", "ambiguous alternative", ["tap: produce 1 of W/"]),
    _variant("Steam Vents", "conditional entry retained", [
        "tap: produce 1 of U/R",
        "as this enters pay 2 life or it enters tapped",
    ], status="partial", exclusions=["land-subtypes"]),
    _variant("Arcane Encyclopedia", "timing restriction",
             ["pay 3, tap: draw 1 only during your turn"]),
    _variant("Arcane Encyclopedia", "cost changed", ["pay 2, tap: draw 1"],
             [dict(op="draw", tap=True, cost=["2"])]),
    _variant("Prophetic Prism", "pair produced together", [
        "when this enters: draw 1", "pay 1, tap: produce U and B",
    ], status="partial"),
    _variant("Prophetic Prism", "unsupported sibling first", [
        "pay 1, tap: produce U and B", "when this enters: draw 1",
    ], status="partial"),
    _variant("Cloudkin Seer", "keyword retained",
             ["flying", "when this enters: draw 1"], status="partial", exclusions=[]),
    _variant("Dusk Legion Zealot", "hypothetical reversed order",
             ["when this enters: lose 1 life then draw 1"],
             [dict(op="draw", on="self_enter", loss=1)]),
    _variant("Avacyn's Pilgrim", "restricted spending",
             ["tap: produce 1 of W only to cast an artifact"]),
    _variant("Birds of Paradise", "unknown color",
             ["tap: produce 1 of any color or something else"]),
    _variant("Spellskite", "incomplete redirection", ["pay U: change target"]),
    _variant("Festering Goblin", "different death effect",
             ["when this dies: draw 1"], [dict(op="draw", on="self_death")]),
    _variant("Lightning Bolt", "permanent ability on an instant",
             ["tap: produce 1 of R"]),
    _variant("Guardian Idol", "animation removed",
             ["tap: produce 1 of C"], [_mana("C")],
             exclusions=["animation", "enters-tapped"]),
    _variant("Wall of Blossoms", "flavor beside effect", [
        "when this enters: draw 1", "A blossom remembers every spring.",
    ], status="partial"),
    _variant("Runed Servitor", "single controller death draw",
             ["when this dies: draw 1"], [dict(op="draw", on="self_death")]),
    _variant("Blasting Station", "adjudicated separate creature sacrifice",
             ["tap, sacrifice another creature: deal 1 to target creature"],
             [dict(op="damage", tap=True, sacrifice="another", target="creature")]),
    _variant("Ruby Medallion", "flavor only", ["The ruby catches the dawn."]),
    _variant("Goblin Bombardment", "unknown target",
             ["tap: deal 1 to target"]),
    _variant("Sky Diamond", "entry instruction retained",
             ["this enters tapped", "tap: produce 1 of U"],
             status="partial", exclusions=[]),
    _variant("Palladium Myr", "quantity changed",
             ["tap: produce 1 of C"], [_mana("C")]),
    _variant("Moss Diamond", "color changed",
             ["tap: produce 1 of B"], [_mana("B")]),
    _variant("Goblin Piker", "hypothetical cantrip",
             ["when this enters: draw 1"], [_cantrip()]),
]
for _source, _pair in [("Battlefield Forge", "R/W"), ("Karplusan Forest", "R/G"),
                       ("Adarkar Wastes", "W/U"), ("Talisman of Dominance", "U/B")]:
    ADVERSE.append(_variant(_source, "literal damage instead of conditional loss", [
        "tap: produce 1 of C",
        f"tap: produce 1 of {_pair} and deal 1 damage to you",
    ], status="partial", exclusions=[]))


def _ablations():
    for index, row in enumerate(SUBJECTS):
        anonymous = deepcopy(row)
        anonymous["request"]["name"] = f"Unnamed permanent {index + 1}"
        anonymous["note"] = "Remove the identifying name."
        yield anonymous
        if row["request"]["abilities"]:
            yield _variant(row["subject"], "Remove all ability evidence.", [])


def _differences(expected, actual):
    """Check every ability key, including omitted defaults and extra effects."""
    if expected is None:
        return []
    if not isinstance(actual, list):
        return [dict(field="abilities", wanted=expected, found=actual)]
    errors = []
    if len(expected) != len(actual):
        errors.append(dict(field="ability count", wanted=len(expected), found=len(actual)))
    for i, (want, got) in enumerate(zip(expected, actual)):
        if not isinstance(got, dict):
            errors.append(dict(index=i, field="ability", wanted=want, found=got))
            continue
        for key in sorted(want.keys() | got.keys()):
            left, right = want.get(key), got.get(key)
            if key == "kinds" and isinstance(left, str) and isinstance(right, str):
                if sorted(left) == sorted(right):
                    continue
            if (key not in want or key not in got or type(left) is not type(right)
                    or left != right):
                errors.append(dict(index=i, field=key, wanted=left, found=right))
    return errors


def _score(row, group, recognizer):
    response = recognizer(deepcopy(row["request"]))
    descriptor = response["descriptor"]
    emitted = descriptor is not None
    actual = descriptor.get("abilities") if isinstance(descriptor, dict) else None
    wanted = row["expected"] is not None
    outcome = ("T" if emitted == wanted else "F") + ("P" if emitted else "N")
    return dict(**deepcopy(row), group=group, historical=row["subject"] in HISTORICAL,
                outcome=outcome, abstained=not emitted, actual=actual,
                actual_status=response["status"], gaps=response["gaps"],
                differences=_differences(row["expected"], actual) if emitted else [])


def _counts(rows):
    counts = Counter()
    for row in rows:
        counts["total"] += 1
        counts[row["outcome"]] += 1
        counts["abstentions"] += row["abstained"]
        counts["status_errors"] += row["actual_status"] != row["status"]
        counts["parameter_errors"] += bool(row["differences"])
        counts["exact"] += (row["outcome"] in {"TP", "TN"}
                            and row["actual_status"] == row["status"]
                            and not row["differences"])
    return {key: counts[key] for key in ("total", "TP", "FP", "TN", "FN",
                                        "abstentions", "status_errors",
                                        "parameter_errors", "exact")}


def assess(recognizer=recognize):
    """Count descriptor emission independently of parameter and status errors.

    Only 'subjects' is the 25-subject denominator. Fresh and historical are
    disjoint subsets of it. Variants are correlated engineering probes.
    """
    subjects = [_score(row, "subjects", recognizer) for row in SUBJECTS]
    adverse = [_score(row, "adverse", recognizer) for row in ADVERSE]
    ablations = [_score(row, "ablations", recognizer) for row in _ablations()]
    families = sorted({row["family"] for row in subjects})
    return dict(
        subjects=_counts(subjects),
        fresh=_counts(row for row in subjects if not row["historical"]),
        historical_controls=_counts(row for row in subjects if row["historical"]),
        adverse=_counts(adverse),
        ablations=_counts(ablations),
        by_family={family: _counts(row for row in subjects if row["family"] == family)
                   for family in families},
        cases=subjects + adverse + ablations,
    )


class TestBlindRecognition(unittest.TestCase):
    def test_coverage(self):
        names = {row["subject"] for row in SUBJECTS}
        self.assertEqual(len(SUBJECTS), 25)
        self.assertEqual(len(names), 25)
        self.assertEqual(len(names - HISTORICAL), 23)
        self.assertEqual({row["subject"] for row in ADVERSE}, names)

    def test_challenges(self):
        for group, rows in (("subjects", SUBJECTS), ("adverse", ADVERSE),
                            ("ablations", _ablations())):
            for challenge in rows:
                with self.subTest(group=group, name=challenge["subject"],
                                  hypothesis=challenge["note"]):
                    row = _score(challenge, group, recognize)
                    self.assertIn(row["outcome"], ("TP", "TN"), row)
                    self.assertEqual(row["status"], row["actual_status"], row)
                    self.assertEqual(row["differences"], [], row)
