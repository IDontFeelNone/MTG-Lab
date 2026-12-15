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


class HeldOutQualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        contents = FIXTURE.read_bytes()
        if hashlib.sha256(contents).hexdigest() != SEALED_DIGEST:
            raise AssertionError('The sealed held-out hypotheses changed')
        cls.fixture = json.loads(contents)
        cls.frozen = cls.fixture['freeze']['implementation']
        if reports.implementation_identity() != cls.frozen:
            raise AssertionError('The implementation differs from the held-out freeze')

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
