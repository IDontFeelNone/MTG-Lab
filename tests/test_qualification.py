"""Bounded mechanical integration with independently calculated outcomes."""
import copy
import json
from pathlib import Path
import unittest

from card_rules_pilot import contract
from card_intelligence.mana_qualification import reports
from card_intelligence.state_mana import reports as original
from test_state_mana_held_out import request_for

FIX = Path(__file__).parent / 'fixtures'


def example():
    return contract.read_json(FIX / 'mana_qualification_v1/example.json')


def constant(n):
    return dict(op='constant', value=n)


def question(q):
    d = dict(version='mana-qualification-v1', choices={}, policies={}, cost='{T}',
             outputs=[dict(id='x', kind='G', quantity=q)])
    return dict(definition=d, state=dict(objects=[]), bindings={}, variables={}, premises=None)


def branch(result):
    item, = result['evaluation']['alternatives']
    return item


class Qualification(unittest.TestCase):
    def test_simultaneous(self):
        request = example()
        frozen = contract.canonical(request)
        result = reports.evaluate(request)
        row = branch(result)
        # W and U include three shared occurrences. Six unique positions reach
        # the threshold. The conditional and fixed C components sum to 6+3+1.
        self.assertEqual(row['totals'], dict(W=5, U=4, C=10))
        self.assertEqual([c['quantity'] for c in row['components']], [5, 4, 9, 1])
        self.assertEqual(row['projections']['either']['a']['value'], 6)
        self.assertEqual(len(result['inventory']['a']), 10)
        self.assertEqual(len({v['occurrence_id'] for v in result['inventory']['a']}), 10)
        self.assertEqual(len({v['family'] for v in result['inventory']['a']}), 9)
        self.assertEqual(result['authority']['legal_devotion'], 'NOT_ESTABLISHED')
        self.assertEqual(contract.canonical(request), frozen)
        self.assertEqual(reports.replay(request, result, expected_id=result['report_id']), result)
        for change in (dict(zone='exile'), dict(controller='other')):
            changed = example()
            changed['state']['objects'][0].update(change)
            changed['variables'].clear()
            self.assertEqual(branch(reports.evaluate(changed))['totals'], dict(W=0, U=0, C=1))
        self.assertEqual(row['totals'], dict(W=5, U=4, C=10))

    def test_variables(self):
        request = example()
        for variables, status, count in (({}, 'UNRESOLVED', None), ({'X':0}, 'EVALUATED', 7),
                                          ({'X':12}, 'EVALUATED', 19)):
            report = reports.evaluate(dict(request, variables=variables))
            self.assertEqual(report['status'], status)
            self.assertEqual(branch(report)['totals'], dict(W=5, U=4, C=count))
        for variables in ({'X':False}, {'X':-1}, {'Z':1_000_001}, {'XX':1}, {'X':None}):
            with self.assertRaises(ValueError):
                reports.evaluate(dict(request, variables=variables))

    def test_sources(self):
        text = '{T}: Add {G}{U}{G}{C}.'
        req = dict(state=dict(objects=[]), synthetic=dict(text=text, index=0, scope_assumption=None),
                   variables={}, bindings={}, premises=None)
        report = reports.evaluate(req)
        self.assertEqual(report['reading']['predecessor']['status'], 'NO_DEFINITION')
        self.assertEqual(branch(report)['totals'], dict(G=2, U=1, C=1))
        self.assertEqual(reports.replay(req, report, expected_id=report['report_id']), report)
        req['synthetic']['text'] = text.replace('{G}', '{W}')
        with self.assertRaises(ValueError):
            reports.replay(req, report, expected_id=report['report_id'])
        req['synthetic']['text'] = text+' Unknown constraint.'
        self.assertEqual(reports.evaluate(req)['status'], 'NO_DEFINITION')
        req['synthetic']['text'] = ('{T}: Choose a color. Add one mana of that color for each '
                                    'symbol of that color in mana costs of permanents you control.')
        req['state']['objects'].append(dict(id='a', zone='battlefield', controller='you',
                                             mana_cost=['{W/U}', '{U}', '{U/P}']))
        req['bindings'] = {'tone':'U'}
        result = reports.evaluate(req)
        old = result['reading']['predecessor']['evaluation']['alternatives']
        self.assertTrue(all(r['quantity'] is None for r in old))
        self.assertEqual(branch(result)['totals'], {'U':3})
        self.assertFalse(result['authority']['payment'])

    def test_historical(self):
        data = json.loads((FIX / 'state_mana_v1/held_out.json').read_bytes())
        for case in data['cases']:
            req = request_for(data, case)
            with self.subTest(case=case['why']):
                if case.get('blocked') in ('UNSUPPORTED_OPERATION','UNEXPECTED_OR_MISSING_FIELDS'):
                    with self.assertRaisesRegex(ValueError, case['blocked']):
                        reports.evaluate(req)
                else:
                    old = original.evaluate(req)
                    self.assertEqual(reports.replay(req, old, expected_id=old['report_id']), old)
                    self.assertEqual(old['implementation_id'], data['freeze']['implementation'])

    def test_replay(self):
        req = example()
        report = reports.evaluate(req)
        for path, value in [
                (('authority','gameplay'), True), (('authority','semantic_acceptance'), True),
                (('dependencies','context_id'), report['definition_id']),
                (('inventory','a',0,'position'), 3), (('inventory','a',1,'occurrence_id'), 'fake'),
                (('policy_ids','either'), report['policy_ids']['white']),
                (('predecessor_id',), report['implementation_id']),
                (('evaluation','alternatives',0,'totals','U'), 3)]:
            with self.subTest(path=path):
                changed = copy.deepcopy(report)
                part = changed
                for key in path[:-1]:
                    part = part[key]
                part[path[-1]] = value
                fake = contract.seal(reports.VERSION, changed, 'report_id')
                with self.assertRaises(ValueError):
                    reports.replay(req, fake, expected_id=fake['report_id'])
        for path, value in [(('variables','X'), 4), (('state','objects',0,'id'), 'replacement'),
                            (('definition','policies','either','measure'), 'matching_colors'),
                            (('definition','outputs',0,'kind'), 'R')]:
            other = example()
            part = other
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = value
            with self.assertRaises(ValueError):
                reports.replay(other, report, expected_id=report['report_id'])
        for key in ('bindings','premises','state','definition'):
            other = example()
            del other[key]
            with self.assertRaises(ValueError):
                reports.evaluate(other)

    def test_local_qualification(self):
        test = dict(op='compare', left=dict(op='mana_value'), test='ge', right=constant(4))
        q = dict(op='objects', where=[], having=dict(op='all', terms=[
            {'field':'subtypes','in':['Gale','Wing']}, dict(op='not', term=test)]))
        req = question(q)
        req['state']['objects'] = [dict(id='a', subtypes=['Wing'], mana_value=2),
                                   dict(id='b', subtypes=['Wing'], mana_value=4),
                                   dict(id='c', subtypes=[])]
        self.assertEqual(branch(reports.evaluate(req))['totals'], {'G':1})
        for gap in ('UNKNOWN','UNAVAILABLE','CONTRADICTORY','UNSUPPORTED'):
            req['state']['objects'][0]['mana_value'] = dict(status=gap)
            row = branch(reports.evaluate(req))
            self.assertIsNone(row['totals']['G'])
            trace = row['components'][0]['trace']['having']['a']
            self.assertEqual(trace['terms'][1]['term']['left']['reason'], gap)
        req['state']['objects'][0]['subtypes'] = []
        self.assertEqual(branch(reports.evaluate(req))['totals'], {'G':0})

    def test_unselected(self):
        test = {'op':'selected', 'choice':'hue', 'in':['R']}
        q = dict(op='if', condition=test, then=constant(1), otherwise=dict(op='variable', name='Y'))
        req = question(q)
        req['definition']['choices'] = dict(hue=['G','R'])
        req['bindings'] = dict(hue='R')
        self.assertEqual(branch(reports.evaluate(req))['totals'], {'G':1})
        req['bindings'].clear()
        variants = reports.evaluate(req)
        self.assertEqual(variants['status'], 'CHOICE_REQUIRED')
        self.assertEqual([r['resolved'] for r in variants['evaluation']['alternatives']], [True,False])
        req['bindings'] = dict(hue='R')
        for invalid in (dict(op='median'), dict(op='mana_value'), dict(op='constant', value=True),
                        dict(op='symbols', where=[], policy='nonexistent'), dict(op='cost', policy='p'),
                        dict(op='by_color', choice='hue', cases={'R':constant(1)})):
            q['otherwise'] = invalid
            with self.assertRaises(ValueError):
                reports.evaluate(req)
        q['otherwise'] = q
        with self.assertRaises(ValueError):
            reports.evaluate(req)

    def test_limits(self):
        deep = constant(0)
        for _ in range(6):
            deep = dict(op='sum', terms=[constant(1), deep])
        wide = constant(0)
        for _ in range(3):
            wide = dict(op='maximum', terms=[wide]*5)
        for bad in (deep, wide, dict(op='sum', terms=[constant(1_000_000), constant(1)]),
                    dict(op='objects', where=[{'field':'types','is':'Creature'}]*9)):
            with self.assertRaises(ValueError):
                reports.evaluate(question(bad))
        unknown = dict(op='variable', name='X')
        with self.assertRaisesRegex(ValueError, 'QUANTITY_LIMIT'):
            reports.evaluate(question(dict(op='sum', terms=[constant(1_000_000), constant(1), unknown])))
        for count, ids in ((2,['x','x']), (9,list('abcdefghi')), (2,['x','y'])):
            req = question(constant(1_000_000))
            req['definition']['outputs'] = [dict(id=i, kind='G', quantity=constant(1_000_000))
                                            for i in ids[:count]]
            with self.assertRaises(ValueError):
                reports.evaluate(req)
        req = question(constant(1))
        req['definition']['choices'] = {k:list('WUBRG') for k in 'abc'}
        with self.assertRaisesRegex(ValueError, 'ALTERNATIVE_LIMIT'):
            reports.evaluate(req)
        for rows in ([dict(id='x')]*2,
                     [dict(id=str(i)) for i in range(65)],
                     [dict(id=str(i), mana_cost=['{W}']*32) for i in range(9)]):
            with self.assertRaises(ValueError):
                reports.evaluate(dict(example(), state=dict(objects=rows)))

    def test_restrictions(self):
        req = example()
        for key, value in [('version','state-mana-v1'),('cost','{C}'),('approved',True),
                           ('policies',{}),('choices',dict(unused=['R']))]:
            with self.assertRaises(ValueError):
                reports.evaluate(dict(req, definition=dict(req['definition'], **{key:value})))
        for value in (dict(op='objects', where=[], having=dict(op='objects', where=[])),
                      dict(op='if', condition=constant(1), then=constant(1), otherwise=constant(1))):
            with self.assertRaises(ValueError):
                reports.evaluate(question(value))
        req['state']['objects'][0]['mana_cost'] = ['{Q}']
        report = reports.evaluate(req)
        self.assertEqual(report['status'], 'UNRESOLVED')
        self.assertEqual(report['dependencies']['symbol_families']['unsupported']['status'],
                         'MISSING_SYMBOL_DEFINITION')
        with self.assertRaises(ValueError):
            reports.evaluate(dict(req, authority=dict(gameplay=True)))

    def test_successor_policy(self):
        # The exact frozen V1 hybrid state becomes determinate only through
        # explicit re-authoring. Its historical definition stays unresolved.
        data = json.loads((FIX / 'state_mana_v1/held_out.json').read_bytes())
        case, = [c for c in data['cases'] if c['state'] == 'hybrid']
        old = request_for(data, case)
        self.assertEqual(reports.evaluate(old)['status'], 'UNRESOLVED')
        proposed = copy.deepcopy(old['definition']['quantity'])
        projection = proposed['terms'][1]['terms'][1]['terms'][1]
        self.assertEqual(projection.pop('symbol'), 'chosen')
        projection['policy'] = 'chosen_once'
        req = question(proposed)
        req['state'] = old['state']
        req['bindings'] = dict(tone='W')
        d = req['definition']
        d['choices'] = dict(tone=['G','W'])
        d['outputs'][0]['kind'] = '$tone'
        d['policies']['chosen_once'] = dict(version='contribution-v1', families=[], exclude=[],
                                             colors=['$tone'], match='any', measure='once')
        # One qualified object times (1 + two W-bearing occurrences).
        self.assertEqual(branch(reports.evaluate(req))['totals'], {'W':3})
        self.assertEqual(reports.evaluate(old)['status'], 'UNRESOLVED')

    def test_nested_dependencies(self):
        condition = dict(op='compare', left=dict(op='variable', name='X'),
                         test='ge', right=constant(2))
        choice = dict(op='by_color', choice='axis', cases=dict(R=constant(3), G=constant(4)))
        req = question(dict(op='if', condition=condition, then=choice, otherwise=constant(0)))
        req['definition']['choices'] = {'axis':['R','G']}
        req['bindings'] = dict(axis='G')
        sample = json.loads((FIX / 'rules_reasoning_v1/payment.json').read_bytes())
        req['premises'] = {k: sample[k] for k in ('characteristics','state')}
        for variables, answer in [({},None), ({'X':1},0), ({'X':2},4)]:
            result = reports.evaluate(dict(req, variables=variables))
            self.assertEqual(branch(result)['totals'], {'G':answer})
            self.assertEqual(result['dependencies']['conditional']['decision'],
                             'PAYMENT_TIMING_EXCEPTION_APPLIES')
            self.assertFalse(result['authority']['gameplay'])
        req['premises']['approved'] = True
        with self.assertRaises(ValueError):
            reports.evaluate(req)

    def test_execution_budgets(self):
        # Each of 25 alternatives visits the same explicit population. The
        # first question overflows the common work meter, the second the trace.
        req = example()
        choices = dict(first=list('WUBRG'), second=list('WUBRG'))
        rows = [dict(id=str(i), owner='other', mana_cost=['{W}']*4) for i in range(64)]
        req['state']['objects'] = rows
        d = req['definition']
        where = [{'field':'owner','not':'p'+str(i)} for i in range(6)]
        where.append({'field':'owner','is':'you'})
        d.update(choices=choices, policies={}, outputs=[
            dict(id='c'+str(i), kind='$first' if i else '$second',
                 quantity=dict(op='objects', where=where)) for i in range(4)])
        with self.assertRaisesRegex(ValueError, 'WORK_LIMIT'):
            reports.evaluate(req)
        d['policies'] = dict(p=dict(version='contribution-v1', families=[], colors=['$second'],
                                    match='any', exclude=[], measure='once'))
        d['outputs'] = [dict(id='only', kind='$first',
                             quantity=dict(op='symbols', where=[], policy='p'))]
        with self.assertRaisesRegex(ValueError, 'TRACE_LIMIT'):
            reports.evaluate(req)
