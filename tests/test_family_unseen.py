"""Original post-freeze questions, sealed before first evaluation."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import unittest

from card_intelligence.families import domain, graph, reports


class IndependentPanel(unittest.TestCase):
    def test_sealed_schedules(self):
        raw = (Path(__file__).parent / 'fixtures/mechanical_families_v1/unseen.json').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         '1376bc19f2b122f1cf0334f25a0683b468a330dbd950efef491b36e302134b5f')
        self.assertEqual(reports.implementation_identity(),
                         'sha256:082969239c3c6b7d7ad70d5bd41623620d67ff7cf01f8256d2c0c2f1983639e7')
        statuses, depths = Counter(), Counter()
        best, seen = 0, set()
        for item in json.loads(raw):
            with self.subTest(case=item['name']):
                request, expected = item['q'], item['expected']
                q = domain.Question(request)
                result = graph.compute(request)
                flat = graph.compute(request, optimize=False)
                for r in (result, flat):
                    self.assertEqual({k: r[k] for k in expected}, expected)
                statuses[result['status']] += 1
                if expected['status'] == 'UNRESOLVED':
                    self.assertFalse(result['complete'])
                    self.assertIsNone(result['count'])
                    self.assertIsNone(result['best_count'])
                    continue
                best += result['best_count']
                for i in range(result['count']):
                    path = graph.select(result, i)
                    self.assertEqual(path, graph.select(flat, i))
                    plan, history = domain.reconstruct(q, path)
                    self.assertNotIn(plan['id'], seen)
                    seen.add(plan['id'])
                    depths[len(history)] += 1
        self.assertEqual(statuses, dict(FEASIBLE=18, INFEASIBLE=10, UNRESOLVED=2))
        self.assertEqual(depths, {6: 5, 7: 7, 8: 6, 9: 11, 10: 5, 12: 8, 14: 4})
        self.assertEqual((len(seen), best), (46, 23))
