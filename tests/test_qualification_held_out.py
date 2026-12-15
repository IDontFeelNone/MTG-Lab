"""Exercise the independent hypotheses sealed in a8107d7 before the first run."""
import hashlib
import json
from pathlib import Path
import unittest

from card_intelligence.mana_qualification import reports


FIXTURE = Path(__file__).parent / 'fixtures' / 'mana_qualification_v1' / 'held_out.json'
SEALED_DIGEST = '34c81d045af26a8fb2196558f7f2e996d44a6b3df1c28c743fa528202160daf8'


def request(definition, case):
    payload = {key: case[key] for key in ('state', 'bindings', 'variables', 'premises')}
    return dict(definition=definition, **payload)


def observed(report):
    alternatives = [
        dict(bindings=row['bindings'], amounts=[c['quantity'] for c in row['components']],
             totals=row['totals'], resolved=row['resolved'])
        for row in report['evaluation']['alternatives']
    ]
    return dict(status=report['status'], alternatives=alternatives)


# Run the original sealed definitions unchanged on the separately frozen correction.
CORRECTED = 'sha256:fb72419511da4a0e8d0cbed4661662fe4fd4cab5e8ccd263968d9cb28b55ab7b'


class HeldOutQualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        contents = FIXTURE.read_bytes()
        if hashlib.sha256(contents).hexdigest() != SEALED_DIGEST:
            raise AssertionError('The sealed held-out hypotheses changed')
        cls.fixture = json.loads(contents)
        if cls.fixture['freeze']['implementation'] != (
                'sha256:9314d4f7df57a67c57c5c50e2b384842b09c0e2029dd94e2debcb60b17a1a5d8'):
            raise AssertionError('The historical freeze changed')
        cls.frozen = CORRECTED
        if reports.implementation_identity() != cls.frozen:
            raise AssertionError('The implementation differs from the corrective freeze')

    def test_compositions(self):
        for group in self.fixture['compositions']:
            definition = group['definition']
            for case in group['cases']:
                with self.subTest(composition=group['id'], case=case['id']):
                    report = reports.evaluate(request(definition, case))
                    self.assertEqual(report['implementation_id'], self.frozen)
                    self.assertEqual(observed(report), case['expected'], case['rationale'])
                    for row in report['evaluation']['alternatives']:
                        expected = []
                        for output in definition['outputs']:
                            kind = output['kind']
                            if kind.startswith('$'):
                                kind = row['bindings'][kind[1:]]
                            expected.append((output['id'], kind))
                        actual = [(c['id'], c['kind']) for c in row['components']]
                        self.assertEqual(actual, expected)

    def test_unsupported_computations(self):
        for case in self.fixture['unsupported']:
            with self.subTest(case=case['id']):
                self.assertEqual(case['expected']['error'], 'ValueError')
                code = ('UNSUPPORTED_MEASURE' if case['definition']['policies']
                        else 'UNSUPPORTED_OPERATION')
                with self.assertRaisesRegex(ValueError, f'^{code}$'):
                    reports.evaluate(request(case['definition'], case))

    def test_subtotal_challenge(self):
        # Independent hand expectations sealed in c2c5e25 after the correction.
        raw = FIXTURE.with_name('subtotal_challenge.json').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         '08f62c07117b47c6395f1b1159a6fc88d1f8771178a161593af69f4a4f5198dc')
        data = json.loads(raw)
        for case in data['cases']:
            with self.subTest(case=case['id']):
                req = request(data['definition'], dict(case, premises=None))
                if case['expected'] == 'QUANTITY_LIMIT':
                    with self.assertRaisesRegex(ValueError, '^QUANTITY_LIMIT$'):
                        reports.evaluate(req)
                else:
                    report = reports.evaluate(req)
                    row, = report['evaluation']['alternatives']
                    actual = dict(status=report['status'], totals=row['totals'])
                    self.assertEqual(actual, case['expected'], case['rationale'])
