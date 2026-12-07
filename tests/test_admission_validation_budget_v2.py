"""Fixed regression budget; native publication remains the inherited gate."""
import ast
from dataclasses import replace
import inspect
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from production_evidence import automatic_updates as old
from production_evidence import admission_validation_v2 as new
from production_evidence.repository import EvidenceError
import validation_budget_preservation as guard


COMMAND = ['python', '-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_*.py', '-v']


class RegressionBudgetTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / '.git').mkdir()

    def test_fixed_success_over_one_hour_keeps_complete_result_contract(self):
        output = '\nRan 7 tests in 3700.000s\n\nOK\n'
        def child(command, **kwargs):
            self.assertEqual(command, COMMAND)
            self.assertEqual(kwargs['timeout'], 7200)
            self.assertEqual(kwargs['cwd'], self.root)
            self.assertEqual(kwargs['env']['PYTHONDONTWRITEBYTECODE'], '1')
            self.assertTrue(Path(kwargs['env']['PYTHONPYCACHEPREFIX']).is_relative_to(self.root / '.git'))
            return subprocess.CompletedProcess(command, 0, '', output)
        with patch.object(new.subprocess, 'run', side_effect=child):
            result = new.IsolatedRegressionPersistenceV2._required_admission_validation(self.root)
        self.assertEqual(result, dict(exit_status=0, tests=7, log_sha256=old.digest(output.encode())))
        self.assertEqual((self.root / '.git/catalog-admission-validation.log').read_text(), output)
        self.assertEqual(old.ADMISSION_VALIDATION_TIMEOUT_SECONDS, 3600)
        self.assertEqual(new.ADMISSION_VALIDATION_TIMEOUT_SECONDS, 7200)

    def test_two_hour_timeout_with_partial_success_still_refuses(self):
        error = subprocess.TimeoutExpired(COMMAND, 7200, output='\nRan 7 tests in 7200.001s\n\nOK\n')
        with patch.object(new.subprocess, 'run', side_effect=error), self.assertRaises(subprocess.TimeoutExpired):
            new.IsolatedRegressionPersistenceV2._required_admission_validation(self.root)
        # No completed diagnostic log is invented from a partial result.
        self.assertFalse((self.root / '.git/catalog-admission-validation.log').exists())

    def test_nonzero_incomplete_empty_and_failed_results_still_refuse(self):
        for code, text in ((1, '\nRan 7 tests in 1.000s\n\nOK\n'),
                           (0, '\nRan 7 tests in 1.000s\n\nFAILED (failures=1)\n'),
                           (0, '\nOK\n'), (0, '\nRan 0 tests in 0.000s\n\nOK\n'),
                           (0, '\nRan 7 tests in 1.000s\n')):
            with self.subTest(code=code, text=text), patch.object(new.subprocess, 'run',
                    return_value=subprocess.CompletedProcess(COMMAND, code, '', text)):
                with self.assertRaisesRegex(EvidenceError, 'failed or incomplete'):
                    new.IsolatedRegressionPersistenceV2._required_admission_validation(self.root)

    def test_no_caller_timeout_or_environment_authority_and_credentials_stripped(self):
        secrets = {name: 'ORIGINAL_SYNTHETIC_SENTINEL' for name in (
            'MTG_LAB_ADMISSION_OIDC', 'GH_TOKEN', 'GITHUB_TOKEN', 'INPUT_GITHUB_TOKEN',
            'ACTIONS_ID_TOKEN_REQUEST_TOKEN')}
        def child(command, **kwargs):
            self.assertEqual(kwargs['timeout'], 7200)
            self.assertFalse(set(secrets) & set(kwargs['env']))
            return subprocess.CompletedProcess(command, 0, '', '\nRan 1 test in 1.000s\n\nOK\n')
        self.assertEqual(list(inspect.signature(new.IsolatedRegressionPersistenceV2._required_admission_validation).parameters), ['root'])
        with patch.dict(os.environ, dict(secrets, ADMISSION_VALIDATION_TIMEOUT_SECONDS='999999')):
            with patch.object(new.subprocess, 'run', side_effect=child):
                new.IsolatedRegressionPersistenceV2._required_admission_validation(self.root)
        with self.assertRaises(TypeError):
            new.IsolatedRegressionPersistenceV2._required_admission_validation(self.root, timeout=999999)

    def test_complete_helper_syntax_matches_predecessor_and_publisher_is_inherited(self):
        # Equal syntax with distinct fixed module constants: no omitted checks.
        before = ast.parse(inspect.cleandoc(inspect.getsource(old.GitHubPersistence._required_admission_validation)))
        after = ast.parse(inspect.cleandoc(inspect.getsource(new.IsolatedRegressionPersistenceV2._required_admission_validation)))
        self.assertEqual(ast.dump(before), ast.dump(after))
        self.assertEqual(new.IsolatedRegressionPersistenceV2.__bases__, (old.GitHubPersistence,))
        self.assertEqual(new.IsolatedRegressionPersistenceV2.__dict__.keys() & {'persist', 'enable_auto_merge'}, set())
        self.assertEqual(new.POLICY_VERSION, 'isolated-admission-validation-budget-v2')
        self.assertTrue(new.implementation_identity().startswith('sha256:'))
        self.assertEqual(new.implementation_identity(), new.implementation_identity())

    def test_budget_cannot_extend_production_or_serialized_authority(self):
        calls = []
        publisher = new.IsolatedRegressionPersistenceV2(lambda *a, **k: calls.append(a))
        boundary = old.IsolatedAdmissionTestBoundary(self.temporary)
        native = boundary.authorize({'repository_root': str(self.root)})
        for engine, decision in ((SimpleNamespace(review_boundary=object()), native),
                (SimpleNamespace(review_boundary=boundary), SimpleNamespace(scope='isolated-test')),
                (SimpleNamespace(review_boundary=boundary), replace(native, scope='production'))):
            with self.subTest(decision=type(decision).__name__):
                result = publisher.publish_admission(engine, {}, 'unusable', decision, repository='invalid')
                self.assertEqual((result['status'], result['publication_phase']), ('blocked', 'preflight'))
                self.assertFalse(result['automatic_merge'])
        self.assertEqual(calls, [])

    def fixture(self):
        from test_automatic_update_publication import ExactPublicationTests
        fixture = ExactPublicationTests('runTest')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        engine, decision = fixture.write()
        return fixture, engine, decision

    def test_native_writer_publication_and_independent_local_readback(self):
        fixture, engine, decision = self.fixture()
        result = new.IsolatedRegressionPersistenceV2(fixture.transport).publish_admission(
            engine, fixture.plan, fixture.base, decision, repository='IDontFeelNone/MTG-Lab')
        self.assertEqual(result['status'], 'published', result)
        self.assertEqual(result['validation']['tests'], 1)
        readback = fixture.git('ls-remote', 'origin', 'refs/heads/' + engine.descriptor.destination_branch).split()[0]
        self.assertEqual(readback, result['head'])
        self.assertFalse(result['automatic_merge'])

    def test_timeout_blocks_native_publication_without_advancing_writer(self):
        fixture, engine, decision = self.fixture()
        before = old.admission_publication_inventory(engine, fixture.plan, fixture.base, decision)
        native_run = subprocess.run
        def timeout(command, **kwargs):
            if command == COMMAND:
                self.assertEqual(kwargs['timeout'], 7200)
                raise subprocess.TimeoutExpired(command, 7200)
            return native_run(command, **kwargs)
        with patch.object(new.subprocess, 'run', side_effect=timeout):
            result = new.IsolatedRegressionPersistenceV2(fixture.transport).publish_admission(
                engine, fixture.plan, fixture.base, decision, repository='IDontFeelNone/MTG-Lab')
        self.assertEqual((result['status'], result['publication_phase']), ('blocked', 'validation'))
        self.assertIn('timed out after 7200 seconds', result['error'])
        self.assertEqual(old.admission_publication_inventory(engine, fixture.plan, fixture.base, decision), before)
        self.assertEqual(fixture.git('rev-parse', 'HEAD').strip(), fixture.base)
        self.assertFalse(any('push' in c or c[0] == 'gh' for c in fixture.transport.calls))

    def test_exact_successors_and_all_predecessor_production_bytes(self):
        from storage_integrity_preservation import preceding_bytes as reviewed
        value = guard.ledger()
        for name, row in value['replacements'].items():
            raw = reviewed(name, (guard.ROOT / name).read_bytes())
            self.assertEqual(guard.pin(raw), row['new'])
            self.assertEqual(guard.pin(guard.preceding_bytes(name, raw)), row['old'])
            with self.assertRaises(AssertionError):guard.preceding_bytes(name, raw + b'foreign')
        from draw_access_preservation import is_addition
        for name in guard.ADDITIONS:self.assertTrue(is_addition(guard.ROOT / name))
        for name, pin in value['unchanged_production'].items():
            self.assertEqual(guard.pin(reviewed(name, (guard.ROOT / name).read_bytes())), pin, name)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'ledger';path.write_bytes(guard.LEDGER.read_bytes() + b' ')
            with patch.object(guard, 'LEDGER', path), self.assertRaises(AssertionError):guard.ledger()


if __name__ == '__main__':unittest.main()
