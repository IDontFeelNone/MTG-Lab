"""Independent synthetic challenges for release 3924db71."""

import unittest

from card_intelligence.state_mana.model import Invalid
from release_intelligence.inference import _candidate
from release_intelligence.population import Population
from test_knowledge_population import row
from test_release_companion import crosswalk


class SecondReleaseChecks(unittest.TestCase):
    def test_token_review_also_blocks_direct_template_requests(self):
        rows = [dict(name="Signal Lens", types=["artifact"], abilities=["tap: draw 1"])]
        for change in ("111.4", "704.5d"):
            for token in ("#food", "#clue", "#treasure", "#creature"):
                with self.subTest(change=change, token=token):
                    population = Population(rows, changes=[change])
                    with self.assertRaises(Invalid):
                        population.select([token])

    def test_draw_review_reaches_the_creator_through_a_clue(self):
        rows = [dict(name="Trace Dial", types=["artifact"], abilities=["tap: create 1 clue"])]
        Population(rows, changes=[]).select(["Trace Dial"])
        population = Population(rows, changes=["121.1"])
        with self.assertRaises(Invalid):
            population.select(["Trace Dial"])

    def test_compatibility_digits_cannot_hide_a_duplicate_name(self):
        rows = [
            dict(name="Coil ②", types=["artifact"], abilities=["tap: draw 1"]),
            dict(name="Coil 2", types=["artifact"], abilities=["tap: create 1 clue"]),
        ]
        with self.assertRaises(Invalid):
            Population(rows, changes=[])

    def test_normalized_slot_collision_quarantines_both_families(self):
        first, sibling, second, other, clean = [
            row(1, 1), row(1, 2), row(2, 3), row(2, 4), row(3, 5)
        ]
        for printing, number in zip((first, sibling, second, other, clean),
                                    ("7a", "8", " ７Ａ ", "9", "10")):
            printing.update(set="qzx", collector_number=number, lang="en")
        report = crosswalk([sibling, second, clean, first, other]).report()
        self.assertEqual(report["supported_groups"], 1)
        self.assertEqual(report["quarantined_groups"], 2)
        self.assertEqual(report["eligible_printings"], 1)

    def test_mana_prefix_cannot_mask_an_unsupported_ability(self):
        artifact = dict(layout="normal", type_line="Artifact", oracle_text="{T}: Add {U}.")
        self.assertIsNotNone(_candidate(artifact))
        artifact["oracle_text"] += "\nWhenever a player shuffles, exile this artifact."
        self.assertIsNone(_candidate(artifact))
