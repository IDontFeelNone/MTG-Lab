"""Independent finite oracles for explicitly hypothetical contribution questions."""
from copy import deepcopy
from itertools import product
from random import Random
import unittest

from card_intelligence.mana_qualification.reports import evaluate


def policy(colors='', **changes):
    return dict(dict(version='contribution-v1', families=[], colors=list(colors),
                     match='any', exclude=[], measure='once'), **changes)


def constant(n):
    return dict(op='constant', value=n)


def symbols(name):
    return dict(op='symbols', where=[], policy=name)


def compare(left, test, value):
    return dict(op='compare', left=left, test=test, right=constant(value))


def question(rows, policies, components, *, choices=None, variables=None, bindings=None):
    outputs = [dict(id=f'unit{i}', kind=kind, quantity=q)
               for i, (kind, q) in enumerate(components)]
    definition = dict(version='mana-qualification-v1', cost='{T}', choices=choices or {},
                      policies=policies, outputs=outputs)
    return dict(state=dict(objects=rows), definition=definition, premises=None,
                variables=variables or {}, bindings=bindings or {})


class QualificationProperties(unittest.TestCase):
    def totals(self, request, status='EVALUATED'):
        report = evaluate(request)
        self.assertEqual(report['status'], status)
        alternative, = report['evaluation']['alternatives']
        return alternative['totals']

    def test_overlap(self):
        # The four disjoint cells encode the oracle before token generation.
        cells = (('{W}', '{W/P}', '{2/W}'), ('{U}', '{U/B}'),
                 ('{W/U}', '{W/U/P}'), ('{X}', '{S}', '{C}', '{7}'))
        policies = dict(white=policy('W'), blue=policy('U'), union=policy('WU'),
                        both=policy('WU', match='all'),
                        projections=policy('WU', measure='matching_colors'))
        outputs = [(kind, symbols(key)) for kind, key in zip('WUBRG', policies)]
        for seed in (9, 17, 45):
            rng = Random(seed)
            rows = []
            counts = [0] * 4
            for i in range(4):
                tokens = []
                for j, cell in enumerate(cells):
                    count = rng.randrange(1, 4)
                    counts[j] += count
                    tokens.extend(rng.choices(cell, k=count))
                rng.shuffle(tokens)
                rows.append(dict(id=f'object{i}', mana_cost=tokens))
            white, blue, shared, ignored = counts
            expected = dict(W=white + shared, U=blue + shared,
                            B=white + blue + shared, R=shared, G=white + blue + 2*shared)
            for reverse in (False, True):
                with self.subTest(seed=seed, reverse=reverse):
                    if reverse:
                        rows.reverse()
                        for row in rows:
                            row['mana_cost'].reverse()
                    observed = self.totals(question(rows, policies, outputs))
                    self.assertEqual(observed, expected)
                    self.assertEqual(observed['W'] + observed['U'] - observed['B'], shared)

    def test_intersections(self):
        # A complete ownership/control/zone table crossed with 0, 1 or 2 matches.
        rows = [dict(id=f'piece{i}', owner='p' if owned else 'q',
                     controller='p' if controlled else 'q', zone='hand' if away else 'battlefield',
                     mana_cost=['{W/U}']*n + ['{C}'])
                for i, (owned, controlled, away, n) in
                enumerate(product((False, True), (False, True), (False, True), range(3)))]
        where = [{'field':'zone', 'is':'battlefield'}, {'field':'controller', 'is':'p'}]
        for threshold, expected in enumerate((3, 2, 1, 0)):
            having = dict(op='all', terms=[
                dict(op='not', term={'field':'owner', 'is':'p'}),
                compare(dict(op='cost', policy='pair'), 'ge', threshold)])
            output = [('G', dict(op='objects', where=where, having=having))]
            with self.subTest(threshold=threshold):
                self.assertEqual(self.totals(question(rows, {'pair':policy('WU')}, output)),
                                 {'G':expected})

    def test_comparison_table(self):
        # Two X occurrences contribute 2, 4 or 6. A printed numeral contributes
        # nothing under this variable-only policy.
        policies = dict(total=policy(families=['variable'], measure='variable'))
        rows = [dict(id='item', mana_cost=['{X}', '{4}', '{X}'])]
        tests = ('lt', 'le', 'eq', 'ne', 'ge', 'gt')
        outputs = [(kind, dict(op='if', condition=compare(symbols('total'), test, 4),
                               then=constant(7), otherwise=constant(3)))
                   for kind, test in zip('WUBRGC', tests)]
        request = question(rows, policies, outputs)
        initial = deepcopy(request)
        self.assertEqual(self.totals(request, 'UNRESOLVED'), dict.fromkeys('WUBRGC'))
        for x, answers in [(1, [7, 7, 3, 7, 3, 3]), (2, [3, 7, 7, 3, 7, 3]),
                           (3, [3, 3, 3, 7, 7, 7])]:
            with self.subTest(x=x):
                actual = self.totals(dict(request, variables={'X':x}))
                self.assertEqual(actual, dict(zip('WUBRGC', answers)))
        self.assertEqual(request, initial)

    def test_decisive_evidence(self):
        # Missing cost cannot change a known false conjunction or true disjunction.
        for op, owner, expected in [('all', 'q', 0), ('any', 'p', 1),
                                    ('all', 'p', None), ('any', 'q', None)]:
            for reverse in (False, True):
                terms = [{'field':'owner', 'is':'p'}, compare(dict(op='cost', policy='p'), 'gt', 0)]
                if reverse:
                    terms.reverse()
                q = dict(op='objects', where=[], having=dict(op=op, terms=terms))
                rows = [dict(id='h', owner=owner, mana_cost=dict(status='UNAVAILABLE'))]
                with self.subTest(op=op, owner=owner, reverse=reverse):
                    request = question(rows, {'p':policy('G')}, [('U', q)])
                    status = 'UNRESOLVED' if expected is None else 'EVALUATED'
                    self.assertEqual(self.totals(request, status), {'U':expected})

    def test_independent_choices(self):
        # The first two components always share a choice. A third may coincide
        # with them or produce a different color. Colorless remains independent.
        rows = [dict(id='a', mana_cost=['{W/U}', '{W}', '{W/P}', '{C}'])]
        policies = dict(selected=policy(['$first']))
        outputs = [('$first', symbols('selected')), ('$first', constant(2)),
                   ('$second', constant(9)), ('C', constant(1))]
        request = question(rows, policies, outputs, choices=dict(first=['W','U'], second=['W','U']))
        table = {('W','W'):dict(W=14, C=1), ('W','U'):dict(W=5, U=9, C=1),
                 ('U','W'):dict(U=3, W=9, C=1), ('U','U'):dict(U=12, C=1)}
        for supplied in ({}, {'first':'U'}, {'second':'W'}, {'first':'W','second':'U'}):
            with self.subTest(supplied=supplied):
                report = evaluate(dict(request, bindings=supplied))
                expected = {key:totals for key, totals in table.items()
                            if supplied.get('first', key[0]) == key[0]
                            and supplied.get('second', key[1]) == key[1]}
                status = 'EVALUATED' if len(supplied) == 2 else 'CHOICE_REQUIRED'
                self.assertEqual(report['status'], status)
                branches = report['evaluation']['alternatives']
                self.assertEqual(len(branches), len(expected))
                for branch in branches:
                    first, second = (branch['bindings'][key] for key in ('first', 'second'))
                    self.assertEqual(branch['totals'], expected.pop((first, second)))
                    self.assertCountEqual([(c['id'], c['kind'], c['quantity'])
                                           for c in branch['components']],
                                          [('unit0', first, 3 if first == 'W' else 1),
                                           ('unit1', first, 2), ('unit2', second, 9),
                                           ('unit3', 'C', 1)])
                self.assertFalse(expected)

    def test_numeric_components(self):
        policies = dict(numbers=policy(measure='number'),
                        plain=policy(measure='number', exclude=['numeric_hybrid']),
                        occurrences=policy(families=['generic']),
                        colorless=policy(families=['colorless']))
        outputs = [(kind, symbols(name)) for kind, name in zip('WUBC', policies)]
        for n in (0, 1, 13, 99):
            row = dict(id='k', mana_cost=['{' + str(n) + '}', '{2/U}', '{C}', '{0}', '{C}'])
            with self.subTest(n=n):
                self.assertEqual(self.totals(question([row], policies, outputs)),
                                 dict(W=n+2, U=n, B=2, C=2))
