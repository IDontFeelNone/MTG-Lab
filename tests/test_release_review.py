"""Post-freeze adversarial observations from the independent read-only review."""
import unittest

from card_intelligence.state_mana.model import Invalid
from release_intelligence.population import Population
from test_release_companion import crosswalk
from test_knowledge_population import row


class Review(unittest.TestCase):
    def test_no_ability_does_not_mean_no_rules(self):
        for label in ('111','704.2'):
            p = Population([],changes=[label])
            for name in ('#creature','#clue','#treasure','#food'):
                with self.subTest(subject=name,dependency=label):
                    with self.assertRaises(Invalid):
                        p.select([name])

    def test_within_group_collision(self):
        for parent in (1,2):
            rows = [dict(row(1,10),collector_number='5a'),dict(row(parent,11),collector_number='5A')]
            for batch in (rows,rows[::-1]):
                with self.subTest(parent=parent):
                    self.assertEqual(crosswalk(batch).report()['supported_groups'],0)

    def test_noncanonical_type_line(self):
        from release_intelligence.inference import _candidate
        for text in ('Artifact — ', 'Artifact — Food // Creature', 'Artifact  Land'):
            self.assertIsNone(_candidate(dict(layout='normal', type_line=text,
                                               oracle_text='{T}: Add {U}.')))

    def test_label_normalization(self):
        rows = [dict(name=n,types=['artifact'],abilities=['tap: draw 1'])
                for n in ('Synthetic','Ｓynthetic')]
        with self.assertRaises(Invalid):
            Population(rows)
