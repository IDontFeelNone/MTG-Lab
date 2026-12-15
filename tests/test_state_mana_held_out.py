"""Post-freeze compositions with independently sealed expectations."""
import json
from pathlib import Path
import unittest

from card_intelligence.state_mana.model import Invalid
from card_intelligence.state_mana.reports import evaluate


FIXTURE = Path(__file__).parent / 'fixtures' / 'state_mana_v1' / 'held_out.json'


def request_for(data, case):
    keys = data['states'][case['state']]
    return dict(definition=data['definitions'][case['definition']],
                state=dict(objects=[data['objects'][key] for key in keys]),
                choice=case['choice'], premises=None)


class HeldOutCompositions(unittest.TestCase):
    def test_independent_expectations(self):
        data = json.loads(FIXTURE.read_text(encoding='utf-8'))
        gaps = {'UNSUPPORTED': 'UNSUPPORTED_SYMBOL_CLASS', 'UNKNOWN': 'UNKNOWN'}
        definitions, inputs, reports = {}, set(), set()
        for case in data['cases']:
            with self.subTest(case=case['why']):
                request = request_for(data, case)
                if 'blocked' in case and case['blocked'] not in gaps:
                    with self.assertRaises(Invalid) as caught:
                        evaluate(request)
                    self.assertEqual(caught.exception.code, case['blocked'])
                    continue

                report = evaluate(request)
                self.assertEqual(report['implementation_id'], data['freeze']['implementation'])
                previous = definitions.setdefault(case['definition'], report['definition_id'])
                self.assertEqual(report['definition_id'], previous)
                inputs.add(report['input_id'])
                reports.add(report['report_id'])

                result = report['evaluation']
                self.assertEqual(result['scope'], 'GROSS_POTENTIAL_ONLY')
                alternative, = result['alternatives']
                self.assertEqual(alternative['choice'], case['choice'])
                self.assertEqual(alternative['quantity'], alternative['trace']['value'])
                if 'gross' in case:
                    self.assertEqual(report['status'], 'EVALUATED')
                    gross = {alternative['output']: alternative['quantity']}
                    self.assertEqual(gross, case['gross'])
                else:
                    self.assertEqual(report['status'], 'UNRESOLVED')
                    self.assertIsNone(alternative['quantity'])
                    product = alternative['trace']['terms'][1]
                    symbols = product['terms'][1]['terms'][1]
                    gap = symbols['unresolved']['x']['mana_cost']
                    self.assertEqual(gap, gaps[case['blocked']])
        self.assertEqual(len(set(definitions.values())), 2)
        self.assertEqual(len(inputs), 9)
        self.assertEqual(len(reports), 9)
