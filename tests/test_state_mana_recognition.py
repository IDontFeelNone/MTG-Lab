"""Original project passages. No live sources or accepted card interpretations."""
import tempfile
import unittest
from dataclasses import replace
from unittest.mock import patch

from card_intelligence.candidate_evidence_v2 import CandidateEvidenceError
from card_intelligence.state_mana import reports
from card_intelligence.state_mana.recognition import inspect_candidate, recognize_field
from private_factual_candidate_fixture import ROOT, SnapshotFixture, request, card_key, print_key

COUNT = '{2}, {T}: Add {B} for each Swamp you control.'
CHOOSE = ('{T}: Choose a color. Add one mana of that color for each '
          'symbol of that color in mana costs of permanents you control.')
CONTROL = [{'field':'controller', 'is':'you'}, {'field':'zone', 'is':'battlefield'}]


class WrittenTests(unittest.TestCase):
    def test_fixed_object_and_symbol_projections(self):
        for noun, field, expected in [('creature','types','Creature'), ('artifact','types','Artifact'),
                                       ('enchantment','types','Enchantment'), ('Swamp','subtypes','Swamp')]:
            with self.subTest(noun=noun):
                reading = recognize_field('{T}: Add {G} for each ' + noun + ' you control.')
                self.assertEqual(reading['definition'], dict(version='state-mana-v1', cost='{T}',
                    choices=[], output='G', quantity=dict(op='objects', where=[CONTROL[0], {'field':field,'is':expected}, CONTROL[1]])))
                self.assertEqual(reading['source']['kind'], 'UNVERIFIED_SYNTHETIC_TEXT')
        choice = recognize_field(CHOOSE)['definition']
        self.assertEqual(choice, dict(version='state-mana-v1', cost='{T}', output='chosen',
            choices=list('WUBRG'), quantity=dict(op='symbols', symbol='chosen', where=CONTROL)))
        text = '{99}, {T}   :Add {C}{C} for each {W} symbol in mana costs of artifact creatures you own in exile.'
        reading = recognize_field(text)
        self.assertEqual(reading['definition'], dict(version='state-mana-v1', cost='{99}, {T}',
            choices=[], output='C', quantity=dict(op='product', terms=[dict(op='constant',value=2),
                dict(op='symbols', symbol='W', where=[{'field':'owner','is':'you'},
                     {'field':'types','is':'Artifact'}, {'field':'types','is':'Creature'},
                     {'field':'zone','is':'exile'}])])))
        for key, literal in [('generic_digits','99'), ('cost','{99}, {T}'), ('fixed','{C}{C}'),
                             ('symbol','{W} symbol'), ('relation','you own in exile')]:
            span = reading['spans'][key]
            self.assertEqual(text.encode()[span['start']:span['end']], literal.encode())

    def test_predecessor_scalars_no_implicit_mixed_output(self):
        for color in 'WUBRGC':
            expected = dict(version='state-mana-v1', cost='{T}', choices=[], output=color,
                            quantity=dict(op='constant', value=2))
            self.assertEqual(recognize_field('{T}: Add ' + ('{'+color+'}')*2 + '.')['definition'], expected)
        self.assertEqual(recognize_field('{4}, {T}: Add one mana of any color.')['definition'],
            dict(version='state-mana-v1', cost='{4}, {T}', output='chosen',
                 choices=list('WUBRG'), quantity=dict(op='constant', value=1)))
        self.assertIsNone(recognize_field('{T}: Add {G}{W}.')['definition'])

    def test_exact_occurrence_scope_and_opaque_stop(self):
        text = COUNT+'\n'+COUNT+'\n{T}: Observe αβ.\n'+CHOOSE
        item = recognize_field(text, index=1)
        self.assertIsNone(item['definition'])
        self.assertEqual(len(set(item['subjects'])), 2)
        self.assertIn('OPAQUE_REMAINDER_NOT_SEGMENTED', item['diagnostics'])
        self.assertIsNone(recognize_field(text, index=2)['definition'])
        scope = item['scope_required']
        actual = recognize_field(text, index=1, scope_assumption=scope)
        self.assertEqual(actual['definition']['cost'], '{2}, {T}')
        self.assertEqual(actual['spans']['whole_passage']['start'], len(COUNT.encode()) + 1)
        self.assertEqual(actual['regions'][-1]['span']['end'], len(text.encode()))
        for changed, index in ((text, 0), (text.replace('αβ', 'α'), 1), (text, 2)):
            with self.assertRaises(CandidateEvidenceError):
                recognize_field(changed, index=index, scope_assumption=scope)

    def test_no_trimming_substring_or_unsupported_choice(self):
        for text in (' '+COUNT, COUNT+' If allowed.', COUNT+'\nRestriction.',
                     COUNT+'\r\n'+CHOOSE, COUNT+'\n\n'+CHOOSE, '“'+COUNT+'”',
                     COUNT.replace('{2}', '{0}'), COUNT.replace('{2}', '{100}'),
                     COUNT.replace('{2}', '{X}'), COUNT.replace('Swamp', 'target'),
                     COUNT.replace('{B}', '{B}{W}'), CHOOSE.replace('Choose a color. ', ''),
                     CHOOSE.replace('permanents', 'permanent'), CHOOSE.replace('you control', 'you own in exile'),
                     CHOOSE.replace('symbol of that color', '{W/U} symbol')):
            with self.subTest(text=text):
                result = recognize_field(text)
                self.assertIsNone(result['definition'])
                self.assertTrue(result['diagnostics'])
        cycle = {}
        cycle['self'] = cycle
        for text, kwargs in ((COUNT, {'index':True}), (COUNT, {'scope_assumption':cycle}),
                             ('é'*4097, {}), ('\n'.join([COUNT]*17), {}), (None, {}), ('\ud800', {})):
            with self.assertRaises(CandidateEvidenceError):
                recognize_field(text, **kwargs)


def original(document):
    for part in document['data'].values():
        for row in part['cards']:
            if row['identifiers']['scryfallOracleId'] == card_key(1):
                row['text'] = COUNT


class NativeFixtureTests(unittest.TestCase):
    def test_fresh_native_evidence_occurrence_and_authority(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        fixture = SnapshotFixture(temporary, change=original)
        req = dict(request(), index=0, scope_assumption=None)
        def inspect(req, **controls):
            return inspect_candidate(fixture.query, review_root=ROOT/'reference-reviews', request=req,
                                     implementation='sha256:'+'a'*64, **dict(fixture.controls, **controls))
        state = dict(objects=[
            dict(id='local', zone='battlefield', controller='you', owner='you', subtypes=['Swamp']),
            dict(id='borrowed', zone='battlefield', controller='you', owner='other', subtypes=['Swamp']),
            dict(id='lent', zone='battlefield', controller='other', owner='you', subtypes=['Swamp']),
            dict(id='away', zone='exile', controller='you', owner='you', subtypes=['Swamp'])])
        operation = dict(candidate=req, state=state, choice=None, premises=None)
        native = dict(query=fixture.query, controls=fixture.controls)
        report = reports.evaluate(operation, **native)
        pin = report['report_id']
        self.assertEqual(report['evaluation']['alternatives'][0]['quantity'], 2)
        self.assertEqual(report['evaluation']['alternatives'][0]['output'], 'B')
        self.assertEqual(reports.replay(operation, report, expected_id=pin, **native), report)
        reading = report['reading']
        self.assertEqual(reading['definition']['quantity']['where'],
                         [CONTROL[0], {'field':'subtypes','is':'Swamp'}, CONTROL[1]])
        proof = reading['source']['inspection']
        self.assertEqual(proof['admission_scope'], 'isolated-test')
        self.assertEqual(proof['mapping']['provider_card_id'], card_key(1))
        self.assertEqual(proof['mapping']['canonical_card_id'], 'existing-receiver')
        self.assertEqual(proof['selected_occurrence']['text']['face_boundary'],
                         {'kind':'WHOLE_CARD','layout':'normal'})
        self.assertEqual(reading['field']['value'], COUNT)
        self.assertFalse(proof['authority']['canonical_admission'])
        self.assertEqual(proof['authority']['execution_authority'], 'BLOCKED')
        for bad in (dict(req, text=COUNT), dict(req, inspection=proof), dict(req, printing_id=print_key(3)),
                    dict(req, evidence_id='sha256:'+'f'*64), dict(req, index=True)):
            with self.assertRaises(CandidateEvidenceError):
                inspect(bad)
        for controls in (dict(expected_authorization_scope='production'),
                         dict(expected_candidate_publication_id='sha256:'+'e'*64)):
            with self.assertRaises(CandidateEvidenceError):
                inspect(req, **controls)
        loader = 'card_intelligence.candidate_snapshot_v3.load_candidate_snapshot_interpreter_v3'
        with patch(loader, side_effect=AssertionError('loaded before checking material')):
            for name in ('candidate_profile', 'factual_profile'):
                mixed = replace(fixture.controls[name], material='MIXED_MTGJSON_RELEASE')
                for invalid in (mixed, object()):
                    with self.assertRaises(CandidateEvidenceError):
                        inspect(req, **{name: invalid})
        path = fixture.oracle_workspace/'output/report.json'
        path.write_bytes(path.read_bytes()+b' changed')
        with self.assertRaises(CandidateEvidenceError):
            reports.replay(operation, report, expected_id=pin, **native)
