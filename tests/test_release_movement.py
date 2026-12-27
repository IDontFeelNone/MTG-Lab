"""PM-283-006. Counts-only reassessment on original observations."""
from itertools import product
from unittest import TestCase

from release_intelligence import inference
from research_knowledge.policy import Refused
from test_release_corrections import assess, group
from test_knowledge_population import row


DRAW = '{T}: Draw a card.'
BOTH = (group(1), group(2, DRAW))
# These sets follow directly from the two observations. Never ask the
# implementation to supply the expected populations.
CONFIG = [
    ([], [], {1, 2}),
    (['draw'], [], {1}),
    (['fixed-production'], [], {2}),
    (['fixed-production'], ['121.1'], set()),
]


class Movement(TestCase):
    def test_all_availability_edges_and_clean_reconstruction(self):
        for (a, b, left), (c, d, right) in product(CONFIG, repeat=2):
            with self.subTest(left=left, right=right):
                prior = assess(list(BOTH), unavailable=a, changes=b)
                current = assess(list(BOTH[::-1]), previous=prior[0], unavailable=c, changes=d)
                clean = assess(list(BOTH), unavailable=c, changes=d)
                self.assertEqual(current[0].check(), clean[0].check())
                self.assertEqual(current[1], clean[1])
                result = inference._movement(prior, current)
                self.assertEqual([result[k] for k in (
                    'previous','current','gained','lost','revised','compiled',
                    'previously_withheld','withheld','strengthened','weakened',
                    'restored','stored','supplied','blocked')],
                    [len(left),len(right),len(right-left),len(left-right),0,0,
                     2-len(left),2-len(right),len(right-left),len(left-right),
                     len(right-left),2,2,2-len(right)])
                self.assertEqual(inference._movement(prior, clean),
                                 dict(result, compiled=2, rebuilt=2))

    def test_generated_dependency_and_repeated_restoration(self):
        records = [group(1), group(2, '{T}: Create a Clue token.')]
        start = last = assess(records)
        self.assertEqual(len(start[0].descriptors()), 2)
        for rule in ('121','121.1','111.7','704.5d'):
            blocked = assess(records, previous=last[0], changes=[rule])
            loss = inference._movement(last, blocked)
            self.assertEqual((loss['lost'], loss['current'], loss['compiled']), (1,1,0))
            last = assess(records, previous=blocked[0], changes=[])
            self.assertEqual(inference._movement(blocked,last)['restored'], 1)
            self.assertEqual(start[0].check(), last[0].check())

    def test_disagreement_and_unsupported_are_not_blocked_storage(self):
        other = dict(group(1, DRAW), id=row(1,23)['id'], collector_number='23')
        rows = [group(1), group(2,'Extra.'), other, group(3, DRAW)]
        start = assess(list(BOTH))
        for records in (rows, rows[::-1]):
            changed = assess(records, previous=start[0], changes=['121'])
            result = inference._movement(start, changed)
            self.assertEqual([result[k] for k in ('supplied','stored','conflicts',
                'unsupported','current','lost','added','compiled','blocked')], [3,1,1,1,0,2,1,1,1])
            empty = assess([dict(group(9), oracle_id=None)], previous=changed[0])
            end = inference._movement(changed, empty)
            self.assertEqual((end['removed'], end['supplied'], end['lost']), (3,0,0))

    def test_revised_during_withdrawal_and_invalid_output(self):
        start = assess(list(BOTH))
        rows = [group(1, '{T}: Add {R}.'), group(2, '{2}: Draw a card.')]
        next_ = assess(rows, previous=start[0], unavailable=['draw'])
        result = inference._movement(start, next_)
        self.assertEqual((result['revised'],result['compiled'],result['lost']), (1,2,1))
        for field in ('current','stored','withheld','previous','supplied','lost',
                      'revised','compiled','conflicts','dropped','removed','restored','extra'):
            with self.subTest(field=field), self.assertRaises(Refused):
                inference._validate_movement(dict(result, **{field: result.get(field,0)+1}))
        with self.assertRaises(Refused):
            inference._movement(start, (next_[0], {}))
        with self.assertRaises(Refused):
            inference._movement(assess([group(9)]), next_)

    def test_integrated_scale_and_reverse_reconstruction(self):
        for n in (5000, 20000):
            records = [group(i, DRAW) if i%2 else group(i) for i in range(1,n+1)]
            before = assess(records, unavailable=['draw'])
            revised = assess(records[::-1], previous=before[0], unavailable=[])
            counts = inference._movement(before, revised)
            self.assertEqual((counts['restored'], counts['current'], counts['compiled']), (n//2,n,0))
            self.assertEqual(revised[0].check(), assess(records)[0].check())
            del records, before, revised

    def test_sealed_competing_review_and_printing_movements(self):
        g, d, u = '{T}: Add {G}.', '{T}: Draw a card.', 'Extra.'
        twin = dict(group(6, d), id=group(61, d)['id'], collector_number='61')
        start = [group(i,t) for i,t in enumerate((g,g,d,d,u,g,g),1)] + [twin]
        a = [group(i,t) for i,t in zip((1,2,3,4,5,6,8),(g,d,d,g,g,d,u))]
        b = [group(i,t) for i,t in zip((1,2,3,4,5,6,8),(g,g,d,g,g,g,d))] + [twin]
        end = [group(3,g),group(6,d),group(8,d)]
        fields = ('previous current gained lost revised compiled restored added removed '
                  'conflicts unsupported blocked supplied stored').split()
        prior = assess(start, unavailable=['draw'])
        for rows, off, changes, counts in (
            (a,['fixed-production'],[],(3,3,2,2,1,4,1,1,1,0,1,3,7,6)),
            (b,[],[],(3,6,4,1,1,2,3,0,0,1,0,0,7,6)),
            (b[::-1],['fixed-production'],['121.1'],(6,0,0,6,0,0,0,0,0,1,0,6,7,6)),
            (b,[],[],(0,6,6,0,0,0,6,0,0,1,0,0,7,6)),
            (end,['draw'],[],(6,1,0,5,1,2,0,0,4,0,0,2,3,3)),
        ):
            opts = dict(unavailable=off, changes=changes)
            current = assess(rows, previous=prior[0], **opts)
            actual = inference._movement(prior,current)
            self.assertEqual(tuple(actual[k] for k in fields), counts)
            clean = assess(rows, **opts)
            self.assertEqual(current[0].check(), clean[0].check())
            self.assertEqual(current[1], clean[1])
            prior = current

    def test_historical_model_for_original_sixteen(self):
        # Recompute the superseded equations with the original two observations.
        # This test intentionally keeps the defect visible, never as a fallback.
        outcomes = []
        for (a,b,left), (c,d,right) in product(CONFIG, repeat=2):
            old = assess(list(BOTH), unavailable=a, changes=b)[0]
            new = assess(list(BOTH), previous=old, unavailable=c, changes=d)[0]
            delta = new.delta(old)
            if (len(old._records)-len(delta['lost']) != len(new._records)-len(delta['gained'])
                    or new.recompiled != len(delta['gained'])+len(delta['revised'])):
                outcomes.append('OUTPUT_SCOPE')
            elif len(old._records) != len(left) or len(new._records) != len(right):
                outcomes.append('double-count')
            else:
                outcomes.append('correct')
        self.assertCountEqual(outcomes, ['OUTPUT_SCOPE']*12 + ['double-count']*3 + ['correct'])

    def test_sealed_conflict_is_orthogonal_to_public_reason_and_restoration(self):
        rows = [group(71, produced_mana=['R']), group(72, 'Extra.'), group(73, DRAW)]
        prior = assess(rows, unavailable=['draw'])
        current = assess(rows[::-1], previous=prior[0], unavailable=[])
        self.assertCountEqual(current[1].values(), ['contradictory-produced-mana', 'unsupported-text'])
        self.assertTrue(current[1].items() <= prior[1].items())
        result = inference._movement(prior, current)
        self.assertEqual([result[k] for k in (
            'old_conflicts','conflicts','unsupported','old_blocked','blocked',
            'previous','current','gained','restored','compiled','supplied','stored')],
            [1,1,1,1,0,0,1,1,1,0,3,1])
