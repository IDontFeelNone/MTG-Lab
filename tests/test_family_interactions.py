"""Original fictional interaction baselines, sealed before successor evaluation."""
from copy import deepcopy
from itertools import combinations
from math import comb
import unittest

from card_intelligence.families import domain, graph, reports
from card_intelligence.state_mana.model import Invalid
from card_intelligence.transitions import search


def kiln():
    """One R seed per firing. The fired ember is returned at a new generation."""
    return dict(
        version='mechanical-transitions-v1', actor='A', passes='both',
        state=dict(objects=[
            dict(id='hearth', zone='battlefield', controller='A', tapped=False),
            dict(id='ember', zone='battlefield', controller='A', tapped=False),
            dict(id='prism', zone='hand', owner='A', mana_cost=['{C}', '{G}'] * 3),
        ]),
        pool=[
            dict(id='north', kind='U', amount=1, uses=['open', 'sail']),
            dict(id='south', kind='U', amount=1, uses=['open', 'sink']),
            dict(id='fuel', kind='R', amount=3, uses=['forge']),
        ],
        actions=[
            dict(id='open', kind='activate', object='hearth', cost=['{1}']),
            dict(id='forge', kind='activate', object='hearth', speed='main',
                 requires=['open'], limit=3, cost=['{R}'],
                 extra=[dict(op='sacrifice', objects=['ember'])]),
            dict(id='nexus', kind='cast', object='prism'),
            *(dict(id=k, kind='activate', object='ember', link='newborn',
                   after=['nexus'], cost=['{U}']) for k in ('sail', 'sink'))
        ],
        listeners=[
            dict(id='rebirth', on='sacrifice', object='ember', observe='after',
                 effects=[{'op': 'move', 'object': 'ember', 'from': 'graveyard',
                           'to': 'battlefield', 'controller': 'A', 'tapped': False,
                           'link': 'newborn'}, dict(op='mana', amount=1, kind='C')]),
            dict(id='temper', on='mana', kind='C', action='rebirth',
                 effects=[dict(op='mana', amount=1, kind='G')]),
        ],
        objective=dict(required=['sail'], depth=10, budget=1000, rank=['steps'])
    )


def oscillator(life=5):
    return dict(
        version='mechanical-transitions-v1', actor='A', passes='both', life=life,
        state=dict(objects=[
            dict(id=name, zone='battlefield', controller='A', tapped=False)
            for name in ('coil', 'switch')]),
        pool=[],
        actions=[
            dict(id='start', kind='activate', object='coil',
                 extra=[dict(op='tap', objects=['coil'])]),
            dict(id='cut', kind='activate', object='coil', respond_to='drain',
                 cost=['{U}'] * 3, extra=[dict(op='sacrifice', objects=['switch'])]),
        ],
        listeners=[
            dict(id='pulse', on='tap', object='coil', watch='switch',
                 effects=[dict(op='mana', amount=1, kind='U'), dict(op='untap', object='coil')]),
            dict(id='drain', on='untap', object='coil', watch='switch',
                 effects=[dict(op='tap', object='coil'), dict(op='life', delta=-1)]),
        ],
        objective=dict(required=['cut'], terminal=False, depth=10, budget=1000, rank=['steps'])
    )


def pendulum():
    return dict(
        version='mechanical-transitions-v1', actor='A', passes='both',
        state=dict(objects=[dict(id='dial', zone='battlefield', controller='A', tapped=False)]),
        pool=[],
        actions=[dict(id='wind', kind='activate', object='dial', stack=True)],
        listeners=[dict(id='swing', on='resolve', optional=True, effects=[])],
        objective=dict(required=['wind'], depth=10, budget=500, rank=['actions'])
    )


def request(root, horizon, **kwargs):
    return dict(version='mechanical-families-v1', root=root, horizon=horizon, **kwargs)


class Kiln(unittest.TestCase):
    def test_first_hit_and_horizon_controls(self):
        # One opening, three (forge, rebirth, temper) cycles, cast, resolution, exit.
        q = kiln()
        self.assertEqual(search.compute(q)['status'], 'INFEASIBLE')
        with self.assertRaises(Invalid):
            search.compute(dict(q, objective=dict(q['objective'], depth=13)))
        for label in ('sail', 'sink', 'both', 'short', 'stale', 'low', 'protected',
                      'reserved', 'uncertain', 'two_choices', 'commit', 'prefix'):
            with self.subTest(label=label):
                root = kiln()
                goal = root['objective']
                if label == 'sink':
                    goal.update(required=['sink'])
                if label == 'both':
                    goal.update(required=['sail', 'sink'])
                if label == 'stale':
                    root['actions'][3].pop('link')
                if label == 'low':
                    root['pool'][2]['amount'] = 2
                if label == 'protected':
                    goal['protect'] = ['ember']
                if label == 'reserved':
                    goal['reserve'] = {'north': 1}
                if label == 'uncertain':
                    root['passes'] = 'unknown'
                if label == 'two_choices':
                    for lot in root['pool'][:2]:
                        lot['uses'] = []
                if label == 'commit':
                    goal.update(required=['forge'], settled=False)
                if label == 'prefix':
                    goal.update(required=[], times={'forge': 3})
                depth = {'both': 14, 'short': 12, 'commit': 2, 'prefix': 10}.get(label, 13)
                expected = {'sail': 1, 'sink': 1, 'uncertain': None, 'two_choices': 2,
                            'commit': 2, 'prefix': 2}.get(label, 0)
                before = deepcopy(root)
                result = graph.compute(request(root, depth))
                self.assertEqual(root, before)
                self.assertEqual(result['complete'], expected is not None)
                self.assertEqual(result['count'], expected)
                if expected is None:
                    self.assertEqual(result['status'], 'UNRESOLVED')
                elif expected:
                    self.assertEqual(result['status'], 'FEASIBLE')
                    self.assertEqual(result['depths'], {str(depth): expected})
                    self.assertEqual(result['best_count'], expected)
                else:
                    self.assertEqual(result['status'], 'INFEASIBLE')

    def test_causal_sequence_and_returned_entity(self):
        q = request(kiln(), 13)
        w, = reports.page(q)['witnesses']
        audit = reports.verify(q, w)
        self.assertTrue(audit['verified'])
        self.assertEqual(w['order'], ['open', 'forge', 'forge', 'forge', 'nexus', 'sail'])
        self.assertEqual(w['decisions'][0]['payment'][0]['lot'], 'south')
        self.assertEqual(w['decisions'][-1]['payment'][0]['lot'], 'north')
        self.assertEqual(w['final']['spent'], 11)
        self.assertFalse(any(lot['amount'] for lot in w['final']['pool']))
        self.assertEqual(w['final']['generations'], dict(hearth=0, ember=6, prism=2))
        self.assertEqual(w['final']['links']['newborn'], dict(object='ember', generation=6))
        for i in range(3):
            forge, rebirth, temper = audit['trace'][1+3*i:4+3*i]
            sacrifices = [e for e in forge['events'] if e['type'] == 'sacrifice']
            self.assertEqual([e['prior_generation'] for e in sacrifices], [2*i])
            for edge, kind in ((rebirth, 'C'), (temper, 'G')):
                self.assertEqual([e['kind'] for e in edge['events'] if e['type'] == 'mana'], [kind])
        repeats = [r for r in audit['repetitions'] if (r['earlier'], r['now']) == (4, 7)]
        self.assertTrue(repeats)
        repeat = repeats[0]
        self.assertIn('ember', repeat['generations'])
        self.assertFalse(repeat['same_boundary'])
        self.assertTrue(repeat['gain'] and repeat['depletion'])
        self.assertEqual([repeat['delta'][k] for k in 'RCG'], [-1, 1, 1])

    def test_opening_payment_survives_pending_and_settled_prefixes(self):
        # Continuing a staged sacrifice may neither recover its fuel nor spend its future award.
        root = kiln()
        root['objective'].update(required=[], times={'forge': 3})
        plans = search.compute(root)['plans']
        self.assertEqual(len(plans), 2)
        for plan in plans:
            paid = plan['decisions'][0]['payment'][0]['lot']
            for n in (2, 3, 10):
                for dest in ('sail', 'sink'):
                    with self.subTest(paid=paid, through=n, destination=dest):
                        prefix = dict(plan=plan, expected_id=plan['id'], through=n)
                        q = request(root, 13, prefix=prefix, stages=[dict(required=[dest])])
                        expected = int((paid == 'south') == (dest == 'sail'))
                        r = graph.compute(q)
                        self.assertTrue(r['complete'])
                        self.assertEqual(r['count'], expected)
                        if expected:
                            w, _ = domain.reconstruct(domain.Question(q), graph.select(r, 0))
                            self.assertEqual(w['decisions'][:n], plan['decisions'][:n])
                            if n == 2:
                                self.assertTrue(reports.verify(q, w)['verified'])

    def test_competing_pending_futures(self):
        root = kiln()
        root['objective'].update(required=['forge'], settled=False)
        r = reports.compare(request(root, 2), ['sail', 'sink'], 14)
        self.assertTrue(r['complete'])
        self.assertEqual(r['prefix_count'], 2)
        self.assertIs(r['jointly'], False)
        self.assertIs(r['all_separately'], False)
        self.assertEqual(r['differences'][0]['first_difference'], 1)
        for row in r['prefixes']:
            paid = row['path'][0]['payment'][0]['lot']
            expected = {'south': 'sail', 'north': 'sink'}[paid]
            self.assertEqual(row['possible'], [expected])
            self.assertEqual(row['joint']['status'], 'INFEASIBLE')
            route = row['separate'][expected]
            self.assertEqual(len(route['suffix']), 11)
            self.assertEqual(route['suffix'][0]['resolve'], row['path'][1]['listeners'][0])
            self.assertEqual(route['count'], 1)
            self.assertIn('nexus', route['mandatory'])

    def test_new_occurrence_and_interval_protection(self):
        root = kiln()
        root['objective'].update(required=['forge'], settled=False)
        # Require a new sacrifice strictly after the opening sacrifice. The first
        # rebirth and temper must resolve before the next main-speed activation.
        plan = next(p for p in search.compute(root)['plans']
                    if p['decisions'][0]['payment'][0]['lot'] == 'south')
        prefix = dict(plan=plan, expected_id=plan['id'], through=2)
        stage = dict(required=['forge'], settled=False, fresh_event='sacrifice')
        for protected, depth, count in (([], 4, 0), ([], 5, 1), (['ember'], 5, 0)):
            with self.subTest(protected=protected, depth=depth):
                q = request(root, depth, prefix=prefix, stages=[dict(stage, protect=protected)])
                r = graph.compute(q)
                self.assertTrue(r['complete'])
                self.assertEqual(r['count'], count)


class PendingCast(unittest.TestCase):
    def test_control_transfer_and_stale_response(self):
        # Claim locks a generation-zero target. Returning the same entity under
        # the same controller during the response window breaks that lock.
        q = dict(version='mechanical-transitions-v1', actor='A', passes='both',
                 state=dict(objects=[
                     dict(id='seal', zone='hand', owner='A', mana_cost=['{U}']),
                     dict(id='bridge', zone='battlefield', controller='B', tapped=False),
                     dict(id='gate', zone='battlefield', controller='A', tapped=False)]),
                 pool=[dict(id='supply', kind='U', amount=2, uses=[])],
                 actions=[
                     dict(id='claim', kind='cast', object='seal',
                          targets=[dict(object='bridge', zone='battlefield', where=[])],
                          effects=[dict(op='control', object='bridge', controller='A')]),
                     dict(id='returning', kind='activate', object='gate', respond_to='claim',
                          effects=[{'op': 'move', 'object': 'bridge', 'from': 'battlefield',
                                    'to': 'graveyard'},
                                   {'op': 'move', 'object': 'bridge', 'from': 'graveyard',
                                    'to': 'battlefield', 'controller': 'B', 'tapped': False}]),
                     dict(id='cross', kind='activate', object='bridge', cost=['{U}'])],
                 objective=dict(required=['claim', 'returning'], settled=False, depth=2, budget=60))
        plan, = search.compute(q)['plans']
        self.assertEqual(plan['final']['generations']['bridge'], 2)
        for through in (1, 2):
            with self.subTest(through=through):
                prefix = dict(plan=plan, expected_id=plan['id'], through=through)
                request_ = request(q, 5, prefix=prefix, stages=[
                    dict(fresh_resolution='claim'), dict(fresh_action='cross')])
                r = graph.compute(request_)
                self.assertTrue(r['complete'])
                self.assertEqual(r['count'], int(through == 1))
                self.assertGreater(r['obstacles']['STALE_TARGET'], 0)
                if through == 1:
                    w, _ = domain.reconstruct(domain.Question(request_), graph.select(r, 0))
                    self.assertEqual(w['order'], ['claim', 'cross'])
                    self.assertEqual(w['reached'], [2, 3])
                    self.assertEqual(w['final']['spent'], 2)
                    self.assertEqual(w['final']['objects'][1]['controller'], 'A')


class Oscillator(unittest.TestCase):
    def test_finite_feedback_and_exit_payments(self):
        # After n pulses, the exit payment chooses any three U lots. Even when
        # cut succeeds, the nth life loss must resolve. Require survival.
        root = oscillator(7)
        self.assertEqual(len(search.compute(root)['plans']), 5)
        for life in range(3, 8):
            with self.subTest(life=life):
                expected = {str(2*n + 2): comb(n, 3) for n in range(3, life)}
                q = request(oscillator(life), 14)
                for mode in (False, True):
                    r = graph.compute(q, optimize=mode)
                    self.assertTrue(r['complete'])
                    self.assertEqual(r['depths'], expected)
                    self.assertEqual(r['count'], sum(expected.values()))
                    if expected:
                        self.assertEqual(r['best_count'], 1)
                        self.assertEqual(r['best_score'], [8])

    def test_every_distinct_pulse_history(self):
        q = request(oscillator(7), 14)
        expected = {(n, paid) for n in range(3, 7)
                    for paid in combinations(range(1, n+1), 3)}
        actual = set()
        result = graph.compute(q)
        question = domain.Question(q)
        for index in range(result['count']):
            with self.subTest(index=index):
                w, _ = domain.reconstruct(question, graph.select(result, index))
                n = (len(w['decisions']) - 2) // 2
                self.assertEqual(w['order'], ['start', 'cut'])
                self.assertEqual(w['final']['life'], 7 - n)
                self.assertEqual(w['final']['generations']['switch'], 1)
                self.assertFalse(w['final']['stack'])
                # Every pulse at step 2*i leaves a distinct dynamic lot.
                assignments = w['decisions'][-2]['payment']
                paid = tuple(sorted(int(x['lot'].split(':')[1]) // 2 for x in assignments))
                actual.add((n, paid))
        self.assertEqual(actual, expected)
        w, = reports.page(q, best=True)['witnesses']
        audit = reports.verify(q, w)
        self.assertTrue(audit['verified'])
        self.assertEqual(w['final']['life'], 4)
        self.assertEqual(w['decisions'][-2]['action'], 'cut')
        self.assertEqual(w['decisions'][-1]['resolve'].split(':')[-1], 'drain')
        self.assertTrue(any(r['next'] == 'cut' and r['delta']['U'] == 1
                            for r in audit['repetitions']))

    def test_equivalent_pending_recurrences_have_distinct_finite_exits(self):
        # One activation, one required resolution, then choose at each
        # resolution whether to continue. Every exit has the same action cost.
        q = request(pendulum(), 16)
        self.assertEqual(len(search.compute(q['root'])['plans']), 9)
        r = graph.compute(q)
        self.assertTrue(r['complete'])
        self.assertEqual(r['count'], 15)
        self.assertEqual(r['depths'], {str(k): 1 for k in range(2, 17)})
        self.assertEqual((r['best_count'], r['best_score']), (15, [1]))
        choices = [graph.select(r, i, best=True) for i in range(15)]
        self.assertEqual(sorted(map(len, choices)), list(range(2, 17)))
        w, _ = domain.reconstruct(domain.Question(q), max(choices, key=len))
        audit = reports.verify(q, w)
        self.assertTrue(audit['verified'])
        self.assertFalse(audit['infinite_claim'])
        self.assertTrue(any(r['same_boundary'] for r in audit['repetitions']))
        self.assertFalse(w['final']['stack'])
        self.assertEqual(w['final']['resolved'], ['wind', 'swing'])
