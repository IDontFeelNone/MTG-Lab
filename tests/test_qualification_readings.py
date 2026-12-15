"""Only a witnessed subject may supply a written qualification proposal."""
import tempfile
import unittest

from card_intelligence.candidate_evidence_v2 import CandidateEvidenceError
from card_intelligence.mana_qualification import reports
from card_intelligence.mana_qualification.recognition import read
from card_rules_pilot import contract
from private_factual_candidate_fixture import SnapshotFixture, card_key, request

MIXED = '{12}, {T} : Add {U}{C}{U}{G}.'


def source(text, index=0, scope=None):
    return dict(synthetic=dict(text=text, index=index, scope_assumption=scope),
                state=dict(objects=[]), choice=None, premises=None)


def authored(document):
    for part in document['data'].values():
        for row in part['cards']:
            if row['identifiers']['scryfallOracleId'] == card_key(1):
                row['text'] = MIXED


class Readings(unittest.TestCase):
    def assert_mixed(self, result):
        written = result['predecessor']
        self.assertIsNone(written['reading']['definition'])
        self.assertIn('MULTIPLE_OUTPUT_COLORS_REQUIRE_VECTOR', written['reading']['diagnostics'])
        self.assertEqual(result['definition']['cost'], '{12}, {T}')
        self.assertEqual(result['definition']['outputs'], [
            dict(id='out'+str(i), kind=color, quantity=dict(op='constant', value=1))
            for i, color in enumerate('UCUG', 1)])
        self.assertEqual(result['derivation']['report_id'], written['report_id'])
        self.assertEqual(result['derivation']['segment_id'], written['reading']['segment_id'])
        self.assertEqual(result['derivation']['review_status'], 'requires_review')

    def test_candidate(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        fixture = SnapshotFixture(temporary, change=authored)
        native = dict(query=fixture.query, controls=fixture.controls)
        req = dict(candidate=dict(request(), index=0, scope_assumption=None),
                   state=dict(objects=[]), choice=None, premises=None)
        operation = dict(candidate=req['candidate'], state=req['state'], bindings={},
                         variables={}, premises=None)
        report = reports.evaluate(operation, **native)
        self.assertEqual(report['evaluation']['alternatives'][0]['totals'], dict(U=2, C=1, G=1))
        result = report['reading']
        self.assert_mixed(result)
        reading = result['predecessor']['reading']
        self.assertEqual(reading['field']['value'], MIXED)
        proof = reading['source']['inspection']
        self.assertEqual(proof['admission_scope'], 'isolated-test')
        self.assertEqual(proof['mapping']['provider_card_id'], card_key(1))
        self.assertEqual(proof['selected_occurrence']['text']['face_boundary'],
                         dict(kind='WHOLE_CARD', layout='normal'))
        self.assertFalse(proof['authority']['canonical_admission'])
        self.assertEqual(proof['authority']['execution_authority'], 'BLOCKED')
        with self.assertRaises(CandidateEvidenceError):
            read(dict(req, candidate=dict(req['candidate'], evidence_id='sha256:'+'e'*64)), **native)
        path = fixture.oracle_workspace / 'output/report.json'
        path.write_bytes(path.read_bytes()+b'changed')
        with self.assertRaises(CandidateEvidenceError):
            reports.replay(operation, report, expected_id=report["report_id"], **native)

    def test_positions(self):
        text = MIXED + '\n' + MIXED
        pending = read(source(text, 1))
        self.assertIsNone(pending['definition'])
        scope = pending['predecessor']['reading']['scope_required']
        result = read(source(text, 1, scope))
        self.assert_mixed(result)
        offset = len(MIXED.encode()) + 1 + MIXED.index('{U}')
        for i, kind in enumerate('UCUG'):
            origin = result['derivation']['component_origins']['out'+str(i+1)]
            start = offset + 3*i
            self.assertEqual(origin, dict(span_ref='mana',
                                          span=dict(start=start, end=start+3, encoding='UTF-8')))
            self.assertEqual(text.encode()[start:start+3].decode(), '{'+kind+'}')
        for replacement, index in ((text, 0), (text.replace('{G}', '{W}', 1), 1)):
            with self.assertRaises(CandidateEvidenceError):
                read(source(replacement, index, scope))
        maximum = read(source('{T}: Add ' + '{R}{C}'*4 + '.'))
        self.assertEqual([o['kind'] for o in maximum['definition']['outputs']], list('RCRCRCRC'))
        for bad in (MIXED + ' Only once.', MIXED + '\nRestriction.',
                    '{T}: Add {U}{G/P}.', '{T}: Add {G}' + '{C}'*8 + '.'):
            with self.subTest(bad=bad):
                self.assertIsNone(read(source(bad))['definition'])

    def test_projections(self):
        control = [{'field':'controller', 'is':'you'}, {'field':'zone', 'is':'battlefield'}]
        common = dict(version='contribution-v1', match='any', exclude=[], measure='once')
        for prefix, symbol, output, colors, families in (
                ('Choose a color. Add one mana of that color', 'symbol of that color',
                 '$tone', ['$tone'], []),
                ('Add {G}', '{U} symbol', 'G', ['U'], []),
                ('Add {W}', '{C} symbol', 'W', [], ['colorless'])):
            text = '{T}: ' + prefix + ' for each ' + symbol + ' in mana costs of permanents you control.'
            req = source(text)
            req['state']['objects'].append(dict(id='a', controller='you', zone='battlefield',
                                                 mana_cost=['{G/U}', '{U}']))
            original = contract.canonical(req)
            data = read(req)
            self.assertEqual(contract.canonical(req), original)
            self.assertIsNone(data['predecessor']['evaluation']['alternatives'][0]['quantity'])
            self.assertEqual(data['definition'], dict(
                version='mana-qualification-v1', cost='{T}',
                choices=dict(tone=list('WUBRG')) if colors == ['$tone'] else {},
                policies=dict(written=dict(common, families=families, colors=colors)),
                outputs=[dict(id='out1', kind=output,
                              quantity=dict(op='symbols', policy='written', where=control))]))
            data['definition']['outputs'][0]['quantity']['where'].clear()
            self.assertEqual(data['predecessor']['reading']['definition']['quantity']['where'], control)
        scaled = read(source('{T}: Add {B}{B} for each {W} symbol in mana costs of lands you control.'))
        terms = scaled['definition']['outputs'][0]['quantity']['terms']
        self.assertEqual(terms[0], dict(op='constant', value=2))
        self.assertEqual(terms[1]['policy'], 'written')
        self.assertEqual(scaled['definition']['policies']['written']['colors'], ['W'])
        chosen = read(source('{T}: Add one mana of any color.'))['definition']
        self.assertEqual(chosen['outputs'], [dict(id='out1', kind='$tone',
                                                   quantity=dict(op='constant', value=1))])
        obj = read(source('{T}: Add {G}{G} for each creature you control.'))['definition']
        self.assertEqual(obj['policies'], {})
        self.assertEqual(obj['outputs'][0]['quantity'], dict(op='product', terms=[
            dict(op='constant', value=2),
            dict(op='objects', where=[control[0], {'field':'types','is':'Creature'}, control[1]])]))
        for bad in (dict(choice='G'), dict(premises={}), dict(definition={}), dict(reading=data)):
            with self.assertRaises(ValueError):
                read(dict(source(MIXED), **bad))
