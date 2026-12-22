"""Conditional consequences on named projections. See docs/KNOWLEDGE_CHECKS.md.

Reference inputs and assertions use independently calculated outcomes. The edge
enumerator only supplies observations and never computes the expectation.
"""
from copy import deepcopy
from itertools import product
import unittest

from research_knowledge import cards, engine


def permanent(label, subject, **facts):
    return dict(id=label, card=subject, **facts)


def credit(color, units, **facts):
    return dict(id="fund" + color, kind=color, amount=units, **facts)


class RulesPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = cards.descriptors()

    def at(self, *objects, **facts):
        return engine.initial(dict(objects=list(objects), **facts), self.catalog)

    def options(self, s, gaps=(), **selection):
        original = deepcopy(s)
        pairs, missing = engine.edges(s, self.catalog)
        self.assertEqual(original, s)
        self.assertCountEqual(missing, gaps)
        return [(a, t) for a, t in pairs if all(a.get(k) == v for k, v in selection.items())]

    def next_edge(self, s, **selection):
        hits = self.options(s, **selection)
        self.assertEqual(len(hits), 1, selection)
        return hits[0]

    def step(self, s, **selection):
        return self.next_edge(s, **selection)[1]

    def top(self, s, outcome="resolved", **selection):
        s = self.step(s, op="pass")
        s = self.step(s, op="pass")
        return self.step(s, op="resolve", outcome=outcome, **selection)

    @staticmethod
    def by(s, key):
        return next(o for o in s["objects"] if o["id"] == key)

    def test_history_and_control(self):
        for card, tapped, hasted, controller in product(
            ("Fyndhorn Elves", "Mox Emerald", "Strangleroot Geist", "Cunning Sparkmage"),
            (False, True), (False, True), "AB"
        ):
            with self.subTest(card=card, tapped=tapped, hasted=hasted, controller=controller):
                s = self.at(permanent("target", card, ready=False, tapped=tapped,
                                      owner="B" if controller == "A" else "A", controller=controller),
                            permanent("fire", "Fires of Yavimaya", controller="A"),
                            priority=controller if hasted else ("B" if controller == "A" else "A"))
                # Geist cannot initiate any action, irrespective of haste.
                expected = hasted and not tapped and (
                    card in ("Mox Emerald", "Cunning Sparkmage") or
                    (card == "Fyndhorn Elves" and controller == "A"))
                self.assertEqual(bool(self.options(s, object="target")), expected)
        s = self.at(permanent("mana", "Mox Jet"), priority=None)
        self.assertFalse(self.options(s, gaps=["PRIORITY"]))

    def test_prices(self):
        # Supply one C lot and one optional W lot. C may cover both demand
        # classes but one physical unit cannot pay twice.
        for c, w, allowed in product(range(5), range(4), (False, True)):
            pool = []
            if c:
                pool.append(credit("C", c, uses=["blink" if allowed else "tap"]))
            if w:
                pool.append(credit("W", w))
            s = self.at(permanent("warp", "Eldrazi Displacer"),
                        permanent("myr", "Leaden Myr"), pool=pool)
            # One exact C slot, then exactly two additional slots.
            expected = {(n, 3 - n) for n in range(1, 4) if allowed and n <= c and 3 - n <= w}
            paid = self.options(s, object="warp")
            self.assertCountEqual([(a["payment"].get("fundC", 0), a["payment"].get("fundW", 0))
                                   for a, _ in paid], expected)
            for _, child in paid:
                self.assertEqual(sum(r["amount"] for r in child["pool"]), c + w - 3)

    def test_census(self):
        objs = [permanent("black", "Cabal Coffers"), permanent("ours", "Swamp", tapped=True),
                permanent("theirs", "Snow-Covered Swamp", controller="B"),
                permanent("buried", "Swamp", zone="graveyard")]
        self.assertFalse(self.options(self.at(*objs), object="black"))
        s = self.at(*objs, pool=[credit("R", 2)])
        child = self.step(s, object="black")
        self.assertEqual([(r["kind"], r["amount"], r["source"]) for r in child["pool"]],
                         [("B", 1, "black")])
        s = self.at(permanent("forest", "Wirewood Channeler"), permanent("court", "Circle of Dreams Druid"),
                    permanent("ally", "Safehold Elite", controller="B"),
                    permanent("visitor", "Elvish Visionary", controller="B"))
        for src, units in (("forest", 4), ("court", 2)):
            self.assertEqual(self.step(s, object=src, kind="G")["pool"][0]["amount"], units)

    def test_palette_and_payment(self):
        signet = permanent("sig", "Arcane Signet")
        self.assertFalse(self.options(self.at(signet), gaps=["NEED_PALETTE"]))
        self.assertFalse(self.options(self.at(signet, palette={"A": []})))
        self.assertFalse(self.options(self.at(dict(signet, tapped=True))))
        s = self.at(permanent("offer", "Yawgmoth, Thran Physician", ready=False),
                    permanent("other", "Ancient Tomb"), permanent("enemy", "Birds of Paradise", controller="B"))
        self.assertFalse(self.options(s, object="offer"))
        q = self.at(permanent("conduit", "Mana Confluence"), life={"A": 1})
        final = self.step(q, kind="B")
        self.assertEqual((final["life"]["A"], final["terminal"]), (0, "LIFE_ZERO"))
        self.assertFalse(self.options(final))
        short = self.at(permanent("well", "Miren, the Moaning Well"),
                        permanent("visit", "Birds of Paradise"), pool=[credit("G", 2)])
        self.assertFalse(self.options(short, effect="gain"))
        full = self.at(permanent("well", "Miren, the Moaning Well"),
                       permanent("visit", "Birds of Paradise", counters=2, damage=1), pool=[credit("G", 3)])
        final = self.top(self.step(full, effect="gain"))
        self.assertEqual(final["life"]["A"], 23)

    def test_tap_and_response(self):
        for land, direct, delayed in (("City of Brass", 0, 1), ("Tarnished Citadel", 3, 0)):
            s = self.at(permanent("port", "Rishadan Port"), permanent("land", land, controller="B"),
                        pool=[credit("B", 1)], expire=True)
            self.assertFalse(self.options(s, object="land"))
            start = self.step(s, effect="tap", target="land")
            # External tap creates just the tap-linked consequence.
            forced = self.top(start)
            self.assertEqual(len(forced["stack"]), delayed)
            self.assertEqual(forced["life"]["B"], 20)
            passed = self.step(start, op="pass")
            rival = self.step(passed, object="land", kind="G")
            self.assertEqual((rival["life"]["B"], rival["passes"], rival["priority"]),
                             (20 - direct, 0, "B"))
            if delayed:
                rival = self.top(rival, effect="lose")
                self.assertEqual((rival["life"]["B"], rival["priority"], len(rival["stack"])),
                                 (19, "A", 1))
            ready = self.step(self.step(rival, op="pass"), op="pass")
            record, done = self.next_edge(ready, op="resolve", effect="tap")
            self.assertFalse(any(e["event"] == "tap" for e in record["events"]))
            self.assertEqual([(r["player"], r["kind"]) for r in done["pool"]], [("B", "G")])
            self.assertEqual(self.step(self.step(self.step(done, op="pass"), op="pass"),
                                       op="expire")["pool"], [])

    def test_blink(self):
        s = self.at(permanent("icy", "Icy Manipulator"), permanent("warp", "Eldrazi Displacer"),
                    permanent("guest", "Baleful Strix", owner="B"), pool=[credit("C", 4)])
        # The guest matches both target types. Selection is still unique.
        aimed = self.step(s, object="icy", target="guest")
        moved = self.top(self.step(aimed, object="warp", target="guest"))
        guest = self.by(moved, "guest")
        self.assertEqual((guest["generation"], guest["tapped"], guest["ready"], guest["controller"]),
                         (2, True, False, "B"))
        drawn = self.top(moved, effect="draw")
        self.assertEqual(drawn["drawn"], {"A": 0, "B": 1})
        failed = self.top(drawn, outcome="failed_target")
        self.assertEqual(failed["pool"], [])
        self.assertTrue(self.by(failed, "icy")["tapped"])
        token = self.at(permanent("warp", "Eldrazi Displacer"),
                        permanent("guest", "Baleful Strix", token=True), pool=[credit("C", 3)])
        end = self.top(self.step(token, object="warp", target="guest"))
        self.assertEqual((self.by(end, "guest")["zone"], end["stack"]), ("ceased", []))

    def test_observers(self):
        s = self.at(permanent("witch", "Falkenrath Noble"), permanent("friend", "Bastion of Remembrance"),
                    permanent("foe", "Blood Artist", controller="B"), permanent("pit", "High Market"))
        keys = []
        for a, child in self.options(s, sacrifice="witch"):
            self.assertEqual(child["life"], {"A": 20, "B": 20})
            self.assertEqual([v["player"] for v in child["stack"]], list("AAAB"))
            order = tuple((v["object"], v.get("target")) for v in child["stack"][1:])
            keys.append(order)
        expected = []
        for me, them in product("AB", repeat=2):
            pair = [("witch", me), ("friend", None)]
            for ours in (pair, pair[::-1]):
                expected.append(tuple(ours + [("foe", them)]))
        self.assertCountEqual(keys, expected)

    def test_copies(self):
        s = self.at(permanent("pit", "Phyrexian Tower"), permanent("meal", "Hunted Witness"),
                    permanent("green", "Parallel Lives"), permanent("white", "Anointed Procession"),
                    permanent("guard", "Essence Warden"))
        activation = self.step(s, sacrifice="meal")
        copies = self.options(self.step(self.step(activation, op="pass"), op="pass"))
        self.assertEqual(len(copies), 24)  # four cause identities, 4! orders
        for _, child in copies:
            self.assertEqual(len({v["id"] for v in child["objects"] if v["token"]}), 4)
            self.assertEqual(len({v["cause"] for v in child["stack"]}), 4)
            self.assertTrue(all(v["object"] == "guard" for v in child["stack"]))

    def test_treasure(self):
        initial = self.at(permanent("pit", "Viscera Seer"), permanent("victim", "Young Wolf", token=True,
                                                                         counters=1),
                          permanent("watch", "Midnight Reaper"), permanent("maker", "Pitiless Plunderer"))
        paid = self.step(initial, object="pit", sacrifice="victim")
        self.assertEqual([e["effect"] for e in paid["stack"]], ["scry", "treasure"])
        self.assertEqual(self.by(paid, "victim")["zone"], "ceased")
        self.assertFalse(self.options(paid, sacrifice="victim"))
        self.assertFalse(self.options(paid, effect="mana"))
        rich = self.top(paid)
        uses = self.options(rich, effect="mana")
        self.assertCountEqual([a["kind"] for a, _ in uses], list("WUBRG"))
        for a, end in uses:
            self.assertEqual(end["pool"][0]["amount"], 1)
            self.assertFalse(self.options(end, object=a["object"]))

    def test_return(self):
        for name, delta in (("Butcher Ghoul", 1), ("Safehold Elite", -1)):
            initial = self.at(permanent("pit", "Ashnod's Altar"), permanent("subject", name))
            restored = self.top(self.step(initial, sacrifice="subject"))
            self.assertEqual(self.by(restored, "subject")["counters"], delta)
            self.assertEqual(self.step(restored, sacrifice="subject")["stack"], [])
        start = self.at(permanent("back", "Reassembling Skeleton", zone="graveyard"), pool=[credit("B", 4)])
        one = self.step(start, effect="return")
        two = self.step(one, effect="return")
        end = self.top(self.top(two), outcome="stale_source")
        self.assertEqual((self.by(end, "back")["generation"], end["pool"]), (1, []))
        lone = self.at(permanent("corpse", "Doomed Necromancer"), pool=[credit("B", 1)])
        self.assertFalse(self.options(lone))

    def test_counters_and_draw(self):
        s = self.at(permanent("pay", "Yawgmoth, Thran Physician", ready=False),
                    permanent("meal", "Noble Hierarch"), permanent("wolf", "Young Wolf", counters=1))
        omit = self.top(self.step(s, sacrifice="meal", target=None))
        self.assertEqual(omit["drawn"]["A"], 1)
        lost = self.top(self.step(s, sacrifice="meal", target="meal"), outcome="failed_target")
        self.assertEqual((lost["drawn"]["A"], lost["life"]["A"]), (0, 19))
        cancelled = self.top(self.step(s, sacrifice="meal", target="wolf"))
        self.assertEqual(self.by(cancelled, "wolf")["counters"], 0)
        returns = self.step(cancelled, sacrifice="wolf", target=None)
        self.assertEqual(returns["stack"][-1]["effect"], "undying")
        q = self.at(permanent("vault", "Dreamstone Hedron"), library={"A": 2}, pool=[credit("R", 3)])
        partial = self.top(self.step(q, effect="draw"))
        self.assertEqual((partial["drawn"]["A"], partial["library"]["A"], partial["terminal"]),
                         (2, 0, "EMPTY_LIBRARY_DRAW"))

    def test_damage(self):
        s = self.at(permanent("aim", "Staff of Nin"), permanent("body", "Gold Myr", controller="B"),
                    permanent("punish", "Midnight Reaper", controller="B"), life={"B": 1})
        hit = self.top(self.step(s, target="body"))
        self.assertEqual(self.by(hit, "body")["zone"], "graveyard")
        self.assertEqual(hit["stack"][-1]["object"], "punish")
        ended = self.top(hit)
        self.assertEqual((ended["terminal"], ended["drawn"]["B"]), ("LIFE_ZERO", 1))
        direct = self.top(self.step(s, target="B"))
        self.assertEqual((direct["life"]["B"], direct["drawn"]["B"], direct["stack"]), (0, 0, []))

    def test_counter_stale(self):
        s = self.at(permanent("eat", "Bloodflow Connoisseur"), permanent("food", "Copper Myr"),
                    permanent("warp", "Eldrazi Displacer"), pool=[credit("C", 3)])
        a = self.step(s, sacrifice="food")
        b = self.top(self.step(a, target="eat"))
        end = self.top(b)
        self.assertEqual((self.by(end, "eat")["generation"], self.by(end, "eat")["counters"]), (2, 0))
