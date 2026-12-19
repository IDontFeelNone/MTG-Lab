"""Deterministic partition, fixtures and observed workload evidence."""
import hashlib
import io
import json
import sys
from types import ModuleType
import unittest
from unittest.mock import patch

import fresh_discovery_policy as policy


def sample(module, size=1):
    # Dynamic classes keep these scheduling-only samples out of discovery.
    namespace = {'__module__': module}
    for n in range(size):
        namespace['test_%s' % n] = lambda self: None
    return list(unittest.defaultTestLoader.loadTestsFromTestCase(
        type('Sample', (unittest.TestCase,), namespace)))


class BalancedDiscovery(unittest.TestCase):
    def test_independent_placement_and_exact_order(self):
        cases = (sample('test_market_watchlist_pilot') + sample('test_unknown', 2)
                 + sample('test_candidate_snapshot_v2') + sample('test_candidate_snapshot_v3')
                 + sample('test_private_factual_candidate') + sample('test_card_rules_reasoning')
                 + sample('test_current_catalog_validation') + sample('test_another'))
        for width in (2, 3):
            for expanded in (False, True):
                with self.subTest(width=width, expanded=expanded):
                    shards = policy.partition(cases, width, expanded=expanded)
                    self.assertEqual(shards, policy.partition(cases, width, expanded=expanded))
                    self.assertCountEqual(sum(shards, []), cases)
                    self.assertEqual(len(shards), width)
                    for shard in shards:
                        self.assertTrue(shard)
                        self.assertEqual(shard, [c for c in cases if c in shard])
                        if cases[1] in shard:
                            self.assertIn(cases[2], shard)
                    if expanded:
                        self.assertIn(cases[-2], shards[0])
        self.assertEqual([[type(c).__module__ for c in shard] for shard in policy.partition(cases, 3)],
                         [['test_market_watchlist_pilot'],
                          ['test_candidate_snapshot_v3', 'test_card_rules_reasoning'],
                          ['test_unknown', 'test_unknown', 'test_candidate_snapshot_v2',
                           'test_private_factual_candidate', 'test_current_catalog_validation',
                           'test_another']])

    def test_ineligible_placement_and_invalid_inputs(self):
        a, b = sample('a', 2)
        c, = sample('b')
        for cases, width in [([a, c, b], 2), ([a, b], 2), ([a, c], 1), ([a, c], 4)]:
            with self.assertRaises(policy.Unsupported):
                policy.partition(cases, width)
        with self.assertRaises(ValueError):
            policy.partition([a, c, a], 2)
        with self.assertRaises(ValueError):
            policy.plan('nonce', 'root', ['a', 'b'], ['substituted'])
        with self.assertRaises(ValueError):
            policy.execute([[a], [c]], [], 'root', 0, [a, c])
        with self.assertRaises(ValueError):
            policy.execute([[a], [a]], ['left', 'right'], 'root', 0, [a, c])

    def test_module_and_class_boundaries_and_evidence(self):
        events = []
        modules = {}
        selected = []
        for name in ('test_earlier', 'test_later'):
            m = modules[name] = ModuleType(name)
            m.setUpModule = lambda n=name: events.append(('open', n))
            m.tearDownModule = lambda n=name: events.append(('close', n))
            group = sample(name, 2)
            cls = type(group[0])
            cls.setUpClass = classmethod(lambda c: events.append(('setup', c.__module__)))
            cls.tearDownClass = classmethod(lambda c: events.append(('teardown', c.__module__)))
            selected.extend(group)
        with patch.dict(sys.modules, modules):
            result = policy.Observed(unittest.runner._WritelnDecorator(io.StringIO()), True, 2)
            policy.run_selected(selected, result)
        self.assertEqual(events, [(op, name) for name in modules
                                  for op in ('open', 'setup', 'teardown', 'close')])
        self.assertEqual(result.completed, [c.id() for c in selected])
        self.assertEqual(list(result.module_seconds), list(modules))
        for name in modules:
            self.assertGreaterEqual(result.module_seconds[name], result.timings[name])
        if sys.platform == 'linux':
            metrics = policy.worker_metrics(0, selected, result, expanded=True)
            self.assertEqual(metrics['assignment'], policy.fingerprint(result.completed))
            self.assertEqual(metrics['catalog'], 'expanded')
            self.assertEqual(metrics['modules'], policy.fingerprint(list(modules)))
            self.assertEqual(len(metrics['module_ms']), len(modules))

    def test_log_and_invocation_are_both_bound(self):
        key = policy.plan('nonce', 'identity', ['a', 'b'], ['a'])
        log = b'test_a ... skipped original\n'
        receipt = json.dumps([key, 1, 1, hashlib.sha256(log).hexdigest()]).encode()
        self.assertEqual(policy.verify(receipt, key, 1, log, bound=True), 1)
        for expected, transcript in [(key, log.replace(b'original', b'other')),
                                     (key, log + b'substituted timing'),
                                     (policy.plan('nonce', 'identity', ['a', 'b'], ['b']), log),
                                     (policy.plan('prior', 'identity', ['a', 'b'], ['a']), log)]:
            with self.assertRaises(ValueError):
                policy.verify(receipt, expected, 1, transcript, bound=True)
