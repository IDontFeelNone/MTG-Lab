"""Fresh authored dependency challenges against frozen e21ff96b.

These expectations come from the declared costs, token counts and timing.
The labels refer to synthetic observations and have no identity significance.
"""
from unittest import TestCase

from card_intelligence.state_mana.model import Invalid
from release_intelligence import search
from release_intelligence.population import Population


def observation(name, ability, kind='artifact'):
    return dict(name=name, types=[kind], abilities=[ability])


PLAIN = 'Indigo Reservoir'
EXIT = 'Paper Receipt'
PRESS = 'Print Two'
REWARD = 'Redeem Receipt'
DOUBLE = 'Carbon Copy'


def rows():
    return [
        observation(PLAIN, 'tap: produce 1 of U'),
        observation(EXIT, 'sacrifice self: draw 1'),
        observation(PRESS, 'tap: create 1 clue'),
        observation(REWARD, 'when you sacrifice a clue: create 1 creature', 'enchantment'),
        observation(DOUBLE, 'double your tokens', 'enchantment'),
        observation('Ticket Office', 'sacrifice token: draw 1'),
        observation('New Arrival', 'when your token enters: draw 1'),
        observation('Redeemed', 'when you sacrifice a token: draw 1'),
        observation('Fleeting', 'when your creature token dies: draw 1'),
        observation('Durable', 'when another nontoken creature you control dies: draw 1'),
        observation('Paper Trail', 'tap: create 1 creature'),
    ]


def amount(field, value, **extra):
    return dict(player='A', field=field, value=value, **extra)


def question(objects, depth, *tests, **state):
    return dict(state=dict(objects=objects, **state), depth=depth, budget=1000,
                goals=dict(result=dict(tests=list(tests), steps=[], settled=True)))


class TokenDependencies(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Population(rows())
        cls.withdrawn = cls.base.revise(rows(), changes=['111.7'])

    def check_answer(self, pop, query, expected):
        report = search.compare(query, population=pop)
        self.assertTrue(report['complete'], report['gaps'])
        self.assertIs(report['jointly'], expected)
        self.assertEqual(report['witness'] is not None, expected)
        if expected:
            final = search.verify(query, report['witness'], population=pop)
            self.assertEqual(final, report['final'])
            search.replay(query, report, report['report_id'], population=pop)
        return report

    def test_clue_payment_and_doubled_followup(self):
        # Four actions make two Clues. Spending two mana and one Clue
        # puts a trigger above the draw. Two resolutions cost six more
        # actions. One Clue and two creatures remain when the draw settles.
        query = question(
            [dict(id='press', card=PRESS), dict(id='reward', card=REWARD),
             dict(id='copy', card=DOUBLE)], 11,
            amount('tokens', 3), amount('creatures', 2), amount('pool', 0),
            amount('drawn', 1), amount('library', 0),
            pool=[dict(id='fund', kind='C', amount=2)], library={'A': 1},
        )
        self.check_answer(self.base, dict(query, depth=10), False)
        report = self.check_answer(self.base, query, True)
        with self.assertRaises(Invalid):
            search.compare(query, population=self.withdrawn)
        with self.assertRaises(Invalid):
            search.verify(query, report['witness'], population=self.withdrawn)
        with self.assertRaises(Invalid):
            search.replay(query, report, report['report_id'], population=self.withdrawn)
        restored = self.withdrawn.revise(rows(), changes=[])
        self.check_answer(restored, query, True)

    def test_instance_status_and_ordinary_production(self):
        card = dict(id='source', card=PLAIN)
        token = dict(card, token=True)
        for rule in ('111', '111.4', '111.7', '704.5d'):
            with self.subTest(rule=rule):
                pop = Population(rows(), changes=[rule])
                ordinary = pop.instance(card)
                marked = pop.instance(token)
                self.assertEqual(ordinary['card'], marked['card'])
                self.assertFalse(ordinary['blocks'])
                self.assertTrue(marked['blocks'])
                self.assertTrue({'111', '704.5d'}.issubset(marked['depends']))
                self.assertFalse({'111', '704.5d'}.intersection(ordinary['depends']))
                with self.assertRaises(Invalid):
                    pop.select([token])
                pop.select([card])
        goal = amount('pool', 1, kind='U')
        self.check_answer(self.base, question([token], 1, goal), True)
        self.check_answer(self.withdrawn, question([card], 1, goal), True)
        with self.assertRaises(Invalid):
            search.compare(question([token], 1, goal), population=self.withdrawn)

        # A token flag augments the dependency set. It cannot erase a
        # withdrawn rule needed by the underlying production ability.
        mana_review = self.withdrawn.revise(rows(), changes=['605'])
        for obj in (card, token):
            self.assertTrue(mana_review.instance(obj)['blocks'])
            with self.assertRaises(Invalid):
                mana_review.select([obj])

    def test_without_any_token_in_the_starting_position(self):
        for row in rows():
            name = row['name']
            obj = dict(id='probe', card=name)
            with self.subTest(name=name):
                self.base.select([obj])
                if name in (PLAIN, EXIT):
                    self.withdrawn.select([obj])
                else:
                    with self.assertRaises(Invalid):
                        self.withdrawn.select([obj])

    def test_goal_alone_can_require_review(self):
        obj = dict(id='receipt', card=EXIT)
        draw = amount('drawn', 1)
        ceased = dict(object='receipt', field='zone', value='ceased')
        grave = dict(ceased, value='graveyard')
        self.check_answer(self.withdrawn, question([obj], 4, draw, grave), True)
        self.check_answer(self.base, question([dict(obj, token=True)], 4, draw, ceased), True)
        for goal, expected in ((amount('tokens', 0), True), (ceased, False)):
            with self.subTest(goal=goal):
                query = question([obj], 4, draw, goal)
                self.check_answer(self.base, query, expected)
                with self.assertRaises(Invalid):
                    search.compare(query, population=self.withdrawn)
