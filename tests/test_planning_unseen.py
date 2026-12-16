"""Independent expected outcomes sealed after the computational freeze."""
import hashlib
import json
from pathlib import Path
import unittest

from card_intelligence.planning import reports


def observations(result):
    plans = result['plans']
    best = [p for p in plans if p['id'] in result['best']]

    def flatten(p, key):
        return {owner + ':' + k: v for owner, mapping in p[key].items() for k, v in mapping.items()}

    def unique(rows):
        return [json.loads(v) for v in sorted({json.dumps(row, sort_keys=True) for row in rows})]

    return dict(status=result['status'], complete=result['complete'], plans=len(plans),
                orders=unique(p['order'] for p in plans),
                goal_orders=unique(p['goals'] for p in plans),
                best_orders=unique(p['order'] for p in best),
                best_score=best[0]['score'] if best else None, best_count=len(best),
                bindings=unique(flatten(p, 'bindings') for p in plans),
                selected=unique(p['targets'] for p in plans),
                modes=unique(flatten(p, 'modes') for p in plans),
                stop=result['stop'], evaluated=result['evaluated'])


class Sealed(unittest.TestCase):
    def test_cross_mechanical_discovery(self):
        path = Path(__file__).parent / 'fixtures' / 'mechanical_planning_v1' / 'unseen.json'
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         '8c30ef61a3c3c31ddad4870bc5b770aad3aa422acfa40a66678e6b81db867022')
        panel = json.loads(raw)
        self.assertEqual(panel['freeze']['implementation'], reports.implementation_identity())
        self.assertEqual(len(panel['cases']), 20)
        self.assertEqual(len({c['id'] for c in panel['cases']}), 20)
        for case in panel['cases']:
            with self.subTest(challenge=case['id']):
                result = reports.evaluate(case['request'])
                seen = observations(result)
                self.assertEqual(result['implementation_id'], panel['freeze']['implementation'])
                self.assertEqual(len(result['best']), seen['best_count'])
                self.assertEqual(len({p['id'] for p in result['plans']}), seen['plans'])
                for k, v in case['expected'].items():
                    # Alternatives are unordered. Sequence order inside each must match.
                    if k in ('orders', 'goal_orders', 'best_orders', 'bindings', 'modes', 'selected'):
                        self.assertCountEqual(seen[k], v, k)
                    else:
                        self.assertEqual(seen[k], v, k)
                for plan in result['plans']:
                    if plan['id'] in result['best']:
                        self.assertEqual(plan['score'], seen['best_score'])
                    detail = reports.detail(case['request'], plan, verify=True)
                    self.assertTrue(detail['payment_checked'])
