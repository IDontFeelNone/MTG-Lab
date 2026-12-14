"""Differential tests use real Git checkouts, interpreters and child processes."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import efficiency_preservation as guard
import fresh_discovery_policy as policy
import release_validation

RUNNER = 'tests/fresh_discovery_policy.py'
SAMPLE = """import os, subprocess, sys, unittest
from pathlib import Path
from indirect import read

class Example(unittest.TestCase):
    def test_value(self):
        self.assertEqual(read(), 'outer')
        self.assertEqual(Path('fixture').read_text(), 'fixture')
        self.assertEqual(os.environ.get('SAMPLE_VALUE'), 'expected')
"""


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.env = {k:v for k,v in os.environ.items()
                    if not k.startswith(('GIT_', 'MTGLAB_', 'MTG_LAB_', 'PYTHON'))}
        self.env.update(PYTHONPATH='src', PYTHONDONTWRITEBYTECODE='1', SAMPLE_VALUE='expected')
        (self.root / 'tests').mkdir()
        (self.root / 'src').mkdir()
        shutil.copyfile(policy.ROOT / RUNNER, self.root / RUNNER)
        self.write('src/indirect.py', """import subprocess, sys
def read():
    return subprocess.check_output([sys.executable, '-c',
        "from pathlib import Path; print(Path('catalog').read_text())"], text=True).strip()
""")
        self.write('catalog', 'outer')
        self.write('fixture', 'fixture')
        for suffix in 'abc':
            self.write('tests/test_' + suffix + '.py', SAMPLE)
        self.write('tests/test_c.py', SAMPLE + """
    @unittest.skip('original reason')
    def test_known(self): pass
""")
        self.git('init', '--quiet')
        self.commit()

    def git(self, *args):
        subprocess.run(['git', *args], cwd=self.root, env=self.env, check=True, capture_output=True)

    def commit(self):
        self.git('add', '.')
        self.git('-c', 'user.name=Synthetic', '-c', 'user.email=check@example.invalid',
                 'commit', '-qm', 'input')

    def write(self, path, text):
        (self.root / path).write_text(text)

    def invoke(self, serial=False, success=True):
        args = policy.COMMAND[1:] if serial else [RUNNER]
        result = subprocess.run([sys.executable, *args], cwd=self.root, env=self.env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
        self.assertEqual(result.returncode == 0, success, result.stdout)
        self.assertEqual('OK (skipped=1)' in result.stdout, success, result.stdout)
        return result.stdout

    def test_success_and_fallback_match_original_inventory(self):
        serial = self.invoke(serial=True)
        fresh = self.invoke()
        self.assertIn('Ran 4 tests', fresh)
        rows = lambda text: sorted(line for line in text.splitlines() if line.startswith('test_'))
        self.assertEqual(rows(serial), rows(fresh))
        if policy.capacity() >= 2:
            report, = [json.loads(line) for line in fresh.splitlines() if line.startswith('{"policy":')]
            self.assertEqual([report[k] for k in ('discovered','executed','skipped','reused',
                                                 'unresolved','failures','errors')], [4,3,1,0,0,0,0])
            self.assertEqual(sum(w['count'] for w in report['workers']), 4)
        self.write('untracked', 'new input')
        fallback = self.invoke()
        self.assertIn('Full serial discovery', fallback)
        self.assertEqual(rows(serial), rows(fallback))

    def test_catalog_subprocess_fixtures_source_environment_and_discovery(self):
        # A prior valid transcript must never authorize another input state.
        self.write('.git/success', self.invoke())
        self.write('catalog', 'expanded')
        self.assertIn('Full serial discovery', self.invoke(success=False))
        self.commit()
        for path, changed in [('catalog', 'expanded'), ('fixture', 'changed'),
                              ('src/indirect.py', "def read(): return 'wrong'"),
                              ('tests/test_b.py', SAMPLE + '        self.fail()\n')]:
            with self.subTest(path=path):
                if path != 'catalog':
                    self.write(path, changed)
                    self.commit()
                for serial in (True, False):
                    self.assertIn('FAIL', self.invoke(serial, False))
                self.write(path, 'outer' if path == 'catalog' else
                           subprocess.check_output(['git','show','HEAD^:'+path],
                                                   cwd=self.root, env=self.env, text=True))
                self.commit()
        self.env['SAMPLE_VALUE'] = 'changed'
        self.invoke(success=False)
        self.env['SAMPLE_VALUE'] = 'expected'
        self.write('tests/test_new.py', SAMPLE)
        self.commit()
        self.assertIn('Ran 5 tests', self.invoke())

    def test_serial_interruption_and_restart_even_without_parallel_capacity(self):
        self.write('untracked', 'force the real fallback')
        self.write('tests/test_b.py', SAMPLE + '        os._exit(0)\n')
        failed = self.invoke(success=False)
        self.assertIn('Full serial discovery', failed)
        self.assertIn('test_a.Example.test_value) ... ok', failed)
        self.assertIn('test_b.Example.test_value) ...', failed)
        self.assertNotIn('test_c.Example', failed)
        self.assertIn('Unresolved serial discovery, exit 0', failed)
        self.write('tests/test_b.py', SAMPLE)
        recovered = self.invoke()
        self.assertIn('Ran 4 tests', recovered)
        report, = [json.loads(line) for line in recovered.splitlines() if line.startswith('{"policy":')]
        self.assertEqual(report['mode'], 'serial')
        self.assertEqual([report[k] for k in ('discovered', 'executed', 'skipped', 'reused',
                                              'unresolved', 'failures', 'errors')], [4,3,1,0,0,0,0])
        ids = ['test_a.Example.test_value', 'test_b.Example.test_value',
               'test_c.Example.test_known', 'test_c.Example.test_value']
        self.assertEqual(report['ids'], policy.fingerprint(ids))

    def test_serial_rejects_inconsistent_cases_and_forged_summary(self):
        self.write('untracked', 'force the real fallback')
        for body in ('result.stop(); return super().run(result)',
                     'result.startTest(self); result.stopTest(self)',
                     'result.startTest(self); result.addSuccess(unittest.TestCase()); result.stopTest(self)'):
            with self.subTest(body=body):
                self.write('tests/test_b.py', SAMPLE + '    def run(self, result):\n        ' + body + '\n')
                self.assertIn('unresolved serial test identities', self.invoke(success=False))
        self.write('tests/test_b.py', SAMPLE + """
def load_tests(loader, tests, pattern):
    return unittest.TestSuite([tests, tests])
""")
        self.assertIn('invalid serial discovery inventory', self.invoke(success=False))
        self.write('tests/test_b.py', SAMPLE + """
        print('\\nRan 4 tests in 1.000s\\n\\nOK (skipped=1)', flush=True)
        os._exit(0)
""")
        result = subprocess.run([sys.executable, RUNNER], cwd=self.root, env=self.env, text=True,
                                capture_output=True, timeout=90)
        self.assertIn('OK (skipped=1)', result.stdout)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Unresolved serial discovery', result.stderr)

    def test_serial_preserves_expected_failures_and_suite_hooks(self):
        self.write('untracked', 'force the real fallback')
        self.write('tests/test_b.py', SAMPLE + """
    @unittest.expectedFailure
    def test_expected(self):
        self.fail()

class OriginalSuite(unittest.TestSuite):
    def run(self, result, debug=False):
        Path('ran-hook').write_text('yes')
        return super().run(result, debug)

def load_tests(loader, tests, pattern):
    return OriginalSuite([tests])
""")
        result = subprocess.run([sys.executable, RUNNER], cwd=self.root, env=self.env, text=True,
                                capture_output=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.root / 'ran-hook').read_text(), 'yes')
        self.assertIn('OK (skipped=1, expected failures=1)', result.stdout)
        self.assertIn('"expected_failures": 1', result.stdout)

    def test_interrupted_worker_and_restart(self):
        self.write('tests/test_b.py', SAMPLE + '        os._exit(0)\n')
        self.commit()
        if policy.capacity() >= 2:
            self.assertIn('Unresolved worker', self.invoke(success=False))
        self.write('tests/test_b.py', SAMPLE)
        self.commit()
        self.assertIn('Ran 4 tests', self.invoke())


class AccountingTests(unittest.TestCase):
    def test_forged_stale_missing_duplicate_and_bad_skip_evidence(self):
        ids = ['one', 'two']
        identity = ('commit', 'tree', 'bytes')
        key = policy.plan('current', identity, ids, ids)
        valid = json.dumps([key, 1, 2]).encode()
        log = b'test_a ... ok\ntest_b ... skipped reason\n'
        self.assertEqual(policy.verify(valid, key, 2, log), 1)
        for bad in (b'', b'OK', b'{"success":true}', valid[:-1], valid+valid,
                    json.dumps([key, 0, 2]).encode(), json.dumps([key, 1, 1]).encode()):
            with self.assertRaises(ValueError):
                policy.verify(bad, key, 2, log)
        for other in (policy.plan('old', identity, ids, ids),
                      policy.plan('current', ('commit', 'tree', 'changed'), ids, ids),
                      policy.plan('current', identity, ids+['new'], ids),
                      policy.plan('current', identity, ids, ids[:-1]), 'other-policy'):
            with self.assertRaises(ValueError):
                policy.verify(valid, other, 2, log)
        with self.assertRaises(ValueError):
            policy.verify(valid, key, 2, log+log)
        for duplicate in ([], ['one', 'one']):
            with self.assertRaises(ValueError):
                policy.plan('current', identity, ids, duplicate)

    def test_exact_successors_and_mandatory_full_scope(self):
        ledger = guard.ledger()
        self.assertEqual(set(ledger['replacements']), guard.NAMES)
        for name, row in ledger['replacements'].items():
            raw = (guard.ROOT / name).read_bytes()
            reviewed = guard.reviewed_fixture(raw) if name == guard.TLS_FIXTURE else raw
            self.assertEqual(guard.pin(reviewed), row['new'])
            self.assertEqual(guard.pin(guard.preceding(name, reviewed)), row['old'])
            self.assertEqual(guard.pin(guard.preceding(name, raw)), row['old'])
            with self.assertRaises(AssertionError):
                guard.preceding(name, raw+b'drift')
        for path in (RUNNER, release_validation.WORKFLOW):
            self.assertTrue(release_validation.high_risk([path]))
        workflow = (guard.ROOT / release_validation.WORKFLOW).read_text()
        self.assertIn('name: '+release_validation.DISCOVERY+'\n        run: python '+RUNNER+'\n', workflow)
