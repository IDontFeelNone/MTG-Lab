"""Operational hypotheses against project metadata only. No source ingestion."""
import copy
import hashlib
from pathlib import Path
import unittest
from unittest.mock import patch

from card_rules_pilot import contract
from private_research import lands, lands_data, options, scope


class HistoricalBindings(unittest.TestCase):
    def test_metadata_correspondence(self):
        evidence = scope.require('history', 'land-v1', 'observe')['evidence']

        def metadata(name):
            path = Path('docs/design/rules-card-intelligence-v1') / name
            item = contract.read_json(path, limit=evidence[name]['bytes'])
            self.assertEqual(hashlib.sha256(contract.canonical(item)).hexdigest(),
                             evidence[name]['sha256'])
            return item

        joins = metadata('identity-joins.json')
        audit = metadata('source-bindings.json')
        self.assertIn(dict(bytes=342219,
                           path='data/review/land-semantic-decisions/owner-acceptance-v1.json',
                           sha256='d842e14ba5609f21820c6a6ef9bd686d835169e2162d456911aacfe0b2ca6063'),
                      audit['files'])
        cards = {r['card_id']: r for r in joins['cards']}
        rows = {r['subject_id']: r for r in joins['subjects']}
        report = lands.inventory()
        self.assertEqual((len(cards), len(rows)), (6, 9))
        self.assertEqual(report['closure']['execution_authority'], 'BLOCKED')
        self.assertCountEqual(rows, [x['subject'] for x in report['subjects']])
        for r in report['subjects']:
            item = rows[r['subject']]
            card = cards[item['card_id']]
            with self.subTest(subject=r['subject']):
                self.assertEqual(r['historical_decision'], joins['decision_id'])
                self.assertEqual(r['collection'], joins['collection_id'])
                self.assertEqual(r['field_id'], item['source_field_identity'])
                self.assertEqual(r['candidate_id'], item['candidate_id'])
                self.assertEqual(r['card'][1], item['card_id'])
                self.assertEqual(r['observation'][1], card['provider_record_id'])
                self.assertEqual(r['printing'][1], card['printing_id'])
                self.assertEqual(r['dossier_id'], card['dossier_id'])
                self.assertEqual(r['dossier_id'], item['mechanical_dossier_id'])
                self.assertEqual(r['siblings'], {
                    k: v['candidate_id'] for k, v in rows.items()
                    if v['card_id'] == item['card_id'] and k != r['subject']})
                self.assertEqual(r['execution_authority'], 'BLOCKED')
                self.assertEqual(r['mapping_review'], 'PENDING')
                self.assertEqual(r['current_oracle'], 'NOT_VERIFIED')

    def test_reject_missing_sibling_and_swapped_provenance(self):
        rows = lands_data.READINGS
        for bad in (rows[:4] + rows[5:],
                    rows[:1] + (rows[1]._replace(candidate=rows[2].candidate),) + rows[2:],
                    rows[:3] + (rows[3]._replace(exposure=1),) + rows[4:]):
            with patch.object(lands_data, 'READINGS', bad), self.assertRaises(ValueError):
                lands.analyze('city-mana')
        with patch.object(lands.land_decision, 'DECISION_ID', 'other'), self.assertRaises(ValueError):
            lands.inventory()
        with patch.object(scope, 'require', side_effect=scope.Refused('FORBIDDEN')), self.assertRaises(scope.Refused):
            lands.analyze('snow-wastes-mana')
        with self.assertRaises(ValueError):
            lands.analyze('Rishadan Port')
        with self.assertRaises(ValueError):
            lands.utility_path([], dual='snow-wastes-mana')

    def test_replay_substitution(self):
        original = dict(subject='port-utility', stock=2, eligible=True)
        report = lands.analyze(**original)
        self.assertEqual(report['delta_units'], -1)
        self.assertEqual(report, lands.replay('analyze', original, report, expected_id=report['id']))
        with self.assertRaises(ValueError):
            lands.replay('analyze', dict(original, eligible=False), report, expected_id=report['id'])
        # A coherent substituted report is still untrusted even with a matching local ID.
        for change in (dict(delta_units=1), dict(binding=lands.analyze('port-mana')['binding']),
                       dict(legal_activation='VERIFIED')):
            fake = contract.seal(lands.VERSION, dict(report, **change), 'id')
            with self.assertRaises(ValueError):
                lands.replay('analyze', original, fake, expected_id=fake['id'])

    def test_distinct_prior_payment_and_population(self):
        for n in range(7):
            population = [dict(id=str(i), controller='A', zone='battlefield',
                               subtypes=['Swamp']) for i in range(n)]
            population.extend([dict(id='away', zone='graveyard', subtypes=['Swamp']),
                               dict(id='lent', controller='B', subtypes=['Swamp'])])
            for stock in (1, 2):
                r = lands.analyze('coffers-mana', state=dict(objects=population), stock=stock)
                self.assertEqual(r['potential']['alternatives'][0]['totals'], {'B': n})
                self.assertEqual(r['status'], 'EVALUATED' if stock == 2 else 'REFUSED')
                self.assertEqual(r['delta_units'], n - 2 if stock == 2 else None)
                self.assertEqual(r['remaining_units'], n if stock == 2 else None)
        unknown = lands.analyze('coffers-mana', state=dict(objects=[dict(id='m')]), stock=2)
        self.assertEqual(unknown['status'], 'UNRESOLVED')
        self.assertIsNone(unknown['delta_units'])
        with self.assertRaises(ValueError):
            lands.analyze('coffers-mana', state=dict(objects=[dict(id='m')] * 2), stock=2)
        with self.assertRaises(ValueError):
            lands.analyze('snow-wastes-mana', stock=1000000)

    def test_palette_and_trigger_boundaries(self):
        self.assertEqual(lands.analyze('tower-mana')['status'], 'MISSING_PALETTE')
        self.assertEqual(lands.analyze('tower-mana', palette=[])['status'], 'EMPTY_PALETTE')
        choices = lands.analyze('tower-mana', palette=['B', 'U'])
        self.assertEqual(choices['status'], 'CHOICE_REQUIRED')
        self.assertEqual([x['totals'] for x in choices['potential']['alternatives']],
                         [{'U': 1}, {'B': 1}])
        self.assertEqual(lands.analyze('tower-mana', palette=['B', 'U'], choice='B')['delta_units'], 1)
        for p, c in [(['U'], 'B'), (['U', 'U'], 'U'), (['C'], None)]:
            with self.assertRaises(ValueError):
                lands.analyze('tower-mana', palette=p, choice=c)
        for subject in ('port-mana', 'citadel-colorless', 'snow-wastes-mana'):
            row = lands.analyze(subject)
            self.assertEqual(row['potential']['alternatives'][0]['totals'], {'C': 1})
            self.assertEqual(row['pending_or_owned'], [])
            self.assertEqual(set(row['window']['dependencies']),
                             {'605.1a', '605.3a', '605.3b', '605.3c', '405.6c'})
        self.assertEqual(lands.analyze('city-damage-trigger')['status'], 'UNRESOLVED')
        self.assertEqual(lands.analyze('city-damage-trigger', event='none')['pending_or_owned'], [])
        self.assertEqual(lands.analyze('city-damage-trigger', event='tap')['pending_or_owned'],
                         [dict(when='PENDING_TRIGGER', subject='city-damage-trigger', amount=1)])


class ConditionalPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = lands.compare()

    def state(self, key):
        return self.panel[key]['witness']['state']

    def test_option_vs_actual_expenditure(self):
        for key, lot, option, cost, pending in (
                ('retain', ['plain'], True, 0, 0), ('dual_tap', ['dual'], False, 0, 0),
                ('activate', [], False, 1, 1), ('spent', [], False, 1, 0),
                ('restore', [], False, 2, 1), ('ineligible', ['plain'], False, 0, 0),
                ('closed', [], False, 0, 0)):
            s = self.state(key)
            self.assertEqual((s['lots'], s['option'], s['spent'], len(s['stack'])),
                             (lot, option, cost, pending))
        for key, error in [('closed', 'WRONG_PRIORITY'), ('spent', 'NO_LOT'),
                           ('ineligible', 'INELIGIBLE_TARGET')]:
            w = self.panel[key]['witness']
            self.assertEqual(w['reason'], error)
            failure = w['trace'][-1]
            self.assertEqual(failure['before'], failure['after'])
            self.assertEqual(failure['events'], [])
        unknown = lands.utility_path(['produce:plain', 'activate:plain'], eligible=None)
        self.assertEqual(unknown['witness']['status'], 'UNRESOLVED')
        self.assertIsNone(unknown['witness']['state']['option'])

    def test_conditional_responses_and_resolution(self):
        for key, result, generated in [('tap', 'TAPPED', 0), ('different_land', 'TAPPED', 0),
                                       ('response', 'ALREADY_TAPPED', 1), ('lost', 'TARGET_LOST', 0),
                                       ('replaced', 'TARGET_LOST', 0)]:
            s = self.state(key)
            self.assertEqual((s['resolved'], s['opponent_mana'], s['spent']), (result, generated, 1))
            self.assertFalse(s['lots'])
        self.assertIn('another', self.state('different_land')['tapped'])
        self.assertEqual(self.state('replaced')['generations']['opposing'], 2)
        row = self.panel['response']
        self.assertEqual(lands.replay('utility_path', row['request'], row, expected_id=row['id']), row)
        forged = copy.deepcopy(row)
        forged['witness']['state']['opponent_mana'] = 0
        with self.assertRaises(ValueError):
            lands.replay('utility_path', row['request'], forged, expected_id=row['id'])

    def test_trigger_order_and_owned_damage(self):
        self.assertEqual(self.state('separate')['life'], 20)
        self.assertEqual(self.state('same')['life'], 17)
        self.assertEqual(self.state('same')['stack'], [])
        self.assertEqual([x['kind'] for x in self.state('alternate_payment')['stack']],
                         ['trigger', 'tap'])
        self.assertEqual(self.state('tower_payment')['spent'], 1)
        self.assertEqual(self.state('target_no_trigger')['stack'], [])
        self.assertEqual(self.state('target_trigger')['stack'][-1]['player'], 'B')
        # The responding opponent keeps the produced unit while their separate
        # trigger resolves first. The later tap cannot cause a second tap edge.
        steps = ['produce:plain', 'activate:plain', 'pass:A', 'respond:B',
                 'pass:B', 'pass:A', 'resolve', 'pass:A', 'pass:B', 'resolve']
        result = lands.utility_path(steps, target_subject='city-mana', response_choice='U')
        trace = result['witness']['trace']
        self.assertEqual([x['kind'] for x in trace[3]['state']['stack']], ['tap', 'trigger'])
        self.assertEqual(trace[6]['state']['opponent_life'], 19)
        final = result['witness']['state']
        self.assertEqual((final['opponent_life'], final['opponent_mana'], final['resolved']),
                         (19, 1, 'ALREADY_TAPPED'))
        self.assertEqual(self.state('target_no_trigger')['opponent_life'], 20)
        colored = self.state('target_choice')
        self.assertEqual((colored['life'], colored['opponent_life'], colored['opponent_mana']),
                         (20, 17, 1))
        self.assertFalse(colored['stack'])
        without_color = lands.utility_path(steps[:4], target_subject='citadel-color-choice')
        self.assertEqual(without_color['witness']['status'], 'UNRESOLVED')
        self.assertEqual(without_color['witness']['state']['opponent_life'], 20)
        for subject in ('city-damage-trigger', 'port-utility', 'tower-mana', 'coffers-mana'):
            with self.assertRaises(ValueError):
                lands.utility_path(steps, target_subject=subject, response_choice='U')

    def test_independent_two_and_three_source_reference(self):
        # Count first taps directly. Port can't pay for both by double tapping.
        for extra in (False, True):
            n = 2 + int(extra)
            for i in range(n):
                row = lands.family(extra=extra, index=i)
                r = row['result']
                self.assertTrue(r['complete'])
                self.assertEqual(r['prefix_count'], n)
                self.assertEqual(r['option_counts'], dict(utility=n-1, spend=n))
                self.assertEqual(r['joint_count'], n-1 if extra else 0)
                self.assertEqual(r['jointly'], extra)
                self.assertTrue(r['all_separately'])
                self.assertEqual(options.verify(row['request'], r['options'], 4, r['witness'],
                                                settled=False), r['final_states'])
        # Another eligible external ability can be substituted via data alone.
        self.assertEqual(lands.family(funding='citadel-colorless')['result']['joint_count'], 0)
