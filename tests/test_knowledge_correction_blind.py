"""Independent probes using fictional releases and the original projection roster."""
import unittest

from research_knowledge import cards, document, effects, engine, local, state


class CounterTiming(unittest.TestCase):
    def test_mixed_departures_and_later_deaths(self):
        # Both players lose a blocked returner and an eligible one. Two
        # survivors lose opposing pairs before the next damage checkpoint.
        subjects = [
            ('ash', 'Butcher Ghoul', 'A', 1, 1),
            ('elm', 'Kitchen Finks', 'B', -1, 0),
            ('fir', 'Young Wolf', 'B', 0, 0),
            ('oak', 'Safehold Elite', 'A', 0, 0),
            ('ivy', 'Strangleroot Geist', 'B', 1, 0),
            ('yew', 'Safehold Elite', 'A', -1, 0),
        ]
        changes = [('ash', -1), ('elm', 1), ('fir', -1), ('ivy', -1), ('yew', 1)]
        defs = cards.descriptors()
        for order in (subjects, subjects[::-1]):
            for updates in (changes, changes[::-1]):
                with self.subTest(first=order[0][0], changed_first=updates[0][0]):
                    objects = [dict(id=k, card=c, controller=p, counters=n, damage=d)
                               for k, c, p, n, d in order]
                    tx = effects.Transaction(engine.initial(dict(objects=objects), defs), defs)
                    for k, delta in updates:
                        tx.counter(state.get(tx.s, k), delta)
                    for k in ('elm', 'oak'):
                        state.get(tx.s, k)['damage'] = 2
                    tx.checkpoint()
                    deaths = [e for e in tx.events if e['event'] == 'death']
                    cancellations = [e for e in tx.events if e['event'] == 'cancel_counters']
                    self.assertCountEqual([e['object'] for e in deaths], ['ash', 'elm', 'fir', 'oak'])
                    self.assertCountEqual([e['object'] for e in cancellations], ['ash', 'elm', 'ivy', 'yew'])
                    self.assertEqual(len({e['batch'] for e in deaths + cancellations}), 1)
                    self.assertCountEqual([(e['object'], e['effect']) for e in tx.pending],
                                          [('fir', 'undying'), ('oak', 'persist')])
                    for k in ('ivy', 'yew'):
                        survivor = state.get(tx.s, k)
                        self.assertEqual(survivor['counters'], 0)
                        survivor['damage'] = 2
                    tx.checkpoint()
                    self.assertCountEqual([(e['object'], e['effect']) for e in tx.pending],
                                          [('fir', 'undying'), ('oak', 'persist'),
                                           ('ivy', 'undying'), ('yew', 'persist')])
                    self.assertEqual(sum(e['event'] == 'cancel_counters' for e in tx.events), 4)

    def test_unsettled_pairs_and_excess(self):
        defs = cards.descriptors()
        # A forbidden stock present at death blocks the trigger even if
        # every counter of that sign would disappear in this same batch.
        for card, trigger, forbidden in [('Young Wolf', 'undying', 1),
                                         ('Kitchen Finks', 'persist', -1)]:
            for changes, eligible in [((), True), ((-forbidden,), True), ((forbidden,), False),
                                      ((1, -1), False), ((-1, 1), False),
                                      ((forbidden, -forbidden, -forbidden), False),
                                      ((-forbidden, -forbidden, forbidden), False)]:
                with self.subTest(card=card, changes=changes):
                    s = engine.initial(dict(objects=[dict(id='seed', card=card)]), defs)
                    tx = effects.Transaction(s, defs)
                    subject = state.get(tx.s, 'seed')
                    for step in changes:
                        tx.counter(subject, step)
                    subject['damage'] = 4
                    tx.checkpoint()
                    self.assertEqual([e['object'] for e in tx.events if e['event'] == 'death'], ['seed'])
                    self.assertEqual([e['effect'] for e in tx.pending], [trigger] if eligible else [])


PRODUCTION = set('''choice-production fixed-production context-production life-production
                    population-production paid-production convert-artifact convert-creature
                    convert-self'''.split())
TARGETED = set('tap untap damage blink return_target'.split())
OTHERS = set('''gain scry counter draw return shrink_draw tap-lose death-drain own_death-drain
                another_death-drain another_death-treasure self_death-token self_death-undying
                self_death-persist self_enter-gain another_enter-gain self_enter-draw
                own_nontoken_death-draw'''.split())
STATIC = {'haste', 'double_tokens'}


def edition(revision=None):
    date = 2 if revision else 1
    headings = ['1. Instruments', '100. Bells', '4. Notes', '405. Chords',
                '6. Conductors', '605. Signals']
    body = [headings[0], headings[1], '100.1. Listen.', headings[2], headings[3],
            '405.6. Tune.', '405.6b Lower.', '405.6c Raise.', headings[4], headings[5],
            '605.1. Start.', '605.1a Lift.', '605.1b Hold.', '605.3. Finish.',
            '605.3a Fold.', '605.3b Sit.', '605.3c Rest.', '605.3d Bow.']
    for i, line in enumerate(body):
        if line.split()[0].rstrip('.') == revision:
            body[i] += ' Twice.'
    lines = ['Beacon Circuit Comprehensive Rules', f'Effective December {date}, 2026',
             'Contents', *headings, 'Glossary', 'Credits', *body, 'Glossary',
             'Bell', 'A tuned instrument.', 'Credits', 'Original.']
    return document._parse(('\n'.join(lines) + '\n').encode(), f'2026-12-0{date}')


class SelectorScope(unittest.TestCase):
    def test_selector_relations(self):
        classified = PRODUCTION | TARGETED
        stack = TARGETED | OTHERS
        for labels, expected in [
            ([], set()), (['6'], classified | OTHERS | STATIC),
            (['605'], classified), (['605.1'], classified), (['605.1a'], classified),
            (['605.3'], PRODUCTION), (['605.3b'], PRODUCTION),
            (['605.1b', '605.3d', '605.30', '605.10'], set()),
            (['605.1aa', '605.3ca'], set()), (['605.3a', '605.3a', '605.1b'], PRODUCTION),
            (['405'], stack | PRODUCTION), (['405.6'], stack | PRODUCTION),
            (['405.6c'], stack | PRODUCTION), (['405.6b'], stack),
            (['405.60', '405.6ca'], stack), (['405.6b', '605.3'], stack | PRODUCTION),
            (['605.1', '605.3b', '605.1a'], classified), (['5', '606', '604.1a'], set()),
        ]:
            with self.subTest(labels=labels):
                self.assertCountEqual(cards.invalidated(labels), expected)

    def test_release_fanout(self):
        # 33 lands, 19 creature producers and 20 other producers. Eight
        # further subjects have targeted activations. Plunderer can create a
        # Treasure. Of 110 subjects only four exclusively grant static effects.
        old = edition()
        keys = ('candidate_changed', 'affected_projections',
                'reachable_affected_projections', 'retained_affected_projections')
        for label, counts in [
            ('100.1', (0, 0, 0, 0)), ('605.1b', (0, 0, 0, 0)), ('605.3d', (0, 0, 0, 0)),
            ('605.1', (14, 80, 81, 80)), ('605.1a', (14, 80, 81, 80)),
            ('605.3', (9, 72, 73, 72)), ('605.3c', (9, 72, 73, 72)),
            ('405.6', (32, 106, 106, 72)), ('405.6c', (32, 106, 106, 72)),
        ]:
            with self.subTest(label=label):
                summary = local._impact(old, edition(label))
                self.assertEqual(tuple(summary[key] for key in keys), counts)
