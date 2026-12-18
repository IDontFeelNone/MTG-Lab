"""PM-278-002. Use declared priorities and independent payment histories."""
from copy import deepcopy
from itertools import permutations, product
import unittest

from card_intelligence.state_mana.model import Invalid
from card_intelligence.transitions import reports, search


def lot(name, kind, amount=1):
    return dict(id=name, kind=kind, amount=amount, uses=[])


def permanent(name, **facts):
    return dict(id=name, zone='battlefield', controller='A', tapped=False, **facts)


def count(n):
    return dict(op='constant', value=n)


def producer(name, obj, components):
    outputs = [dict(id=k, kind=color, quantity=count(1)) for k, color in components]
    return dict(id=name, kind='produce', object=obj, definition=dict(
        version='mechanical-output-v1', cost='{T}', choices={}, policies={}, outputs=outputs))


def question(red='a'):
    return dict(version='mechanical-transitions-v1', actor='A', passes='both',
                state=dict(objects=[permanent('x')]), pool=[lot(red, 'R'), lot('b', 'U')],
                actions=[dict(id='pay', kind='activate', object='x', cost=['{R}', '{U}']),
                         dict(id='finish', kind='activate', object='x', after=['red', 'blue'],
                              extra=[dict(op='tap', objects=['x'])])],
                listeners=[dict(id='red', on='spend', kind='R', effects=[dict(op='tap', object='x')]),
                           dict(id='blue', on='spend', kind='U', effects=[dict(op='untap', object='x')])],
                objective=dict(required=['finish'], budget=100, depth=4))


def resolutions(plan):
    return [d['resolve'].rsplit(':', 1)[1] for d in plan['decisions'] if 'resolve' in d]


class BoundaryOrder(unittest.TestCase):
    def test_exact_original_and_renamed_replay(self):
        original = None
        for red in ('a', 'z'):
            q = question(red)
            r = reports.evaluate(q)
            self.assertEqual(reports.replay(q, r, expected_id=r['report_id']), r)
            self.assertEqual((r['status'], r['complete'], r['stop']), ('FEASIBLE', True, None))
            plan, = r['plans']
            self.assertEqual(r['best'], [plan['id']])
            self.assertEqual(resolutions(plan), ['red', 'blue'])
            rows = reports.detail(q, plan)['trace']
            self.assertEqual([t['after']['objects'][0]['tapped'] for t in rows],
                             [False, True, False, True])
            paid = {e['id']: e for e in rows[0]['events'] if e['type'] == 'spend'}
            self.assertEqual(len(paid), 2)
            self.assertEqual(len({e['simultaneous'] for e in paid.values()}), 1)
            self.assertEqual([(e['action'], paid[e['cause']]['lot']) for e in rows[0]['detected']],
                             [('red', red), ('blue', 'b')])
            bad = deepcopy(plan)
            bad['decisions'][0]['listeners'].reverse()
            with self.assertRaises(Invalid):
                reports.detail(q, bad)
            if original:
                self.assertNotEqual(original['report_id'], r['report_id'])
                with self.assertRaises(Invalid):
                    reports.detail(q, original['plans'][0])
            original = r

    def test_priority_matrix(self):
        for policy, pool, tokens, listeners, prune in product(
                (None, 'fixed', 'choice', 'unknown'), *([(False, True)] * 4)):
            # Only red then blue leaves the permanent untapped. Choice
            # includes that history and unknown cannot certify either.
            wins = policy == 'choice' or (not listeners and policy != 'unknown')
            expected = ('UNRESOLVED' if policy == 'unknown' else
                        'FEASIBLE' if wins else 'INFEASIBLE')
            for red in ('a', 'z'):
                with self.subTest(policy=policy, pool=pool, tokens=tokens, listeners=listeners,
                                  prune=prune, red=red):
                    q = question(red)
                    if policy:
                        q['order'] = policy
                    for flag, rows in [(pool, q['pool']), (tokens, q['actions'][0]['cost']),
                                       (listeners, q['listeners'])]:
                        if flag:
                            rows.reverse()
                    r = search.compute(q, prune=prune)
                    self.assertEqual((r['status'], r['complete'], r['stop'], len(r['plans']),
                                      len(r['best']), r['cuts']),
                                     (expected, policy != 'unknown', None, int(wins), int(wins), []))
                    if wins:
                        self.assertTrue(search.verify(q, r['plans'][0])['verified'])
                    else:
                        self.assertIn('ORDER_REQUIRED' if policy == 'unknown' else 'ALREADY_TAPPED',
                                      r['obstacles'])

    def test_generated_lots_and_simultaneous_components(self):
        for on, reverse, name, component in product(('spend', 'mana'), (False, True),
                                                    ('alpha', 'zulu'), ('aa', 'zz')):
            q = question()
            pieces = [(component, 'R'), ('mid', 'U')]
            q['pool'] = []
            q['state']['objects'].append(permanent('source'))
            q['actions'].insert(0, producer(name, 'source', pieces[::-1] if reverse else pieces))
            q['objective'].update(depth=5, rank=['steps', 'spent', 'max_remaining'])
            if on == 'mana':
                del q['actions'][1]
                for item in q['listeners']:
                    item['on'] = 'mana'
            with self.subTest(on=on, reverse=reverse, name=name, component=component):
                r = search.compute(q)
                plan, = r['plans']
                self.assertEqual(r['best'], [plan['id']])
                self.assertEqual(plan['score'], [5, 2, 0] if on == 'spend' else [4, 0, -2])
                self.assertEqual(resolutions(plan), ['red', 'blue'])
                origin = search.verify(q, plan)['trace'][int(on == 'spend')]
                self.assertEqual([o['action'] for o in origin['detected']], ['red', 'blue'])
                self.assertEqual(len({e['simultaneous'] for e in origin['events']
                                      if e['type'] == on}), 1)

    def test_concurrent_spends_keep_every_cause(self):
        for labels in permutations('azm'):
            q = question(labels[0])
            q['pool'] = [lot(k, c) for k, c in zip(labels, 'RRU')]
            q['actions'][0]['cost'].append('{R}')
            q['actions'][1]['speed'] = 'main'  # wait for both red occurrences
            q['objective']['depth'] = 5
            for policy, wins in [('fixed', 1), ('choice', 2), ('unknown', 0)]:
                # Two distinguishable red causes. Only the two permutations
                # ending in blue leave the object available for the tap.
                r = search.compute(dict(q, order=policy))
                self.assertEqual(len(r['plans']), wins)
                self.assertEqual(r['complete'], policy != 'unknown')
                for p in r['plans']:
                    self.assertEqual(resolutions(p), ['red', 'red', 'blue'])
                    row = search.verify(dict(q, order=policy), p)['trace'][0]
                    self.assertEqual(len({x['cause'] for x in row['detected']}), 3)
                    self.assertEqual(len({x['id'] for x in row['detected']}), 3)

    def test_generated_and_initial_mana_compete(self):
        for source, seed in [('early', 'z'), ('late', 'a')]:
            q = question()
            q['pool'] = [lot(seed, 'U'), lot('held', 'G', 999999)]
            q['state']['objects'].append(permanent('bank'))
            q['actions'].insert(0, producer(source, 'bank', [('unit', 'R')]))
            for row, n in zip(q['listeners'], (1, 2)):
                row['effects'] = [dict(op='mana', kind='G', amount=n)]
            # Only the smaller award fits. Spend two green before the
            # second one resolves. Releasing both first is excessive.
            q['actions'][2].update(after=['red'], cost=['{G}', '{G}'], respond_to='blue')
            q['objective'].update(depth=5, mana={'G': 1000000})
            for reverse, policy in product((False, True), ('fixed', 'choice', 'unknown')):
                case = deepcopy(q)
                case['order'] = policy
                if reverse:
                    case['listeners'].reverse()
                r = search.compute(case)
                wins = policy == 'choice' or (policy == 'fixed' and not reverse)
                self.assertEqual(bool(r['plans']), wins)
                self.assertFalse(r['best'] or r['complete'] or r['stop'])
                self.assertIn('ORDER_REQUIRED' if policy == 'unknown' else 'QUANTITY_LIMIT',
                              r['obstacles'])
                for p in r['plans']:
                    self.assertEqual(resolutions(p), ['red', 'blue'])
                    trace = search.verify(case, p)['trace']
                    self.assertEqual([sum(lot['amount'] for lot in step['after']['pool']
                                          if lot['kind'] == 'G') for step in trace],
                                     [999999, 999999, 1000000, 999998, 1000000])

    def test_distinct_effects_remain_ordered(self):
        for reverse in (False, True):
            q = question()
            q['pool'] = []
            q['actions'][0].update(cost=[], effects=[dict(op='mana', kind=c, amount=1)
                                                     for c in ('UR' if reverse else 'RU')])
            for item in q['listeners']:
                item['on'] = 'mana'
            r = search.compute(q)
            self.assertEqual(r['status'], 'INFEASIBLE' if reverse else 'FEASIBLE')
            self.assertTrue(r['complete'])
            for p in r['plans']:
                row = search.verify(q, p)['trace'][0]
                self.assertFalse(any('simultaneous' in e for e in row['events']))

    def test_ranking_and_exclusion(self):
        for a, b in permutations('az'):
            q = question()
            q.update(listeners=[], pool=[lot(a, 'R'), lot(b, 'U'), lot('mid', 'G')],
                     state=dict(objects=[permanent(a), permanent(b)]),
                     actions=[dict(id=i, object=o, kind='activate', cost=[price])
                              for i, o, price in [(a, a, '{1}'), (b, b, '{1}'), ('other', a, '{3}')]],
                     objective=dict(required=[], events=['spend'], depth=2, budget=30,
                                    rank=['spent', 'max_remaining']))
            r = search.compute(q)
            self.assertEqual((len(r['plans']), len(r['best'])), (7, 6))
            for p in r['plans']:
                self.assertEqual(p['id'] in r['best'], p['score'] == [1, -2])
                self.assertTrue(search.verify(q, p)['verified'])
            for action in q['actions']:
                action['cost'] = ['{W}'] if action['id'] == a else ['{R}']
            q['objective']['required'] = [a]
            cut = search.compute(q)
            self.assertTrue(search.verify_cut(q, cut['cuts'][0]))
            self.assertEqual(cut['status'], search.compute(q, prune=False)['status'])

    def test_work_and_budget(self):
        work = set()
        for labels in permutations('azm'):
            q = question()
            q.update(listeners=[], pool=[lot(k, 'C', n) for k, n in zip(labels, (4, 1, 1))])
            q['actions'] = [dict(id='pay', kind='activate', cost=['{3}'], object='x')]
            q['objective'].update(required=['pay'], depth=1)
            r = search.compute(q)
            self.assertEqual((len(r['plans']), len(r['best'])), (4, 4))
            work.add(r['work'])
            for plan in r['plans']:
                self.assertTrue(search.verify(q, plan)['verified'])
            q['objective']['budget'] = 1
            limited = search.compute(q)
            self.assertEqual((limited['stop'], limited['complete'], limited['best']),
                             ('SEARCH_BUDGET', False, []))
            q['objective']['mana'] = {'G': 1}
            self.assertEqual(search.compute(q)['status'], 'INCOMPLETE')
        self.assertEqual(len(work), 1)

    def test_quantifier_safety_is_not_a_witness_race(self):
        for a, b in permutations('az'):
            objects = [permanent(a, mana_value=1), permanent(b, mana_value=1000000)]
            q = question()
            test = dict(op='compare', left=dict(op='sum', terms=[dict(op='mana_value'), count(1)]),
                        test='eq', right=count(2))
            gate = dict(op='exists', where=[], having=test)
            q.update(listeners=[], state=dict(objects=objects), pool=[],
                     actions=[dict(id='try', kind='activate', object=a, condition=gate)],
                     objective=dict(required=['try'], depth=1, budget=10))
            for op, comparison in [('exists', 'eq'), ('forall', 'ne')]:
                gate['op'], test['test'] = op, comparison
                r = search.compute(q)
                self.assertEqual((r['status'], r['obstacles']), ('REFUSED', {'QUANTITY_LIMIT': 1}))
            gate['op'], test['test'] = 'exists', 'eq'
            gate['where'] = [{'field': 'id', 'is': a}]
            self.assertEqual(search.compute(q)['status'], 'FEASIBLE')
            gate['where'] = []
            q['actions'] = [producer('try', a, [('seed', 'C')])]
            q['actions'][0]['definition']['outputs'][0]['quantity'] = dict(
                op='if', condition=gate, then=count(1), otherwise=count(0))
            self.assertEqual(search.compute(q)['status'], 'REFUSED')
            objects[1].pop('mana_value')
            self.assertEqual(search.compute(q)['status'], 'FEASIBLE')

    def test_nested_trace_charge(self):
        for size in (3, 64):
            count_all = dict(op='objects', where=[], having=dict(
                op='compare', left=dict(op='mana_value'), test='eq', right=count(1)))
            gate = dict(op='exists', where=[], having=dict(op='all', terms=[
                dict(op='compare', left=count_all, test='eq', right=count(size)),
                {'field': 'tapped', 'is': True}]))
            for pos in (0, -1):
                rows = [permanent(f'k{i:02d}', mana_value=1) for i in range(size)]
                rows[pos]['tapped'] = True
                q = question()
                q.update(pool=[], listeners=[], state=dict(objects=rows),
                         actions=[dict(id='go', kind='activate', object=rows[pos]['id'],
                                       condition=gate)],
                         objective=dict(required=['go'], depth=1, budget=3))
                r = search.compute(q)
                if size == 3:
                    self.assertEqual(r['status'], 'FEASIBLE')
                else:
                    self.assertEqual((r['status'], r['obstacles']), ('REFUSED', {'TRACE_LIMIT': 1}))

    def test_optional_per_lot_not_per_assignment(self):
        for first, second in permutations('az'):
            q = question()
            q.update(pool=[lot(first, 'R', 2), lot(second, 'U')],
                     actions=[dict(id='pay', kind='activate', object='x',
                                   cost=['{R}', '{U}', '{1}'])],
                     listeners=[dict(id=second, on='spend', optional=True, effects=[]),
                                dict(id=first, on='spend', kind='R', effects=[])],
                     objective=dict(required=['pay'], settled=False, depth=1, budget=50))
            # 2 optional causes and 1 mandatory. Choice permits
            # 1 + 2*2! + 3! schedules. Unknown permits only the singleton.
            for policy, n in [('fixed', 4), ('choice', 11), ('unknown', 1)]:
                q['order'] = policy
                r = search.compute(q)
                self.assertEqual(len(r['plans']), n)
                self.assertEqual(r['gaps'], {'UNRESOLVED': 3} if policy == 'unknown' else {})
                for plan in r['plans']:
                    row, = search.verify(q, plan)['trace']
                    self.assertEqual(len(row['decision']['payment']), 3)
                    spent = [e for e in row['events'] if e['type'] == 'spend']
                    self.assertCountEqual([(e['lot'], e['amount']) for e in spent],
                                          [(first, 2), (second, 1)])
                    hits = row['detected']
                    self.assertEqual([h['action'] for h in hits], [second, second, first])
                    self.assertCountEqual([e['id'] for e in spent], [h['cause'] for h in hits[:2]])
                    self.assertEqual(hits[-1]['cause'], next(e['id'] for e in spent if e['kind'] == 'R'))

    def test_recurrence_ignores_serials_but_preserves_new_lots(self):
        for key, listener in permutations('az'):
            for change in (False, True):
                q = question()
                effects = [dict(op='mana', kind='C', amount=1)] if change else []
                q.update(actions=[dict(id=key, object='x', kind='activate', stack=True)],
                         listeners=[dict(id=listener, on='resolve', effects=effects)],
                         objective=dict(required=[], events=['spend'], depth=8, budget=100))
                r = search.compute(q)
                self.assertEqual(r['recurrences'],
                                 {'RESOURCE_CHANGING' if change else 'EQUIVALENT_PENDING': 5})
                self.assertTrue(r['complete'])
                self.assertFalse(r['infinite_claim'] or r['cuts'])
