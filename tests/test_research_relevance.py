"""Finite differential oracle for dependency relevance on reviewed route panels."""
import unittest

from private_research import routes, lands


class Relevance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = {subject: g for g in routes.catalog().values() for subject in g['subjects']}

    def question(self, *producers, opponent='snow-wastes-mana', **kw):
        return dict(dict(controlled=[self.groups[n] for n in ('port-utility', *producers)],
                         opposing=self.groups[opponent], eligible=True, priority=True,
                         colorless_only=True, palette=None), **kw)

    def test_complete_palette_differential(self):
        # Each admitted color has two outcomes (pass, respond with C).
        # An imposed C filter is stricter than a generic payment.
        for restricted in (True, False):
            q = self.question('tower-mana', colorless_only=restricted)
            counts = set()
            for mask in range(32):
                chosen = [v for i, v in enumerate('WUBRG') if mask & (1 << i)]
                with self.subTest(restricted=restricted, palette=chosen):
                    result = routes.discover(dict(q, palette=chosen))
                    expected = set() if restricted else {(c, b) for c in chosen for b in (0, 1)}
                    self.assertEqual(result['count'], len(expected))
                    self.assertEqual({(r['paid_from']['choice'], r['opposing_mana'])
                                      for r in result['routes']}, expected)
                    counts.add(result['count'])
            unknown = routes.discover(q)
            self.assertEqual(unknown['complete'], len(counts) == 1)
            if restricted:
                self.assertEqual((unknown['status'], unknown['count'], unknown['gaps']),
                                 ('NO_ROUTE_IN_DOMAIN', 0, []))
            else:
                self.assertEqual((unknown['status'], unknown['count'], unknown['gaps']),
                                 ('UNKNOWN', None, [['A', 'tower-mana', 'NEED_PALETTE']]))

    def test_restricted_funding_does_not_restrict_opponent(self):
        q = self.question('tower-mana', 'coffers-mana', 'citadel-colorless', opponent='city-mana')
        r = routes.discover(q)
        self.assertEqual((r['gaps'], r['count']), ([], 6))
        self.assertEqual({p['paid_from']['subject'] for p in r['routes']}, {'citadel-colorless'})
        self.assertEqual({p['response']['choice'] if p['response'] else None for p in r['routes']},
                         {None, *'WUBRG'})
        swapped = routes.discover(dict(q, controlled=q['controlled'][::-1]))
        self.assertEqual(r['routes'], swapped['routes'])
        self.assertEqual(routes.detail(q, r, r['id'], 0)['witness']['status'], 'SATISFIED')

    def test_downstream_dependencies_require_possible_funding(self):
        for target in ('tower-mana', 'coffers-mana'):
            dead = self.question('tower-mana', 'coffers-mana', opponent=target)
            live = self.question('snow-wastes-mana', 'tower-mana', opponent=target)
            for q in (dead, self.question(opponent=target), dict(live, priority=None, eligible=False),
                      dict(live, priority=False, eligible=None),
                      self.question('tower-mana', opponent=target, colorless_only=False, palette=[])):
                with self.subTest(q=q):
                    r = routes.discover(q)
                    self.assertEqual((r['complete'], r['count'], r['gaps']), (True, 0, []))
            positive = routes.discover(live)
            self.assertEqual((positive['status'], positive['complete'], positive['count']),
                             ('WITNESSED', False, None))
            self.assertEqual(len(positive['routes']), 1)
            self.assertEqual([g[0] for g in positive['gaps']], ['B'])
            self.assertEqual(routes.detail(live, positive, positive['id'], 0)['witness']['status'],
                             'SATISFIED')
            with self.assertRaises(ValueError):
                routes.discover(dict(dead, eligible=False, palette=['C']))

    def test_unknown_payment_and_population_controls(self):
        for field in ('priority', 'eligible'):
            q = self.question('snow-wastes-mana', **{field: None})
            self.assertEqual(routes.discover(q)['status'], 'UNKNOWN')
        plain = routes.discover(self.question('coffers-mana', colorless_only=False))
        self.assertEqual(plain['status'], 'UNKNOWN')
        # Unknown output is relevant only after the required payment is possible.
        for amount, uses, status in ((1, [], 'REFUSED'), (2, ['spend'], 'REFUSED'),
                                     (2, ['fund'], 'UNRESOLVED')):
            path = lands.utility_path(['produce:plain'], funding='coffers-mana',
                                      pool=[dict(id='seed', kind='C', amount=amount, uses=uses)])
            self.assertEqual(path['witness']['status'], status)
            self.assertEqual(path['witness']['state']['spent'], 0)
