"""Whole-family questions checked by independent enumeration of lots and orders."""
from collections import Counter
from copy import deepcopy
from itertools import combinations, permutations, product
import json
from pathlib import Path
import unittest

from card_intelligence.families import reports
from card_rules_pilot.contract import seal
from private_research import options as o


def fixture(name='gate'):
    p = Path(__file__).parent / 'fixtures' / 'mechanical_families_v1' / (name + '.json')
    return json.loads(p.read_bytes())


OPTIONS = ['sail', 'sink']


def late():
    q = fixture()
    # Exactly eight of nine lots are usable by Sail. Spending any one
    # of those on Open makes the subsequent eight-unit payment impossible.
    q['root']['pool'] = [dict(id=k, amount=1, kind='U',
                              uses=['open'] if k == 'y' else ['open', 'sail'])
                         for k in 'abcdefghy']
    q['root']['actions'][1]['cost'] = ['{8}']
    return q


def orders():
    # Pin costs the award from a. Place a then its queued award, interleaved
    # with any ordered subset of the other five producers. The cast is last.
    for size in range(6):
        for subset in permutations('bcdef', size):
            for a, award in combinations(range(size + 2), 2):
                route = list(subset)
                route.insert(a, 'a')
                route.insert(award, 'award')
                yield route + ['pin']


class Options(unittest.TestCase):
    def test_delayed_weighted_prefixes_and_irreversible_commitments(self):
        counts, histograms = Counter(), {k: Counter() for k in ('e', 'f', ':joint')}
        for path in orders():
            # Untapped producers remain usable. Pin resolution and both
            # future uses fit within ten even from the longest eligible route.
            preserved = set('ef') - set(path)
            if len(preserved) == 2:
                preserved.add(':joint')
            counts[tuple(sorted(preserved))] += 1
            for key in histograms:
                if key not in preserved:
                    used = 'ef' if key == ':joint' else key
                    histograms[key][str(1 + min(path.index(k) for k in used if k in path))] += 1
        self.assertEqual((sum(counts.values()), counts[(':joint', 'e', 'f')]), (5056, 106))
        q = fixture('delayed')
        result = o.compare(q, ['e', 'f'], 10, preferences=['e', 'f', ':joint'], index=0)
        self.assertTrue(result['complete'])
        self.assertEqual(result['prefix_count'], 5056)
        self.assertEqual(result['joint_count'], 106)
        self.assertEqual(result['option_counts'], {'e': 685, 'f': 685})
        self.assertEqual({tuple(g['preserved']): g['histories'] for g in result['classes']}, counts)
        self.assertEqual({k: row['steps'] for k, row in result['irreversible'].items()}, histograms)
        self.assertEqual([row['tied_histories'] for row in result['classes']
                          if row['undominated']], [106])
        self.assertLess(result['metrics']['distinct_hits'], 5056)
        self.assertGreater(result['metrics']['reuse'], 0)
        self.assertEqual(o.verify(q, ['e', 'f'], 10, result['witness']), result['final_states'])
        self.assertIn(':joint', result['witness']['routes'])

    def test_late_witness_under_complete_and_partial_information(self):
        q = late()
        old = reports.compare(q, OPTIONS, 3)
        self.assertTrue(old['truncated'])
        self.assertFalse(any(p['possible'] for p in old['prefixes']))
        for unknown in (False, True):
            if unknown:
                q['root']['actions'][2]['cost'] = ['{X}']
            result = o.compare(q, OPTIONS, 3, index=8, preferences=OPTIONS)
            self.assertEqual(result['examples'], {'sail': 8})
            self.assertEqual(result['prefix_count'], 9)
            self.assertEqual(result['complete'], not unknown)
            self.assertEqual(result['option_counts']['sail'], None if unknown else 1)
            self.assertEqual(result['jointly'], None if unknown else False)
            self.assertEqual(result['irreversible'] is None, unknown)
            self.assertEqual(result['classes'] is None, unknown)
            self.assertEqual(o.verify(q, OPTIONS, 3, result['witness']), result['final_states'])
            self.assertEqual(result['witness']['checkpoint']['decisions'][0]['payment'][0]['lot'], 'y')
            if unknown:
                self.assertIn('UNRESOLVED', result['option_gaps'])
        # Moving the exclusive lot to the front changes the ordinal only.
        q['root']['pool'][-1]['id'] = 'Z'
        q['root']['pool'].reverse()
        q['root']['actions'].reverse()
        self.assertEqual(o.compare(q, OPTIONS, 3)['examples'], {'sail': 0})

    def test_joint_addition_separability_and_ties(self):
        q = fixture()
        for lot in q['root']['pool']:
            lot['uses'] = []
        original = deepcopy(q)
        control = o.add_lot(q, OPTIONS, 3, dict(id='third', amount=1, kind='U', uses=[]),
                            preferences=[':joint'])
        self.assertEqual(q, original)
        self.assertTrue(control['sufficient'])
        before, after = control['before'], control['after']
        self.assertTrue(before['all_separately'])
        self.assertFalse(before['jointly'])
        self.assertEqual(after['joint_count'], 3)
        self.assertEqual(after['classes'][0]['tied_histories'], 3)
        restricted = o.add_lot(q, OPTIONS, 3, dict(id='unused', amount=1,
                                                    kind='U', uses=['sink']))
        self.assertEqual(restricted['after']['joint_count'], 2)
        self.assertFalse(o.add_lot(q, OPTIONS, 2, dict(id='third', amount=1,
                                                       kind='U', uses=[]))['sufficient'])
        with self.assertRaises(ValueError):
            o.add_lot(q, OPTIONS, 3, q['root']['pool'][0])

    def test_independent_payment_oracle(self):
        # All permutations of three roles over three distinct once-only lots,
        # including spending restricted lots that prevent future joint use.
        for pair in product(([], ['open'], ['sail', 'open'], ['open', 'sink']), repeat=2):
            q = fixture()
            pool = q['root']['pool']
            pool.append(dict(id='last', amount=1, kind='U', uses=['sail', 'sink']))
            for lot, uses in zip(pool, pair):
                lot['uses'] = uses
            ways = Counter()
            for first in (0, 1):
                profiles = set()
                for i, j in permutations(set(range(3)) - {first}):
                    if not pool[i]['uses'] or 'sail' in pool[i]['uses']:
                        profiles.add('sail')
                        if not pool[j]['uses'] or 'sink' in pool[j]['uses']:
                            profiles.add(':joint')
                    if not pool[j]['uses'] or 'sink' in pool[j]['uses']:
                        profiles.add('sink')
                ways[tuple(sorted(profiles))] += 1
            with self.subTest(pair=pair):
                result = o.compare(q, OPTIONS, 3, preferences=['sail'])
                self.assertTrue(result['complete'])
                groups = result['classes']
                self.assertEqual({tuple(g['preserved']): g['histories'] for g in groups}, ways)
                for row in groups:
                    keeps = 'sail' in row['preserved']
                    self.assertEqual(row['tied_histories'], sum(n for p, n in ways.items()
                                                                 if ('sail' in p) == keeps))
                    self.assertEqual(row['undominated'], keeps or not any('sail' in p for p in ways))

    def test_interrupted_option_discovery_keeps_positive_proofs(self):
        q = fixture()
        for lot in q['root']['pool']:
            lot.update(uses=[], amount=2)
        q['root']['objective']['budget'] = 1
        r = o.compare(q, OPTIONS, 3, index=0)
        self.assertEqual((r['prefix_stop'], r['option_stop']), ('SEARCH_BUDGET', 'OPTION_BUDGET'))
        self.assertFalse(r['complete'])
        self.assertTrue(r['jointly'])
        self.assertEqual(o.verify(q, OPTIONS, 3, r['witness']), r['final_states'])
        for k in ('joint_count', 'prefix_count', 'classes', 'irreversible', 'prefix_best_score'):
            self.assertIsNone(r[k])

    def test_listener_alternatives_replay_and_incompatible_proofs(self):
        for red in ('a', 'z'):
            q = fixture()
            root = q['root']
            root['actions'][0]['cost'] = []
            root['actions'][1]['cost'] = ['{1}']
            root['pool'] = [dict(id=red, amount=1, kind='R', uses=['sail']),
                            dict(id='b', amount=1, kind='U', uses=['sail'])]
            root['state']['objects'].append(dict(id='mystery'))
            root['listeners'] = [dict(id='observer', on='spend', kind='R', watch='mystery',
                                      effects=[dict(op='mana', kind='C', amount=1)])]
            r = o.compare(q, OPTIONS, 2, index=0)
            self.assertFalse(r['complete'])
            self.assertIn('WATCH_ZONE_MISSING', r['option_obstacles'])
            self.assertEqual(r['witness']['routes']['sail'][0]['payment'][0]['lot'], 'b')
            self.assertEqual(o.replay(q, r, expected_id=r['report_id']), r)
            altered = deepcopy(r)
            altered['witness']['routes']['sail'][0]['payment'][0]['lot'] = red
            with self.assertRaises(ValueError):
                o.verify(q, OPTIONS, 2, altered['witness'])
            forged = seal(o.VERSION, dict(r, authority='EXECUTE'), 'report_id')
            with self.assertRaises(ValueError):
                o.replay(q, forged, expected_id=forged['report_id'])
            root['pool'][1]['amount'] = 0
            with self.assertRaises(ValueError):
                o.replay(q, r, expected_id=r['report_id'])

    def test_staged_goal_ranked_prefix_and_loss(self):
        q = fixture()
        q['root']['objective']['rank'] = ['steps', 'spent']
        q['stages'] = [dict(fresh_action='open')]
        first = o.compare(q, OPTIONS, 3, index=0)
        self.assertEqual(first['lost_at'], {'sail': 1})
        self.assertEqual((first['prefix_best_count'], first['prefix_best_score']), (2, [1, 1]))
        witness = first['witness']['checkpoint']
        continued = dict(q, horizon=2, stages=[dict(fresh_action='sink')],
                         prefix=dict(expected_id=witness['id'], through=1, plan=witness,
                                     source=dict(horizon=1, stages=q['stages'])))
        remaining = o.compare(continued, OPTIONS, 3, index=0)
        self.assertEqual(remaining['prefix_count'], 1)
        self.assertEqual(remaining['option_counts'], {'sail': 0, 'sink': 0})
        self.assertEqual(remaining['witness']['checkpoint']['order'], ['open', 'sink'])
        continued['prefix']['plan']['final']['pool'][0]['amount'] += 1
        with self.assertRaises(ValueError):
            o.compare(continued, OPTIONS, 3)

    def test_settling_and_scope(self):
        q = fixture()
        for action in q['root']['actions'][1:]:
            action['stack'] = True
        self.assertEqual(o.compare(q, OPTIONS, 2)['option_counts'], dict(sail=0, sink=0))
        self.assertEqual(o.compare(q, OPTIONS, 2, settled=False)['option_counts'], dict(sail=1, sink=1))
        self.assertEqual(o.compare(q, OPTIONS, 3)['option_counts'], dict(sail=1, sink=1))
        for fields in (dict(index=2), dict(index=True), dict(settled=1), dict(preferences=[]),
                       dict(preferences=['sail', 'sail']), dict(preferences=['other'])):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                o.compare(q, OPTIONS, 3, **fields)
        for options, horizon in ((['sail', 'sail'], 2), (OPTIONS, 17), (['open'], 3)):
            with self.assertRaises(ValueError):
                o.compare(q, options, horizon)
