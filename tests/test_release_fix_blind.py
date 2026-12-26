"""PM283 extraction holdout, designed after freeze e21ff96b16e8e6ba3d965f43ce2e506cffb54763.

These are hypothetical observations written for this test. Real Card names
are display labels only. Costs, quantities, scopes and characteristics have
been deliberately invented or varied. No row represents a printing or a
claim about current text. The unit of scoring is one authored text, with
two additional identity checks excluded from the classification denominator.

The expected values below are hand-written using the two interface documents
and the field conventions of test_release_extraction. No parser or recognizer
supplied labels. Each pair has one representable premise and one near miss.
"""

import unittest
from copy import deepcopy

from release_intelligence.extraction import extract


# Label, base type, optional toughness, positive text, exact ordered abilities,
# withheld text. Similar costs, outputs and event bindings are intentional.
PANEL = (
    (
        'Mind Stone', 'Artifact', None,
        '{T}: Add {C}.\n{3}, {T}, Sacrifice this artifact: Draw two cards.',
        [dict(op='mana', tap=True, kinds='C', amount=1),
         dict(op='draw', tap=True, sacrifice='self', cost=['3'], amount=2)],
        '{T}: Add {C}.\n{3}, {T}, Sacrifice this artifact: Draw two cards. '
        'Activate only during your upkeep.',
    ),
    (
        'Hedron Archive', 'Artifact', None,
        '{T}: Add {C}{C}.\n{3}, {T}, Sacrifice this artifact: Draw a card.',
        [dict(op='mana', tap=True, kinds='C', amount=2),
         dict(op='draw', tap=True, sacrifice='self', cost=['3'])],
        '{T}: Add {C}{C}.\n{3}, {T}, Sacrifice this artifact: '
        'Draw a card for each land you control.',
    ),
    (
        'Mana Confluence', 'Land', None,
        '{T}, Pay 3 life: Add {G} or {W}.',
        [dict(op='mana', tap=True, kinds='GW', amount=1, life=3)],
        '{T}, Pay 3 life: Add {G} or {W}. Spend this mana only to cast spells.',
    ),
    (
        'Tarnished Citadel', 'Land', None,
        '{T}: Add {G} or {W}. You lose 3 life.',
        [dict(op='mana', tap=True, kinds='GW', amount=1, loss=3)],
        '{T}: Add {G} or {W}. You lose 3 life at the beginning of the next end step.',
    ),
    (
        'Sunbeam Spellbomb', 'Artifact', None,
        '{2}{W}, Sacrifice this artifact: You gain 4 life.',
        [dict(op='gain', cost=['2', 'W'], sacrifice='self', amount=4)],
        '{2}{W}, Sacrifice this artifact: Target teammate gains 4 life.',
    ),
    (
        'Pyrite Spellbomb', 'Artifact', None,
        '{2}{R}, Sacrifice this artifact: This artifact deals 4 damage to target player.',
        [dict(op='damage', cost=['2', 'R'], sacrifice='self', amount=4, target='player')],
        '{2}{R}, Sacrifice this artifact: This artifact deals 4 damage to target player '
        'who drew a card this turn.',
    ),
    (
        'Icy Manipulator', 'Artifact', None,
        '{2}, {T}: Tap target land.',
        [dict(op='tap', cost=['2'], tap=True, target='land')],
        '{2}, {T}: Tap target nonbasic land.',
    ),
    (
        'Prodigal Sorcerer', 'Creature', 2,
        '{T}: This creature deals 4 damage to target opponent.',
        [dict(op='damage', tap=True, amount=4, target='opponent')],
        '{T}: This artifact deals 4 damage to target opponent.',
    ),
    (
        'Moldervine Reclamation', 'Enchantment', None,
        'Whenever a nontoken creature you control dies, you gain 3 life.',
        [dict(op='gain', on='own_nontoken_death', amount=3)],
        'Whenever a nontoken creature you own dies, you gain 3 life.',
    ),
    (
        'Sangromancer', 'Creature', 4,
        'Whenever a creature an opponent controls dies, you gain 2 life.',
        [dict(op='gain', on='opponent_death', amount=2)],
        'Whenever a creature an opponent controls dies, you may gain 2 life.',
    ),
    (
        'Dark Prophecy', 'Enchantment', None,
        'Whenever a creature token you control dies, draw two cards.',
        [dict(op='draw', on='own_token_death', amount=2)],
        'Whenever a creature token you control dies for the first time each turn, '
        'draw two cards.',
    ),
    (
        'Gravedigger', 'Creature', 3,
        'When this creature enters the battlefield, return target creature card '
        'from your graveyard to your hand.',
        [dict(op='regrow', on='self_enter', target='creature')],
        'When this creature enters the battlefield, return target creature card '
        'from an opponent\'s graveyard to your hand.',
    ),
    (
        'Butcher Ghoul', 'Creature', 2,
        'Undying\nWhen this creature dies, draw two cards.',
        [dict(op='undying', on='self_death'), dict(op='draw', on='self_death', amount=2)],
        'Undying\nWhen this creature dies, draw two cards, then discard a card.',
    ),
    (
        'Sightless Ghoul', 'Creature', 3,
        'This creature enters tapped.\nPersist',
        [dict(op='enter_tapped'), dict(op='persist', on='self_death')],
        'This creature enters tapped unless you control an artifact.\nPersist',
    ),
)


def score():
    """Count abstentions as negative predictions, including missed positives.

    Coverage is the fraction of all cases receiving a projection. Precision
    and recall here concern the decision to project. Exact ability checks
    additionally count family errors within parameter discrepancies.
    """
    counts = dict(TP=0, TN=0, FP=0, FN=0)
    statuses, decisions = {}, []
    families, parameters, identity, invalid = [], [], [], []
    for i, (label, base, toughness, positive, abilities, negative) in enumerate(PANEL):
        for expected, text in ((True, positive), (False, negative)):
            case = label + ('/supported' if expected else '/withhold')
            row = dict(layout='normal', type_line=base, oracle_text=text)
            if toughness is not None:
                row['toughness'] = str(toughness)
            result = extract(dict(row, name=label))
            # Keep the first answer stable even if a later call reuses state.
            result = deepcopy(result)
            for mode, variant in (
                ('anonymous', dict(row)),
                ('misleading', dict(row, name=PANEL[(i + 5) % len(PANEL)][0])),
            ):
                if extract(variant) != result:
                    identity.append([case, mode])
            status = result['status']
            statuses[status] = statuses.get(status, 0) + 1
            recognized = status == 'recognized'
            outcome = ('T' if recognized == expected else 'F') + ('P' if recognized else 'N')
            counts[outcome] += 1
            decisions.append(dict(case=case, outcome=outcome, status=status,
                                  reason=result.get('reason')))
            desc, norm = result['descriptor'], result['normalized']
            if not recognized:
                if (status not in ('partial', 'unsupported', 'conflict')
                        or desc is not None or norm is not None):
                    invalid.append(case)
                continue
            if not isinstance(desc, dict) or not isinstance(norm, dict):
                invalid.append(case)
                continue
            if not expected:
                continue
            got = desc.get('abilities', [])
            if [a.get('op') for a in got] != [a['op'] for a in abilities]:
                families.append(case)
            if (got != abilities or norm.get('types') != [base.lower()]
                    or norm.get('toughness') != toughness):
                parameters.append(dict(case=case, expected=abilities, actual=got,
                                       types=norm.get('types'), toughness=norm.get('toughness')))
    projected = counts['TP'] + counts['FP']
    positives = counts['TP'] + counts['FN']
    total = sum(counts.values())
    return dict(counts, total=total, statuses=statuses, decisions=decisions,
                abstentions=total - projected, coverage=projected / total,
                precision=counts['TP'] / projected if projected else None,
                recall=counts['TP'] / positives, family_discrepancies=families,
                parameter_discrepancies=parameters, identity_checks=2 * total,
                identity_discrepancies=identity, invalid_results=invalid)


class BlindExtractionTest(unittest.TestCase):
    def test_frozen_panel(self):
        result = score()
        self.assertEqual(len(set(row[0] for row in PANEL)), 14)
        self.assertEqual((result['TP'], result['TN'], result['FP'], result['FN']),
                         (14, 14, 0, 0), result)
        for key in ('family_discrepancies', 'parameter_discrepancies',
                    'identity_discrepancies', 'invalid_results'):
            with self.subTest(check=key):
                self.assertEqual(result[key], [])
