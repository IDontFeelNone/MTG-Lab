"""Independent group panel after e21ff96b. All mechanics and identities are invented.

Real labels serve only as distractors. No row describes a source printing.
For each pair, all three printings of the first identity agree. The second
identity has two votes for the same premise and one material contradiction.
Neither a majority nor the first or last printing can settle that identity.
"""
import io
from unittest import TestCase

from release_intelligence.inference import _assess
from test_knowledge_population import as_data, row
from test_release_companion import crosswalk


# Eligible label, withheld label, common premise, change on the dissenting row.
EXPECTED = (
    # Payment requires available life up front. Loss follows production.
    ('Crystal Rod', 'Ivory Cup',
     dict(type_line='Artifact', oracle_text='{T}, Pay 3 life: Add {B}.', produced_mana=['B']),
     dict(oracle_text='{T}: Add {B}. You lose 3 life.')),
    # Same effect, different set of deaths observed.
    ('Iron Star', 'Wooden Sphere',
     dict(type_line='Artifact', oracle_text='Whenever a creature dies, create a Clue token.'),
     dict(oracle_text='Whenever a creature an opponent controls dies, create a Clue token.')),
    # One printing advertises an extra output with no supporting ability.
    ('Throne of Bone', 'Sol Grail',
     dict(type_line='Artifact', oracle_text='{T}: Add {G} or {B}.', produced_mana=['B', 'G']),
     dict(produced_mana=['B', 'G', 'U'])),
    # The two tags qualify the permanent for different sacrifice costs.
    ('Spinning Wheel', 'Temple Bell',
     dict(type_line='Artifact — Food', oracle_text='{T}: Add {C}.'),
     dict(type_line='Artifact — Clue')),
    # A different lethal damage threshold matters even with identical text.
    ('Glass Golem', 'Clockwork Beetle',
     dict(type_line='Artifact Creature', power='1', toughness='4',
          oracle_text='When this creature dies, create a Treasure token.'),
     dict(toughness='5')),
    # The second field claims a different death keyword.
    ('Goblin Welder', 'Bog Imp',
     dict(type_line='Creature', toughness='3', oracle_text='Persist', keywords=['Persist']),
     dict(keywords=['Undying'])),
    # A hand recovery cannot substitute for a return to play.
    ('Wild Mongrel', 'Sea Serpent',
     dict(type_line='Creature', toughness='2',
          oracle_text='{B}: Return target creature card from your graveyard to your hand.'),
     dict(oracle_text='{B}: Return target creature card from your graveyard to the battlefield.')),
    # Both printings share a first ability. Only the listener's quantity differs.
    ('Grizzly Bears', 'Copper Tablet',
     dict(type_line='Creature', toughness='6',
          oracle_text='This creature enters tapped.\nWhenever you gain life, draw that many cards.'),
     dict(oracle_text='This creature enters tapped.\nWhenever you gain life, draw a card.')),
)


def panel(shift):
    labels = [name for pair in EXPECTED for name in pair[:2]]
    rows, eligible, withheld = [], set(), set()
    for index in range(len(labels)):
        _, _, common, change = EXPECTED[index // 2]
        name = labels[(index + shift) % len(labels)]
        dissent = index % 2
        for slot in range(3):
            record = row(401 + index, 8001 + 3 * index + slot, name)
            record.update(common)
            if dissent and slot == 2:
                record.update(change)
            rows.append(record)
        (withheld if dissent else eligible).add('scryfall.oracle.' + record['oracle_id'])
    return rows, eligible, withheld


class PrintingGroups(TestCase):
    def test_unanimity_and_label_independence(self):
        baseline = None
        # Shift by an odd number across pair boundaries so that every name
        # changes both its assigned mechanics and its expected eligibility.
        for shift in (0, 3):
            rows, eligible, withheld = panel(shift)
            for ordered in (rows, rows[::-1]):
                with self.subTest(shift=shift, reverse=ordered is not rows):
                    pop, gaps = _assess(io.BytesIO(as_data(ordered)), crosswalk(ordered),
                                        release='panel')
                    observed = pop.descriptors()
                    self.assertEqual(set(observed), eligible)
                    self.assertEqual(set(gaps), withheld)
                    if baseline is None:
                        baseline = observed
                    self.assertEqual(observed, baseline)
