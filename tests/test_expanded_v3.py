"""Live, small disposable subprocess controls. Never invokes a publication."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import expanded_validation as gate
import fresh_discovery_policy as outer
from production_evidence import admission_validation_v3 as v3
from test_inputs_v3 import make_expanded

ROOT = Path(__file__).resolve().parents[1]
DRIVER = """
from pathlib import Path
import json
from production_evidence import admission_validation_v3 as v
result = v.IsolatedRegressionPersistenceV3._required_admission_validation(Path.cwd())
print(json.dumps(result))
"""
MODULE = """
import os, unittest, time
from pathlib import Path
calls = []
def setUpModule(): calls.append('module')
class Mini(unittest.TestCase):
    @classmethod
    def setUpClass(cls): calls.append('class')
    def test_a(self):
        self.assertEqual(calls, ['module','class'])
        calls.append('a')
        self.assertEqual(Path('proof.ignored').read_bytes(), b'required')
        self.assertNotIn('GH_TOKEN', os.environ)
        time.sleep(.003)
    def test_b(self):
        self.assertEqual(calls, ['module','class','a'])
        pass  # body
    @unittest.skip('fixture skip')
    def test_c(self): self.fail()
"""


class Execution(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = make_expanded(Path(tmp.name).resolve() / 'test')
        for name in v3.release.V3_FILES:
            dest = self.root / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            if dest.name.startswith('test_'):
                dest.write_text(MODULE)
            else:
                shutil.copyfile(ROOT/name, dest)
        self.log = self.root / '.git/catalog-admission-validation.log'
        self.probe = self.root / 'tests/test_probe.py'

    def run_probe(self, code='pass', *, success=False, serial=False, driver=DRIVER):
        self.probe.write_text(MODULE.replace('pass  # body', code))
        env = dict(os.environ, PYTHONPATH='src:tests', PYTHONDONTWRITEBYTECODE='1',
                   GH_TOKEN='fictional')
        if serial:
            # Only the disposable test installation has this CPU constraint.
            with (self.root / 'tests/fresh_discovery_policy.py').open('a') as stream:
                stream.write('\ndef capacity(): return 1\n')
        p = subprocess.run([sys.executable, '-c', driver], cwd=self.root, timeout=45,
                           capture_output=True, env=env)
        log = self.log.read_bytes() if self.log.exists() else b''
        self.assertEqual(p.returncode == 0, success, (p.stderr[-1200:], log[-1800:]))
        if success:
            result = json.loads(p.stdout)
            self.assertEqual(result['log_sha256'], hashlib.sha256(log).hexdigest())
            self.assertEqual(v3.release.v3_decode(v3.frame(log)), log)
            self.assertLess(result['suite_seconds'], result['elapsed_seconds'])
            self.assertEqual(result['tests'], len(list((self.root/'tests').glob('test_*.py'))) * 3)
            self.assertEqual(result['tests'], 3 * outer.verbose_skips(log))
            return result
        return log

    def test_live_accounting_and_fixture_order(self):
        parallel = self.run_probe(success=True)
        serial = self.run_probe(success=True, serial=True)
        self.assertEqual(serial['workers'], 1)
        self.assertEqual(serial['ids'], parallel['ids'])
        self.assertIn(parallel['workers'], range(1, 4))

    def test_loaded_implementation_is_worker_private(self):
        module = self.root / 'src/release_validation.py'
        before = (module.read_bytes(), module.stat().st_ctime_ns)
        self.run_probe("import release_validation as v; p = Path(v.__file__); "
                       "self.assertNotEqual(p.resolve(), Path('src/release_validation.py').resolve()); "
                       "original = p.read_bytes(); p.write_bytes(b'changed'); p.write_bytes(original)",
                       success=True)
        self.assertEqual((module.read_bytes(), module.stat().st_ctime_ns), before)
        self.assertIn(b'drift', self.run_probe(
            "import release_validation as v; Path(v.__file__).write_bytes(b'changed')"))

    def test_partial_cli_lines_cannot_obscure_test_outcomes(self):
        self.run_probe("os.write(1, b'{}'); os.write(2, b'unterminated')", success=True)
        raw = self.log.read_bytes()
        self.assertIn(b'{}unterminated\n', raw)
        self.assertIn(b'test_b (test_probe.Mini.test_b) ... ok\n', raw)

    def test_success_exit_without_receipt(self):
        for serial in (False, True):
            with self.subTest(serial=serial):
                self.assertIn(b'incomplete or inconsistent', self.run_probe('os._exit(0)', serial=serial))

    def test_worker_crash_and_teardown_failure(self):
        self.assertIn(b'failed with 8', self.run_probe('os._exit(8)'))
        self.assertIn(b'broken fixture', self.run_probe("self.addCleanup(self.fail, 'broken fixture')"))

    def test_mutate_then_restore_and_late_output(self):
        self.assertIn(b'inputs changed', self.run_probe(
            "p = Path('receipt'); p.write_bytes(b'changed'); p.write_bytes(b'untracked')"))
        self.assertIn(b'incomplete or inconsistent', self.run_probe(
            "import atexit; atexit.register(print, 'after completion')"))

    def test_drift_during_execution(self):
        self.assertIn(b'input', self.run_probe("Path('receipt').write_bytes(b'wrong')"))

    def test_discovery_drift_and_preflight_refusal(self):
        bad = self.root / 'tests/test_discovery.py'
        bad.write_text("from pathlib import Path\nPath('receipt').write_text('changed')\n")
        self.assertIn(b'input', self.run_probe())
        bad.unlink()
        driver = DRIVER.replace('result =', "import os; os.environ['MTGLAB_SYNTHETIC'] = 'configured'\nresult =")
        self.log.unlink()
        self.assertEqual(self.run_probe(driver=driver), b'')

    def test_interruption(self):
        self.assertIn(b'cancelled', self.run_probe(
            "import signal; os.kill(os.getppid(), signal.SIGTERM); time.sleep(10)"))

    def test_deadline_and_credential_boundaries(self):
        self.run_probe(driver=DRIVER.replace('result =', 'v.ADMISSION_VALIDATION_TIMEOUT_SECONDS = 0.01\nresult ='))
        for key in ('MTG_LAB_ADMISSION_OIDC', 'GH_TOKEN', 'GITHUB_TOKEN',
                    'ACTIONS_ID_TOKEN_REQUEST_URL', 'GIT_ASKPASS', 'PYTHONHOME'):
            self.assertNotIn(key, v3.environment('unused'))


class Bindings(unittest.TestCase):
    def test_invalid_plans(self):
        for shards in ([['a']], [['a'], ['a']], [['a', 'b'], ['b']],
                       [['a', 'c']], [[], ['a','b']]):
            with self.subTest(shards=shards), self.assertRaises(ValueError):
                gate.plans('n', 'policy', 'root', ['a', 'b'], shards)

    def test_substituted_completion(self):
        args = ['n', 'policy', 'root', ['a', 'b'], [['a'], ['b']]]
        required, other = gate.plans(*args)
        data = b'test_a ... ok\n'
        receipt = json.dumps([required, 0, 1, hashlib.sha256(data).hexdigest()]).encode()
        self.assertEqual(outer.verify(receipt, required, 1, data, bound=True), 0)
        for invalid in [other] + [gate.plans(*args[:i], 'stale', *args[i+1:])[0] for i in range(3)]:
            with self.assertRaises(ValueError):
                outer.verify(receipt, invalid, 1, data, bound=True)
        for raw in (b'', receipt[:-1], receipt + receipt, b'{"success":true}'):
            with self.assertRaises(ValueError):
                outer.verify(raw, required, 1, data, bound=True)
        with self.assertRaises(ValueError):
            outer.verify(receipt, required, 1, data+b'late', bound=True)
        with self.assertRaises(v3.EvidenceError):
            v3.check_completion(data, receipt, 'stale', 'policy')
