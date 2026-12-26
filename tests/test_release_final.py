"""Post-freeze controls for 051ba345. All premises and expected paths are original.

These examples test conditional reachability. A negative is a completed search
within a specified horizon. An unresolved input is never a successful negative.
No named subject, private input, or publisher text is needed for these cases.
"""

from copy import deepcopy
import unittest

from release_intelligence.population import Population
from release_intelligence.recognition import recognize
from release_intelligence.search import compare, verify


def card(name, types, *abilities, toughness=None):
    row = dict(name=name, types=types.split(), abilities=list(abilities), exclusions=[])
    if toughness is not None:
        row["toughness"] = toughness
    return row


def placed(key, name, controller="A"):
    return dict(id=key, card=name, controller=controller, ready=True)


def activate(key, **kwargs):
    return dict(op="activate", object=key, **kwargs)


def measure(field, value, player="A", **kwargs):
    return dict(field=field, player=player, value=value, **kwargs)


def attribute(key, field, value):
    return dict(field=field, object=key, value=value)


class Panel(unittest.TestCase):
    def check_path(self, rows, objects, depth, steps, tests, expected, seed=None):
        population = Population(rows)
        state = dict(objects=objects)
        if seed:
            amount, kind = seed
            state["pool"] = [dict(id="seed", amount=amount, kind=kind)]
        q = dict(
            state=state,
            depth=depth,
            budget=1200,
            goals=dict(ask=dict(steps=steps, tests=tests, settled=True)),
        )
        original = deepcopy(q)
        report = compare(q, population=population)
        self.assertEqual(q, original)
        self.assertTrue(report["complete"], report["gaps"])
        self.assertFalse(report["gaps"])
        self.assertIs(report["jointly"], expected)
        if expected:
            self.assertTrue(report["witness"])
            self.assertEqual(
                verify(original, report["witness"], population=population),
                report["final"],
            )


class ArtifactSacrifice(Panel):
    # "Another" excludes the source by identity. It imposes no creature
    # requirement on the source. Only the paid object needs to be a creature.
    shot = "tap, sacrifice another creature: deal 1 to target creature"

    def test_composition(self):
        for text in (
            "tap: deal 1 to target creature",
            "tap, sacrifice another creature: draw 1",
            self.shot,
        ):
            with self.subTest(text=text):
                result = recognize(dict(types=["artifact"], abilities=[text]))
                self.assertEqual(result["status"], "recognized")
                self.assertIsNotNone(result["descriptor"])

    def test_payment_witness(self):
        for body, fuel in ((False, True), (False, False), (True, False), (True, True)):
            with self.subTest(body=body, fuel=fuel):
                rows = [
                    card("Clay Lever", "artifact creature" if body else "artifact",
                         self.shot, toughness=2 if body else None),
                    card("Mica Wisp", "creature", "enters tapped", toughness=1),
                ]
                objects = [placed("lever", "Clay Lever"), placed("foe", "Mica Wisp", "B")]
                tests = [attribute("foe", "zone", "graveyard")]
                if fuel:
                    objects.append(placed("fuel", "Mica Wisp"))
                    tests.append(attribute("fuel", "zone", "graveyard"))
                self.check_path(rows, objects, 4, [activate("lever", target="foe")],
                                tests, fuel)


class ConditionalPaths(Panel):
    def test_single_lot_cannot_split(self):
        # The price needs two distinct kinds. Either seed permits a matching
        # choice and leaves one unit of the produced kind. C cannot substitute.
        rows = [
            card("Ochre Lens", "artifact", "tap: produce 2 of R/U"),
            card("Ochre Case", "artifact", "pay U R, tap, sacrifice self: draw 1"),
        ]
        objects = [placed("lens", "Ochre Lens"), placed("box", "Ochre Case")]
        for seed, remainder in (("R", "U"), ("U", "R"), ("C", None), (None, None)):
            with self.subTest(seed=seed):
                tests = [measure("drawn", 1), attribute("box", "zone", "graveyard")]
                if remainder:
                    tests.append(measure("pool", 1, kind=remainder))
                self.check_path(rows, objects, 5, [activate("lens"), activate("box")],
                                tests, remainder is not None, (1, seed) if seed else None)

    def test_two_views_of_one_payment(self):
        # A single mana action costs two life. A draws two. B gains twice
        # the captured amount. Moving the replacement to A removes that factor.
        rows = [
            card("Amber Dial", "artifact", "pay 2 life, tap: produce 1 of C"),
            card("Ledger", "enchantment", "when you lose life: draw that many"),
            card("Mirror", "enchantment", "when an opponent loses life: gain that much life"),
            card("Echo", "enchantment", "double your life gain"),
        ]
        for controller, life, expected in (("B", 24, True), ("B", 22, False),
                                           ("A", 24, False), ("A", 22, True)):
            with self.subTest(controller=controller, life=life):
                objects = [placed("dial", "Amber Dial"), placed("log", "Ledger"),
                           placed("glass", "Mirror", "B"), placed("echo", "Echo", controller)]
                self.check_path(rows, objects, 7, [activate("dial")],
                                [measure("life", 18), measure("drawn", 2),
                                 measure("life", life, "B")], expected)

    def test_return_can_cause_another_death(self):
        # A sacrifice moves the object once. Persist moves it again, with a
        # negative counter. At toughness one the new body dies immediately.
        for toughness, zone, generation, expected in (
            (2, "battlefield", 2, True),
            (1, "battlefield", 2, False),
            (1, "graveyard", 3, True),
            (2, "graveyard", 3, False),
        ):
            with self.subTest(toughness=toughness, generation=generation):
                rows = [card("Wax Sentinel", "creature", "tap, sacrifice self: draw 1",
                             "when this dies: persist", toughness=toughness)]
                self.check_path(rows, [placed("wax", "Wax Sentinel")], 7, [activate("wax")],
                                [measure("drawn", 1), attribute("wax", "zone", zone),
                                 attribute("wax", "generation", generation)], expected)

    def test_paid_recovery_to_hand(self):
        # The graveyard target is made available by the first cost. The
        # second cost needs two units including at least one black and two life.
        rows = [
            card("Paper Ox", "creature", "tap, sacrifice self: draw 1", toughness=3),
            card("Bindery", "artifact", "pay 1 B, pay 2 life: regrow target creature"),
        ]
        objects = [placed("ox", "Paper Ox"), placed("bind", "Bindery")]
        for seed, expected in (((2, "B"), True), ((1, "B"), False), ((2, "C"), False)):
            with self.subTest(seed=seed):
                self.check_path(rows, objects, 8, [activate("ox"), activate("bind", target="ox")],
                                [measure("drawn", 1), measure("life", 18),
                                 attribute("ox", "zone", "hand")], expected, seed)

    def test_trigger_funds_the_second_payment(self):
        # An opposing observer misses the death. If both the observer and
        # Husk move to B, the Treasure belongs to B and A still cannot pay.
        rows = [
            card("Husk", "creature", "tap, sacrifice self: draw 1", toughness=1),
            card("Gatherer", "enchantment", "when another creature you control dies: create 1 treasure"),
            card("Keyhole", "artifact", "pay B, tap: draw 2"),
        ]
        for owner, controller, expected in (("A", "A", True), ("A", "B", False),
                                            ("B", "B", False)):
            with self.subTest(husk=owner, observer=controller):
                objects = [placed("husk", "Husk", owner), placed("collector", "Gatherer", controller),
                           placed("lock", "Keyhole")]
                horizon = 12 if owner == "A" else 14  # Allow two passes to B.
                self.check_path(rows, objects, horizon, [activate("husk"), activate("lock")],
                                [measure("drawn", 3 if owner == "A" else 2),
                                 attribute("husk", "zone", "graveyard")],
                                expected)

    def test_competing_hybrid_payments(self):
        # Each action is possible in isolation with two units. Settling both
        # takes four. A single seed color may satisfy both hybrid symbols.
        rows = [
            card("Slate A", "artifact", "pay W/U W/U, tap: draw 1"),
            card("Slate B", "artifact", "pay W/U W/U, tap: draw 2"),
        ]
        objects = [placed("left", "Slate A"), placed("right", "Slate B")]
        for count, kind, expected in ((2, "W", False), (3, "U", False),
                                       (4, "W", True), (4, "U", True), (4, "C", False)):
            with self.subTest(count=count, kind=kind):
                self.check_path(rows, objects, 8, [activate("left"), activate("right")],
                                [measure("drawn", 3)], expected, (count, kind))


if __name__ == "__main__":
    unittest.main()
