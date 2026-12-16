"""Independent bounded examples and exact differential checks for population queries."""
import json
from pathlib import Path
import random
import unittest

from card_intelligence.mana_qualification import evaluation, model, symbols
from card_intelligence.procedures import population
from card_intelligence.state_mana import model as state_model


FIXTURES = Path(__file__).parent / 'fixtures' / 'mana_qualification_v1'
VALUE = dict(op='mana_value')
ONE = dict(op='constant', value=1)
ZERO = dict(op='constant', value=0)
OTHER = dict(op='related', field='id', test='ne')


def zone(name):
    return [{'field': 'zone', 'is': name}]


def definition(*quantities, policies=None):
    return dict(version=population.VERSION, choices={}, cost='{T}', policies=policies or {},
                outputs=[dict(id='q' + str(i), kind='C', quantity=q)
                         for i, q in enumerate(quantities)])


def run(objects, *quantities, variables=None, policies=None):
    result = population.evaluate(definition(*quantities, policies=policies),
                                 dict(objects=objects), {}, variables or {})
    row, = result['alternatives']
    return [c['trace'] for c in row['components']]


def values(objects, *quantities):
    return [trace['value'] for trace in run(objects, *quantities)]


def indicator(condition):
    return dict(op='if', condition=condition, then=ONE, otherwise=ZERO)


def paired(operation, left, right):
    return dict(op='set_size', operation=operation, left=left, right=right)


class MechanicalPopulation(unittest.TestCase):
    def test_frozen_questions(self):
        # The only edit to each hypothesis is the explicit envelope version.
        data = json.loads((FIXTURES / 'held_out.json').read_bytes())
        amounts = dict(union=3, median=5, peer_group=1, positional=21)
        for case in data['unsupported']:
            with self.subTest(case=case['id']):
                d = dict(case['definition'], version=population.VERSION)
                result = population.evaluate(d, case['state'], case['bindings'], case['variables'])
                self.assertEqual(result['status'], 'EVALUATED')
                component, = result['alternatives'][0]['components']
                self.assertEqual(component['quantity'], amounts[case['id']])

    def test_prior_differential(self):
        # Exercise the preserved evaluator directly without reading timing evidence.
        groups = json.loads((FIXTURES / 'held_out.json').read_bytes())['compositions']
        groups.append(json.loads((FIXTURES / 'subtotal_challenge.json').read_bytes()))
        for group in groups:
            for case in group['cases']:
                with self.subTest(case=case['id']):
                    d, state = state_model.own([group['definition'], case['state']])
                    bindings, variables = case['bindings'], case['variables']
                    model.context(state, bindings, variables)
                    features = model.normalize(d, bindings)
                    inventory = symbols.inventory(state)
                    proposed = dict(group['definition'], version=population.VERSION)
                    if case['expected'] == 'QUANTITY_LIMIT':
                        with self.assertRaisesRegex(ValueError, '^QUANTITY_LIMIT$'):
                            population.evaluate(proposed, case['state'], bindings, variables)
                        continue
                    expected = evaluation.compute(d, state, inventory, bindings, variables)
                    actual = population.evaluate(proposed, case['state'], bindings, variables)
                    self.assertEqual(actual['features'], sorted(features))
                    self.assertEqual(actual['extensions'], [])
                    self.assertEqual(actual['inventory'], inventory)
                    self.assertEqual({k: actual[k] for k in expected}, expected)

    def test_set_algebra(self):
        rng = random.Random(2359)
        all_types = dict(op='distinct', field='subtypes', where=[])
        a = dict(all_types, where=zone('battlefield'))
        b = dict(all_types, where=zone('hand'))
        for _ in range(30):
            rows = [dict(id=str(i), zone=rng.choice(['battlefield', 'hand']),
                         subtypes=rng.sample(list('ABCDE'), rng.randrange(6)))
                    for i in range(rng.randrange(10))]
            first = {s for row in rows if row['zone'] == 'battlefield' for s in row['subtypes']}
            second = {s for row in rows if row['zone'] == 'hand' for s in row['subtypes']}
            common = {s for s in first | second if all(s in row['subtypes'] for row in rows)}
            groups = {s for s in first | second if sum(s in row['subtypes'] for row in rows) >= 2}
            queries = [all_types, dict(all_types, op='intersection'),
                       dict(all_types, op='groups', at_least=2), paired('union', a, b),
                       paired('intersection', a, b), paired('difference', a, b),
                       paired('difference', paired('union', a, b), a)]
            expected = [first | second, common, groups, first | second, first & second,
                        first - second, second - first]
            results = run(rows, *queries)
            self.assertEqual([t['members'] for t in results], [sorted(s) for s in expected])
            self.assertEqual([t['value'] for t in results], list(map(len, expected)))
            self.assertEqual(results[2]['groups'], [
                dict(member=s, confirmed=sum(s in row['subtypes'] for row in rows))
                for s in sorted(first | second)])
            self.assertEqual(results, run(rows[::-1], *queries))

    def test_set_gaps(self):
        a = dict(op='distinct', field='controller', where=zone('battlefield'))
        b = dict(a, where=zone('hand'))
        rows = [dict(id='f', zone='battlefield', controller='you'),
                dict(id='g', zone='hand', controller='you'),
                dict(id='h', zone='hand', controller=dict(status='CONTRADICTORY'))]
        traces = run(rows, paired('difference', a, b), paired('intersection', a, b),
                     paired('union', a, b), dict(b, op='intersection'))
        self.assertEqual([(t['value'], t.get('lower_bound')) for t in traces],
                         [(None, None), (None, 1), (None, 1), (None, None)])
        self.assertEqual(traces[0]['right']['projection_gaps'], {'h': 'CONTRADICTORY'})

    def test_relationships(self):
        shared = dict(op='related', field='colors', outer_field='color_identity', test='overlaps')
        greater = dict(op='compare', left=VALUE, test='gt', right=dict(VALUE, up=1))
        peer = dict(op='exists', where=zone('hand'),
                    having=dict(op='all', terms=[OTHER, shared, greater]))
        outer = dict(op='objects', where=zone('battlefield'), having=peer)
        a = dict(id='a', mana_value=3, color_identity=['W'], zone='battlefield')
        b = dict(id='b', mana_value=5, colors=['U', 'W'], zone='hand')
        c = dict(id='c', mana_value=7, color_identity=['U'], zone='battlefield')
        self.assertEqual(values([a, b, c], outer), [1])
        self.assertEqual(values([a, dict(b, zone='library'), c], outer), [0])
        self.assertEqual(values([a, dict(b, colors=[]), c], outer), [0])
        self.assertEqual(values([a, dict(b, colors=dict(status='UNKNOWN')), c], outer), [None])
        self.assertEqual(values([a], dict(outer, having=dict(peer, where=[]))), [0])
        # A decisive inner witness must restore the enclosing object for the next term.
        q = dict(op='aggregate', where=zone('battlefield'), reduce='sum',
                 term=dict(indicator(peer), then=dict(VALUE, up=0)))
        self.assertEqual(values([a, b, c], q), [3])

    def test_quantification(self):
        condition = {'field': 'owner', 'is': 'you'}
        some = dict(op='exists', where=zone('hand'), having=condition)
        queries = [indicator(some), indicator(dict(some, op='forall'))]
        unknown = dict(id='a', zone='hand')
        yes = dict(id='y', zone='hand', owner='you')
        no = dict(id='n', zone='hand', owner='them')
        for rows, expected in [
                ([], [0, 1]), ([unknown], [None, None]), ([unknown, yes], [1, None]),
                ([unknown, no], [None, 0]), ([yes, unknown, no], [1, 0]),
                ([dict(id='a', owner='you')], [None, 1]),
                ([dict(id='a', owner='them')], [0, None])]:
            self.assertEqual(values(rows, *queries), expected)

    def test_nested_scopes(self):
        # Count battlefield objects sharing a subtype with a hand object
        # and an exile object owned by the battlefield object's controller.
        exile = dict(op='exists', where=zone('exile'),
                     having=dict(op='related', field='owner', outer_field='controller',
                                 test='eq', up=2))
        hand = dict(op='exists', where=zone('hand'), having=dict(op='all', terms=[
            dict(op='related', field='subtypes', test='overlaps'), exile]))
        q = dict(op='objects', where=zone('battlefield'), having=hand)
        rows = [dict(id='a', zone='battlefield', controller='you', subtypes=['Mist', 'Sky']),
                dict(id='b', zone='hand', controller='them', subtypes=['Sky']),
                dict(id='c', zone='exile', owner='you')]
        self.assertEqual(values(rows, q), [1])
        exile['having']['up'] = 1
        self.assertEqual(values(rows, q), [0])
        exile['having']['up'] = 3
        with self.assertRaisesRegex(ValueError, 'INVALID_SCOPE'):
            run([], q)

    def test_order_statistics(self):
        median = dict(op='median', field='mana_value', where=[])
        q = [dict(op='aggregate', where=[], reduce=r, term=VALUE)
             for r in ('sum', 'minimum', 'maximum', 'median')]
        self.assertEqual(values([], median, *q), [None, 0, None, None, None])
        rows = [dict(id=str(n), mana_value=n) for n in (5, 3, 2, 6)]
        self.assertEqual(values(rows, median, *q), [3, 16, 2, 6, 3])
        traces = run(rows + [dict(id='missing')], median, *q)
        self.assertEqual([(t['value'], t.get('lower_bound')) for t in traces],
                         [(None, 3), (None, 16), (None, None), (None, 6), (None, 3)])
        rows.append(dict(id='other', mana_value=1_000_000))
        selective = dict(q[0], where=[{'field': 'owner', 'is': 'you'}])
        self.assertEqual(values(rows, selective), [None])
        with self.assertRaisesRegex(ValueError, 'QUANTITY_LIMIT'):
            run(rows, q[0])

    def test_confirmed_subtotals(self):
        # A missing branch value cannot decide a comparison, even at the cap.
        q = dict(op='aggregate', where=[], reduce='sum', term=VALUE)
        test = dict(op='compare', left=q, test='gt', right=ZERO)
        rows = [dict(id='a', mana_value=1_000_000), dict(id='b')]
        self.assertEqual(values(rows, indicator(test)), [None])
        with self.assertRaisesRegex(ValueError, 'QUANTITY_LIMIT'):
            run(rows, q, ONE)
        self.assertEqual(values(rows, dict(op='product', terms=[q, ZERO]), ONE), [None, 1])
        q = dict(op='distinct', where=[], field='colors')
        with self.assertRaisesRegex(ValueError, 'QUANTITY_LIMIT'):
            run([dict(id='a', colors=['G']), dict(id='b')], q, dict(ONE, value=1_000_000))

    def test_weighted_projection(self):
        d = definition(dict(op='symbols', where=[], policy='p'),
                       dict(op='aggregate', reduce='sum', where=[], term=dict(op='cost', policy='p')),
                       policies=dict(p=dict(version='contribution-v1', families=[], colors=['$hue'],
                                            exclude=['numeric_hybrid'], match='any', measure='position')))
        d['choices']['hue'] = ['U', 'W']
        state = dict(objects=[dict(id='a', mana_cost=['{2/U}', '{Q}', '{U}', '{W/U}'])])
        result = population.evaluate(d, state, {}, {})
        for row, expected in zip(result['alternatives'], (4, 7), strict=True):
            self.assertFalse(row['resolved'])
            projection = row['projections']['p']['a']
            self.assertEqual(projection['lower_bound'], expected)
            self.assertEqual(projection['contributions'][1]['reason'], 'UNSUPPORTED_SYMBOL')
            self.assertEqual([c['trace']['lower_bound'] for c in row['components']], [expected]*2)
        self.assertEqual(d['choices']['hue'], ['U', 'W'])
        self.assertEqual(population.validate(d, {})['choices']['hue'], ['W', 'U'])

    def test_bad_dormant_branches(self):
        a = dict(op='distinct', field='subtypes', where=[])
        for malformed in [
                dict(a, field='unknown'), dict(a, op='median'), dict(a, having=OTHER),
                dict(a, op='groups', at_least=True), dict(a, op='groups', at_least=0),
                dict(a, op='groups', at_least=65), dict(a, executed=True), dict(VALUE, up=0),
                paired('union', a, ONE), paired('difference', a, dict(a, field='tapped')),
                dict(op='aggregate', reduce='sum', term=dict(VALUE, up=1), where=[]),
                dict(op='aggregate', reduce='sum', term=dict(VALUE, up=False), where=[]),
                indicator(dict(op='exists', where=[], having=dict(OTHER, up=0))),
                indicator(dict(op='forall', where=[], having=dict(a, field='id')))]:
            with self.subTest(q=malformed), self.assertRaises(ValueError):
                run([], dict(op='if', condition=dict(op='compare', left=ONE, test='eq', right=ONE),
                             then=ONE, otherwise=malformed))

    def test_bounded_rescans(self):
        rows = [dict(id=str(i)) for i in range(64)]
        q = dict(op='objects', where=[])
        for _ in range(2):
            q = dict(op='aggregate', where=[], term=q, reduce='sum')
        with self.assertRaisesRegex(ValueError, 'WORK_LIMIT'):
            run(rows, q)
