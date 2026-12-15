"""Cross-path, arithmetic and replay invariants for the bounded consumer."""
import copy
import json
from pathlib import Path
import unittest

from card_intelligence import candidate_mana_families as prior
from card_intelligence.state_mana import model, reports
from card_intelligence.state_mana.evaluation import compute
from card_rules_pilot import contract

FIXTURES = Path(__file__).parent / 'fixtures'


def example():
    return contract.read_json(FIXTURES / 'state_mana_v1/example.json')


def mechanic(q, **changes):
    return dict(dict(version='state-mana-v1', cost='{T}', output='C', choices=[], quantity=q), **changes)


def constant(n):
    return dict(op='constant', value=n)


def one(q, objects=()):
    return compute(mechanic(q), dict(objects=list(objects)))['alternatives'][0]['quantity']


class Mana(unittest.TestCase):
    def test_families(self):
        for cost, color, noun, ids in [
                ('{T}', 'G', 'creature', ['a', 'b']), ('{T}', 'U', 'artifact', ['a', 'd']),
                ('{T}', 'W', 'enchantment', ['b']), ('{2}, {T}', 'B', 'Swamp', ['c', 'd', 'e'])]:
            req = example()
            text = cost + ': Add {' + color + '} for each ' + noun + ' you control.'
            self.assertIsNone(prior.passage_end(text, 0))
            req['synthetic']['text'] = text
            report = reports.evaluate(req)
            alt, = report['evaluation']['alternatives']
            self.assertEqual((alt['output'], alt['quantity'], alt['trace']['qualifying']),
                             (color, len(ids), ids))
            self.assertEqual(report['reading']['definition']['cost'], cost)
            self.assertFalse(report['authority']['use_output_to_pay_activation'])
            self.assertEqual(report['authority']['net_resources'], 'UNKNOWN')

    def test_alternatives(self):
        req = example()
        report = reports.evaluate(req)
        self.assertEqual(report['status'], 'CHOICE_REQUIRED')
        alts = report['evaluation']['alternatives']
        self.assertEqual([(a['output'], a['quantity']) for a in alts],
                         [('W', 1), ('U', 1), ('B', 0), ('R', 0), ('G', 3)])
        self.assertEqual(alts[-1]['trace']['contributing_positions'],
                         dict(a=[1, 2], b=[2], c=[], d=[], e=[]))
        selected = reports.evaluate(dict(req, choice='G'))
        self.assertEqual(selected['evaluation']['alternatives'], [alts[-1]])
        self.assertFalse(selected['authority']['choice_executed'])
        for bad in ('', 'C', 'green', False, ['G']):
            with self.assertRaisesRegex(model.Invalid, 'INVALID_CHOICE'):
                compute(report['reading']['definition'], req['state'], bad)

    def test_cross_path(self):
        written = example()
        report = reports.evaluate(written)
        definition = copy.deepcopy(report['reading']['definition'])
        definition['quantity']['where'].reverse()
        raw = dict(state=written['state'], choice=None, premises=None, definition=definition)
        structured = reports.evaluate(raw)
        for key in ('evaluation', 'definition_id', 'dependencies'):
            self.assertEqual(structured[key], report[key])
        self.assertNotEqual(structured['report_id'], report['report_id'])
        self.assertEqual(structured['reading']['source']['kind'], 'STRUCTURED_HYPOTHESIS')
        self.assertFalse(structured['authority']['semantic_acceptance'])
        self.assertNotIn('definition', written)
        self.assertEqual(definition['quantity']['where'][0]['field'], 'zone')

    def test_timing(self):
        sample = json.loads((FIXTURES / 'rules_reasoning_v1/payment.json').read_bytes())
        premises = {k: sample[k] for k in ('state', 'characteristics')}
        req = dict(example(), choice='G', premises=premises)
        data = reports.evaluate(req)
        self.assertEqual(data['status'], 'EVALUATED')
        self.assertEqual(data['evaluation']['alternatives'][0]['quantity'], 3)
        ref = data['dependencies']['conditional']
        self.assertEqual(ref['decision'], 'PAYMENT_TIMING_EXCEPTION_APPLIES')
        self.assertEqual(ref['input']['state']['current_mana_output'], 'ZERO')
        self.assertEqual(data['dependencies']['authority']['devotion'], 'NOT_ESTABLISHED')
        self.assertEqual(reports.replay(req, data, expected_id=data['report_id']), data)
        with self.assertRaises(ValueError):
            reports.evaluate(dict(req, premises=dict(premises, accept=True)))

    def test_replay(self):
        req = dict(example(), choice='G')
        r = reports.evaluate(req)
        for path, value in [
                (('authority', 'gameplay'), True), (('authority', 'semantic_acceptance'), True),
                (('reading', 'segment_id'), r['input_id']), (('dependencies', 'context_id'), r['input_id']),
                (('dependencies', 'assumptions', 'symbols'), 'accepted'),
                (('evaluation', 'alternatives', 0, 'quantity'), 4),
                (('implementation_id',), r['definition_id'])]:
            altered = copy.deepcopy(r)
            target = altered
            for field in path[:-1]:
                target = target[field]
            target[path[-1]] = value
            forged = contract.seal(reports.VERSION, altered, 'report_id')
            with self.assertRaises(ValueError):
                reports.replay(req, forged, expected_id=forged['report_id'])
        changed = copy.deepcopy(req)
        changed['state']['objects'][0]['id'] = 'replacement'
        for other in (dict(req, choice='U'), changed, dict(req, state={'objects': []})):
            with self.assertRaises(ValueError):
                reports.replay(other, r, expected_id=r['report_id'])
        self.assertEqual(reports.replay(req, r, expected_id=r['report_id']), r)

    def test_gaps(self):
        q = dict(op='symbols', symbol='U', where=[{'field':'owner', 'is':'you'}])
        for gap in ('UNKNOWN', 'UNAVAILABLE', 'UNSUPPORTED', 'CONTRADICTORY'):
            row = dict(id='x', owner='you', mana_cost=dict(status=gap))
            trace = compute(mechanic(q), dict(objects=[row]))['alternatives'][0]['trace']
            self.assertIsNone(trace['value'])
            self.assertEqual(trace['unresolved'], dict(x=dict(mana_cost=gap)))
            self.assertEqual(one(q, [dict(row, owner='other')]), 0)
        for token in ('{W/P}', '{U/B}', '{X}', '{S}', '{2/G}'):
            self.assertIsNone(one(q, [dict(id='x', owner='you', mana_cost=[token, '{U}'])]))
        self.assertEqual(one(q, []), 0)
        self.assertIsNone(one(q, [dict(id='x', mana_cost=[])]))

    def test_distinctions(self):
        rows = [dict(id='chosen', owner='chosen', controller='chosen', colors=['W'],
                     color_identity=['U'], mana_value=19, mana_cost=['{C}', '{10}', '{0}', '{G}']),
                dict(id='G', owner='G', controller='G', mana_cost=[])]
        for symbol, count in [('C', 1), ('generic', 2), ('W', 0), ('G', 1), ('U', 0)]:
            self.assertEqual(one(dict(op='symbols', symbol=symbol, where=[]), rows), count)
        for key in ('id', 'controller', 'owner'):
            q = dict(op='objects', where=[{'field':key, 'is':'chosen'}])
            for color in (None, 'G'):
                d = mechanic(q, **(dict(choices=['G'], output='chosen') if color else {}))
                trace = compute(d, dict(objects=rows), color)['alternatives'][0]['trace']
                self.assertEqual(trace['qualifying'], ['chosen'])
        q = dict(op='objects', where=[{'field':'colors','is':'chosen'},
                 {'field':'color_identity','not':'chosen'}, {'field':'mana_value','is':19}])
        variants = compute(mechanic(q, choices=['W', 'U']), dict(objects=rows[:1]))
        self.assertEqual([a['quantity'] for a in variants['alternatives']], [1, 0])

    def test_schema(self):
        bad = [dict(op='call', name='os'), dict(op='constant', value=True), constant(1.0),
               dict(op='symbols', symbol='any', where=[]), dict(op='product', terms=[constant(1)]),
               dict(op='by_color', cases={'G':constant(1)}), dict(op='objects', where=[{}]),
               dict(op='objects', where=[{'field':'tapped','is':0}]),
               dict(op='objects', where=[{'field':'mana_cost','is':'G'}])]
        for q in bad:
            with self.assertRaises(ValueError):
                one(q)
        for changes in [dict(version='future'), dict(output='chosen'), dict(output='X'),
                        dict(choices=['G']), dict(cost='{0}, {T}'), dict(approved=True),
                        dict(choices=['G','G'], output='chosen'), dict(cost='{G}')]:
            with self.assertRaises(ValueError):
                compute(mechanic(constant(1), **changes), dict(objects=[]))
        for row in [dict(id='x', types=['Land','Land']), dict(id='x', mana_cost=['G']),
                    dict(id='x', owner=False), dict(id='x', ability='tap'), dict(id='x', zone='stack'),
                    dict(id='x', tapped={'status':'YES'}), dict(id='x', mana_value=-1)]:
            with self.assertRaises(ValueError):
                one(constant(1), [row])

    def test_limits(self):
        wide = dict(op='sum', terms=[constant(1)]*5)
        deep = wide
        for _ in range(5):
            deep = dict(op='minimum', terms=[deep, constant(1)])
        many = dict(op='product', terms=[wide]*5)
        cyclic = dict(op='maximum')
        cyclic['terms'] = [constant(1), cyclic]
        for q in (deep, cyclic, dict(op='sum', terms=[many, constant(1)]),
                  constant(-1), constant(1_000_001), dict(op='sum', terms=[constant(1_000_000), constant(1)])):
            with self.assertRaises(ValueError):
                one(q)
        for n in ([1000000, 2, 0], [0, 2, 1000000]):
            self.assertEqual(one(dict(op='product', terms=list(map(constant,n))), []), 0)
        rows = [dict(id=str(i), mana_cost=['{C}']*32) for i in range(64)]
        q = dict(op='symbols', symbol='C', where=[])
        self.assertEqual(one(q, rows), 2048)
        for extra in ([dict(id='65')], [dict(id='0', mana_cost=['{U}']*33)]):
            with self.assertRaises(ValueError):
                one(q, rows + extra if len(extra[0]) == 1 else extra)
        with self.assertRaisesRegex(model.Invalid, 'WORK_LIMIT'):
            compute(mechanic(dict(op='sum', terms=[q]*5), output='chosen',
                             choices=list('WUBRG')), dict(objects=rows))
        with self.assertRaises(ValueError):
            model.own({'x': 'x'*65537})
        with self.assertRaises(ValueError):
            model.own(['x'*16000]*34, model.REPORT_BYTES)

    def test_branches(self):
        q = dict(op='by_color', cases=dict(G=constant(6), R=dict(op='symbols', symbol='U', where=[])))
        d = mechanic(q, choices=['R', 'G'])
        state = dict(objects=[dict(id='a')])
        self.assertEqual(compute(d, state, 'G')['alternatives'][0]['quantity'], 6)
        self.assertEqual(compute(d, state, 'R')['status'], 'UNRESOLVED')
        with self.assertRaisesRegex(model.Invalid, 'CHOICE_DOMAIN_MISMATCH'):
            compute(dict(d, choices=['G','W']), state)
        case = example()
        case['synthetic']['text'] = '{T}: Add {C} for each hour.'
        self.assertEqual(reports.evaluate(case)['status'], 'NO_DEFINITION')
