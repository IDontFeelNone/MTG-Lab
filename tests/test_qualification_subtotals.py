"""Public report and replay checks for partial nonnegative quantities."""
import copy
import unittest

from card_rules_pilot import contract
from card_intelligence.mana_qualification import reports
from test_qualification import branch, constant, example, question


X = dict(op='variable', name='X')
Y = dict(op='variable', name='Y')


def calc(op, *terms):
    return dict(op=op, terms=list(terms))


def outputs(*quantities, x=600_000):
    req = question(quantities[0])
    req['variables'] = dict(X=x)
    req['definition']['outputs'] = [
        dict(id=f'part{i}', kind='C', quantity=q) for i, q in enumerate(quantities)]
    return req


def population(*costs):
    req = outputs(dict(op='symbols', where=[], policy='variable'))
    req['definition']['policies']['variable'] = example()['definition']['policies']['variable']
    req['state']['objects'] = [
        dict(id=f'o{i}', mana_cost=['{' + token + '}' for token in cost])
        for i, cost in enumerate(costs)]
    return req


class Subtotals(unittest.TestCase):
    def test_review_examples(self):
        for req in (outputs(calc('sum', X, X, Y)), outputs(calc('sum', X, calc('sum', X, Y))),
                    outputs(X, calc('sum', X, Y)), population('XX', 'Y'), population('XY', 'X')):
            for x, y, expected in [(600_000, None, 'excess'), (500_000, None, None),
                                   (499_999, None, None), (500_000, 0, 1_000_000),
                                   (500_000, 1, 'excess'), (0, None, None), (0, 0, 0)]:
                with self.subTest(shape=req['definition']['outputs'], state=req['state'], x=x, y=y):
                    req['variables'] = dict(X=x) if y is None else dict(X=x, Y=y)
                    if expected == 'excess':
                        with self.assertRaisesRegex(ValueError, '^QUANTITY_LIMIT$'):
                            reports.evaluate(req)
                    else:
                        self.assertEqual(branch(reports.evaluate(req))['totals'], {'C': expected})

    def test_selection(self):
        req = population('X', 'XX', 'XX')
        a, b, c = req['state']['objects']
        a['owner'], b['owner'] = 'you', 'other'
        count = req['definition']['outputs'][0]['quantity']
        count['where'] = [{'field': 'owner', 'is': 'you'}]
        row = branch(reports.evaluate(req))
        trace = row['components'][0]['trace']
        self.assertEqual((trace['qualifying'], trace['lower_bound'], trace['value']),
                         (['o0'], 600_000, None))
        self.assertEqual(list(row['projections']['variable']), ['o0'])
        count.update(op='objects')
        del count['policy']
        req['definition']['policies'].clear()
        req['definition']['outputs'][0]['quantity'] = calc('sum', constant(1_000_000), count)
        with self.assertRaisesRegex(ValueError, '^QUANTITY_LIMIT$'):
            reports.evaluate(req)
        a['owner'] = 'other'
        self.assertIsNone(branch(reports.evaluate(req))['totals']['C'])
        c['owner'] = 'other'
        self.assertEqual(branch(reports.evaluate(req))['totals']['C'], 1_000_000)

    def test_local_and_unknowns(self):
        for cost in ('XY', 'XQ'):
            req = population(cost)
            node = req['definition']['outputs'][0]['quantity']
            local = dict(op='cost', policy='variable')
            node['having'] = dict(op='compare', left=calc('sum', local, X),
                                  test='gt', right=constant(0))
            with self.assertRaisesRegex(ValueError, '^QUANTITY_LIMIT$'):
                reports.evaluate(req)
            node['having']['left'] = local
            req['definition']['outputs'][0]['quantity'] = calc('sum', X, node)
            trace = branch(reports.evaluate(req))['components'][0]['trace']
            self.assertIsNone(trace['value'])
            self.assertEqual(trace['lower_bound'], 600_000)
            self.assertEqual(trace['terms'][1]['qualifying'], [])
            del node['having']
            with self.assertRaisesRegex(ValueError, '^QUANTITY_LIMIT$'):
                reports.evaluate(req)

    def test_choices_and_kinds(self):
        partial = calc('sum', X, Y)
        choice = dict(op='by_color', choice='hue', cases=dict(W=partial, U=constant(0)))
        test = {'op': 'selected', 'choice': 'axis', 'in': ['R']}
        selected = dict(op='if', condition=test, then=choice, otherwise=partial)
        req = outputs(X, selected)
        definition = req['definition']
        definition['choices'] = dict(hue=['W', 'U'], axis=['R', 'G'])
        definition['outputs'][1]['kind'] = '$hue'
        variants = reports.evaluate(req)['evaluation']['alternatives']
        self.assertEqual(len(variants), 4)
        for row in variants:
            hue = row['bindings']['hue']
            other = 0 if row['bindings'] == dict(hue='U', axis='R') else None
            self.assertEqual(row['totals'], {'C': 600_000, hue: other})
        definition['outputs'][1]['kind'] = 'C'
        req['bindings'] = dict(hue='U', axis='R')
        self.assertEqual(branch(reports.evaluate(req))['totals'], {'C': 600_000})
        for bindings in (dict(hue='W', axis='R'), dict(hue='U', axis='G')):
            with self.assertRaisesRegex(ValueError, '^QUANTITY_LIMIT$'):
                reports.evaluate(dict(req, bindings=bindings))
        selected['otherwise'] = calc('sum', X, X)
        self.assertEqual(branch(reports.evaluate(req))['totals'], {'C': 600_000})
        selected['condition'] = dict(op='compare', test='eq', left=Y, right=constant(0))
        del definition['choices']['axis'], req['bindings']['axis']
        self.assertIsNone(branch(reports.evaluate(req))['totals']['C'])
        selected['otherwise'] = dict(op='constant', value=0, lower_bound=0)
        with self.assertRaisesRegex(ValueError, 'UNEXPECTED_OR_MISSING_FIELDS'):
            reports.evaluate(req)

    def test_extrema_and_product(self):
        partial = calc('sum', X, Y)
        for op, terms in [('product', [partial, constant(2)]),
                          ('maximum', [Y, X]), ('minimum', [partial, constant(500_000)])]:
            with self.subTest(op=op), self.assertRaisesRegex(ValueError, '^QUANTITY_LIMIT$'):
                reports.evaluate(outputs(X, calc(op, *terms)))
        for op, terms in [('minimum', [partial, constant(400_000)]),
                          ('minimum', [X, Y]), ('maximum', [Y, constant(400_000)]),
                          ('product', [X, X, Y]), ('product', [partial, X, constant(0)])]:
            with self.subTest(op=op):
                self.assertIsNone(branch(reports.evaluate(outputs(X, calc(op, *terms))))['totals']['C'])
        for op, expected in [('minimum', 0), ('maximum', 600_000), ('product', 0)]:
            req = outputs(calc(op, X, X, constant(0)))
            self.assertEqual(branch(reports.evaluate(req))['totals']['C'], expected)

    def test_trace_replay(self):
        req = population('XY', 'X')
        req['variables'] = dict(X=500_000)
        report = reports.evaluate(req)
        row = branch(report)
        self.assertEqual(row['projections']['variable']['o0']['lower_bound'], 500_000)
        self.assertEqual(row['components'][0]['trace']['lower_bound'], 1_000_000)
        self.assertIsNone(row['totals']['C'])
        self.assertEqual(reports.replay(req, report, expected_id=report['report_id']), report)
        changed = copy.deepcopy(report)
        del branch(changed)['components'][0]['trace']['lower_bound']
        fake = contract.seal(reports.VERSION, changed, 'report_id')
        with self.assertRaisesRegex(ValueError, 'STALE_REPORT'):
            reports.replay(req, fake, expected_id=fake['report_id'])
        req['variables']['X'] += 1
        with self.assertRaisesRegex(ValueError, '^QUANTITY_LIMIT$'):
            reports.replay(req, report, expected_id=report['report_id'])
