"""Reference accounting over authored resources and separately pinned historical selectors."""
from copy import deepcopy
from itertools import product
import unittest
from unittest.mock import patch

from card_rules_pilot import contract
from private_research import procedure as p, routes


def base(*steps):
    return dict(sources=[dict(id='a', mana='U'), dict(id='b', mana='C')], utility='b',
                target='z', priority=True, eligible=True, steps=list(steps))


class Transactions(unittest.TestCase):
    def test_commitment_matrix(self):
        for lot, purpose, eligibility in product('ab', ('spend', 'activate'), (True, False, None)):
            q = base('produce:'+lot, purpose+':'+lot)
            q['eligible'] = eligibility
            with self.subTest(q=q):
                initial = deepcopy(q)
                r = p.evaluate(q)
                self.assertEqual(initial, q)
                before, end = r['trace']
                self.assertEqual(before['state']['option'], False if lot == 'b' else eligibility)
                ok = purpose == 'spend' or (lot == 'a' and eligibility is True)
                self.assertEqual(r['state']['spent'], int(ok))
                self.assertEqual(r['status'] == 'SATISFIED', ok)
                if not ok:
                    self.assertEqual(before['state'], r['state'])
                    self.assertEqual((end['before'], end['events']), (end['after'], []))

    def test_separate_priority_and_independent_replay(self):
        q = base('produce:a', 'activate:a', 'pass:A', 'respond:B', 'pass:B', 'resolve')
        r = p.evaluate(q)
        self.assertEqual(r['reason'], 'PASSES_REQUIRED')
        self.assertEqual(len(r['state']['stack']), 1)
        self.assertEqual(r['state']['holder'], 'A')
        self.assertEqual(r['state']['opponent_lots'], [dict(id='z:0', amount=1, kind='C')])
        previous = p.replay(q, r, expected_id=r['id'], through=1)
        self.assertTrue(previous['state']['option'])
        self.assertEqual(previous['state']['lots'], ['a'])
        changed = deepcopy(r)
        changed['state']['stack'].clear()
        forged = contract.seal(p.VERSION, changed, 'id')
        for bad, expected in ((forged, r['id']), (forged, forged['id']), (r, 'stale')):
            with self.assertRaises(ValueError):
                p.replay(q, bad, expected_id=expected)
        with self.assertRaises(ValueError):
            p.replay(dict(q, target='s'), r, expected_id=r['id'])

    def test_unavailable_and_restricted(self):
        q = base('produce:a', 'activate:a')
        q['sources'][0]['uses'] = ['spend']
        r = p.evaluate(q)
        self.assertFalse(r['state']['option'])
        self.assertEqual(r['reason'], 'RESTRICTED_LOT')
        self.assertEqual(r['state']['lots'], ['a'])
        for value, status in ((None, 'UNRESOLVED'), (False, 'REFUSED')):
            self.assertEqual(p.evaluate(dict(q, priority=value))['status'], status)
        q['sources'][0].update(immediate_damage=3)
        end = p.evaluate(dict(q, life=3))
        self.assertEqual(end['reason'], 'CHECKPOINT_STOP')
        self.assertEqual(end['state']['life'], 0)
        with self.assertRaises(ValueError):
            p.evaluate(dict(q, steps=['resolve']*33))
        with self.assertRaises(ValueError):
            p.evaluate(dict(q, legal=True))

    def test_tap_and_response_multiplicity(self):
        for event, opponent, pending in [('replace', 20, 0), ('invalidate', 20, 0), (None, 20, 1)]:
            q = base('produce:a', 'activate:a')
            q['target_on_tap_damage'] = 1
            if event:
                q['steps'].append(event)
            q['steps'].extend(['pass:A', 'pass:B', 'resolve'])
            end = p.evaluate(q)['state']
            self.assertEqual((end['opponent_life'], len(end['stack'])), (opponent, pending))
            self.assertEqual(end['spent'], 1)
            self.assertEqual(end['resolved'], 'TARGET_LOST' if event else 'TAPPED')
            if event == 'replace':
                self.assertEqual(end['generations']['z'], 2)


class Discovery(unittest.TestCase):
    def test_group_identifiers_and_siblings(self):
        q = routes.sample()
        for field in ('release', 'card', 'observation', 'printing', 'face', 'decision', 'subjects'):
            altered = deepcopy(q)
            altered['opposing'][field] = None
            with self.subTest(field=field), self.assertRaises(ValueError):
                routes.discover(altered)
        q['controlled'][1]['subjects'].pop('citadel-color-choice')
        with self.assertRaises(ValueError):
            routes.discover(q)
        with patch.object(routes.scope, 'require', side_effect=ValueError), \
                patch.object(routes.Path, 'open', side_effect=AssertionError), self.assertRaises(ValueError):
            routes.catalog()

    def test_joint_routes_differential(self):
        # One unit from a distinct source. Every mode may meet one of seven replies.
        q = routes.sample()
        for name in ('city-mana', 'tower-mana'):
            q['controlled'].append(next(g for g in routes.catalog().values() if name in g['subjects']))
        q['palette'] = ['U', 'G']
        reference = set()
        for funding, choices, loss in [('city-mana', 'WUBRG', 1), ('tower-mana', 'UG', 0),
                                       ('citadel-colorless', [None], 0),
                                       ('citadel-color-choice', 'WUBRG', 3)]:
            for color, reply in product(choices, 'CWUBRG-'):
                reference.add((funding, color, reply, 20-loss, 20 if reply in 'C-' else 17,
                               int(reply != '-')))
        actual = routes.discover(q)
        self.assertEqual(actual['count'], 91)
        seen = set()
        for item in actual['routes']:
            mode, reply = item['paid_from'], item['response']
            seen.add((mode['subject'], mode['choice'], (reply['choice'] or 'C') if reply else '-',
                      item['actor_life'], item['opposing_life'], item['opposing_mana']))
        self.assertEqual(seen, reference)
        self.assertEqual(len(set(r['witness_id'] for r in actual['routes'])), 91)

    def test_positive_with_missing_palette(self):
        q = routes.sample()
        q['opposing'] = next(g for g in routes.catalog().values() if 'snow-wastes-mana' in g['subjects'])
        q['controlled'].append(next(g for g in routes.catalog().values() if 'tower-mana' in g['subjects']))
        result = routes.discover(q)
        self.assertEqual((result['status'], result['count'], len(result['routes'])), ('WITNESSED', None, 12))
        self.assertIn(['A', 'tower-mana', 'NEED_PALETTE'], result['gaps'])
        q.update(colorless_only=True, palette=['G'])
        limited = routes.discover(q)
        self.assertEqual(limited['count'], 2)
        witness = routes.detail(q, limited, limited['id'], 1)
        self.assertEqual(witness['witness']['state']['opponent_mana'], 1)
        self.assertEqual(routes.discover(dict(q, eligible=False))['count'], 0)


class Funding(unittest.TestCase):
    def test_calculated_lot_and_target_interaction(self):
        from private_research import lands
        swamp = dict(zone='battlefield', controller='A', subtypes=['Swamp'])
        others = [dict(swamp, id='off', zone='hand'), dict(swamp, id='opp', controller='B')]
        plan = dict(steps=['produce:plain', 'activate:plain', 'pass:A', 'pass:B', 'resolve'],
                    funding='coffers-mana', target_subject='citadel-color-choice')
        for count, prior in product((0, 1, 4), (1, 2, 5)):
            q = dict(plan, population_state=dict(objects=others + [
                dict(swamp, id=str(i)) for i in range(count)]),
                pool=[dict(id='before', kind='C', amount=prior, uses=['fund'])])
            with self.subTest(count=count, prior=prior):
                result = lands.utility_path(**q)
                end = result['witness']['state']
                success = prior >= 2 and count >= 1
                self.assertEqual(end['resolved'] == 'TAPPED', success)
                self.assertEqual(end['spent'], (2 if prior >= 2 else 0) + success)
                left = {x['kind']: x['amount'] for x in end['pool']}
                self.assertEqual(left.get('B', 0), max(count - 1, 0) if prior >= 2 else 0)
                self.assertEqual(left['C'], prior-2 if prior >= 2 else prior)
                self.assertEqual((end['opponent_life'], end['stack']), (20, []))
        self.assertEqual(lands.replay('utility_path', q, result, expected_id=result['id']), result)
        restricted = lands.utility_path(**q, uses=['spend'])['witness']
        self.assertEqual(restricted['reason'], 'RESTRICTED_LOT')
        self.assertEqual(restricted['state']['spent'], 2)
        for snapshot in (None, dict(objects=[dict(id='unknown')])):
            missing = lands.utility_path(**dict(q, population_state=snapshot))['witness']
            self.assertEqual((missing['status'], missing['state']['spent']), ('UNRESOLVED', 0))
            self.assertEqual(missing['trace'][0]['events'], [])

    def test_payment_provenance_and_ambiguous_deductions(self):
        q = base('produce:a', 'activate:a')
        q['sources'][0].update(amount=5, price=3)
        q.update(pool=[dict(id=k, amount=2, kind='R', uses=['fund']) for k in 'ij'])
        self.assertEqual(p.evaluate(q)['reason'], 'FUNDING_CHOICE_REQUIRED')
        q['sources'][0]['allocation'] = dict(i=1, j=2)
        r = p.evaluate(q)
        self.assertEqual(r['status'], 'SATISFIED')
        self.assertEqual({lot['id']: lot['amount'] for lot in r['state']['pool']},
                         dict(i=1, j=0, a=4))
        spends = r['trace'][0]['events'][:2]
        self.assertEqual(len({e['simultaneous'] for e in spends}), 1)
        self.assertEqual({e['lot'] for e in spends}, {'i', 'j'})
        q['sources'][0]['allocation'] = dict(a=3)
        self.assertEqual(p.evaluate(q)['reason'], 'FUNDING_SHORTAGE')
