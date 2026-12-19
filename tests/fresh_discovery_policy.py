"""Bounded outer unittest discovery. Every case runs freshly, with no result cache.

Only the full, clean Git checkout is eligible for outer worker replicas.
Expanded validation shares scheduling and timing primitives, never the
outer catalog, Git replication procedure, or completed results.
"""
import base64
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
POLICY = 'fresh-module-discovery-v1'
COMMAND = [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_*.py', '-v']
GIB = 1024 ** 3


class Unsupported(Exception):
    """Pre-execution uncertainty selects original full serial discovery."""


def capacity():
    """Conservative Linux-only limit, also respecting the current cgroup."""
    if sys.platform != 'linux' or not hasattr(os, 'sched_getaffinity'):
        return 1
    try:
        return linux_capacity()
    except (OSError, ValueError, IndexError, TypeError, ZeroDivisionError):
        return 1


def linux_capacity():
    cpus = len(os.sched_getaffinity(0))
    memory = int(re.search(r'MemAvailable:\s+(\d+)', Path('/proc/meminfo').read_text())[1]) * 1024
    hierarchy = Path('/sys/fs/cgroup')
    entry = Path('/proc/self/cgroup').read_text().strip()
    if not entry.startswith('0::/') or '\n' in entry:
        return 1
    group = (hierarchy / entry[4:]).resolve()
    if not group.is_relative_to(hierarchy) or not group.is_dir():
        return 1
    while True:
        # A native unified root can lack controller limit files. A container's
        # visible root may itself be limited. Check all visible ancestors.
        if (group / 'cpu.max').exists():
            quota, period = (group / 'cpu.max').read_text().split()
            if quota != 'max':
                cpus = min(cpus, int(quota) // int(period))
        for key in ('memory', 'pids'):
            limit = group / (key + '.max')
            if limit.exists() and (high := limit.read_text().strip()) != 'max':
                free = int(high) - int((group / (key + '.current')).read_text())
                if key == 'memory':
                    memory = min(memory, free)
                elif free < 256:
                    return 1
        if group == hierarchy:
            break
        group = group.parent
    if shutil.disk_usage(tempfile.gettempdir()).free < 3 * GIB:
        return 1
    return max(1, min(3, cpus, memory // (3 * GIB)))


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.PIPE, timeout=90)


def snapshot(root):
    """Read current bytes, including ignored inputs. No timestamp-based equivalence."""
    head = git(root, 'rev-parse', 'HEAD').decode().strip()
    tree = git(root, 'rev-parse', 'HEAD^{tree}').decode().strip()
    if git(root, 'status', '--porcelain', '--untracked-files=all'):
        raise Unsupported('working tree is not clean')
    tracked = set(git(root, 'ls-files', '-z').decode().split('\0')[:-1])
    files = {}
    for path in root.iterdir():
        if path.name == '.git':
            continue
        for item in (path, *path.rglob('*')) if path.is_dir() else (path,):
            if item.is_symlink():
                raise Unsupported('symlink in input tree')
            if item.is_dir():
                continue
            name = item.relative_to(root).as_posix()
            if name not in tracked and item.parent.name == '__pycache__' and item.suffix == '.pyc':
                continue  # fresh interpreter cache outside each new replica
            if name not in tracked or not item.is_file():
                raise Unsupported('additional input')
            files[name] = [item.stat().st_mode & 0o111, hashlib.sha256(item.read_bytes()).hexdigest()]
    if tracked != files.keys():
        raise Unsupported('missing input')
    return head, tree, fingerprint(files)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def discover():
    loader = unittest.TestLoader()
    suite = loader.discover('tests', pattern='test_*.py')
    if loader.errors:
        raise Unsupported('discovery error')

    def flatten(node):
        if type(node) is unittest.TestSuite:
            for child in node:
                yield from flatten(child)
        elif isinstance(node, unittest.TestCase):
            yield node
        else:
            raise Unsupported('custom suite requires serial discovery')

    cases = list(flatten(suite))
    ids = [case.id() for case in cases]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError('empty or duplicate discovery')
    if any(getattr(case, '__unittest_expecting_failure__', False) or
           getattr(getattr(case, case._testMethodName), '__unittest_expecting_failure__', False)
           for case in cases):
        raise Unsupported('expected failure requires standard reporting')
    return cases


# Integer seconds, rounded from the full #278 / #279 outer timing reports.
# Additional long-tail estimates use the #272 serial timings.  These are
# versioned scheduling hints only. No runtime file or caller supplies them.
SCHEDULE = 'measured-module-v3'
WEIGHTS = {
    'test_market_watchlist_pilot': 1200,
    'test_candidate_snapshot_v3': 600,
    'test_candidate_snapshot_v2': 550,
    'test_private_factual_candidate': 510,
    'test_card_rules_reasoning': 480,
    'test_proposed_spell_packet_authoring': 400,
    'test_mana_context_cli': 370,
    'test_market_watchlist_production_boundary': 200,
    'test_collection_audit_pilot': 180,
    'test_automatic_update_publication': 180,
    'test_mana_context_reassessment': 175,
    'test_mana_behavior': 175,
    'test_market_record_checkout': 165,
    'test_proposed_spell_conditions': 125,
    'test_market_recurring': 120,
    'test_proposed_spell_sensitivity': 120,
    'test_proposed_spell_packet_analysis': 110,
    'test_mana_ability_direct_dependency_design': 105,
    'test_writer_expanded_catalog': 100,
    'test_role_comparison_public_compatibility': 100,
    'test_proposed_spell_compound': 95,
    'test_mb2_reference_packet': 90,
    'test_gameplay_rules_bounded_mana_ability_projection': 85,
    'test_card_acquisition_pilot': 85,
}
# The actual writer expansion exercises profile refusals instead of the
# ordinary positive CLI loops. Both classes still execute every test.
EXPANDED = {'test_card_rules_reasoning': 12, 'test_mana_context_cli': 12}


def modules(cases):
    groups = {}
    for case in cases:
        groups.setdefault(type(case).__module__, []).append(case)
    return groups


def estimates(groups, expanded):
    weights = WEIGHTS | EXPANDED if expanded else WEIGHTS
    return {name: weights.get(name, max(2, min(len(group), 24)))
            for name, group in groups.items()}


def partition(cases, width, *, expanded=False):
    """Longest estimated work first for placement only. Preserve execution order."""
    cases = list(cases)
    if len({case.id() for case in cases}) != len(cases):
        raise ValueError("duplicate discovery identity")
    groups = modules(cases)
    if type(width) is not int or not 2 <= width <= min(len(groups), 3):
        raise Unsupported('insufficient independent workers or modules')
    costs = estimates(groups, expanded)
    loads = [0] * width
    owner = {}
    original = 'test_current_catalog_validation' if expanded else None
    for name in sorted(groups, key=lambda m: (m != original, -costs[m], m)):
        index = loads.index(min(loads))
        owner[name] = index
        loads[index] += costs[name]
    # Preserve each fixture boundary. Reappearing disjoint modules could
    # silently coalesce their setup/teardown if an intervening group moves.
    last = None
    seen = set()
    shards = [[] for _ in range(width)]
    for case in cases:
        name = type(case).__module__
        if name != last and name in seen:
            raise Unsupported('noncontiguous module needs serial fixtures')
        last = name
        seen.add(name)
        shards[owner[name]].append(case)
    return shards


class TimedSuite(unittest.TestSuite):
    """Observe the native module transition, including final class cleanup."""

    def _handleModuleTearDown(self, result):
        name = self._get_previous_module(result)
        super()._handleModuleTearDown(result)
        now = time.monotonic()
        if name is not None:
            result.module_seconds[name] = now - self.boundary
        self.boundary = now


def run_selected(cases, result):
    result.module_seconds = {}
    suite = TimedSuite(cases)
    suite.boundary = time.monotonic()
    suite.run(result)


def worker_metrics(index, selected, result, *, expanded=False):
    """Recover each time by first-seen module in the verified assignment."""
    import resource
    groups = modules(selected)
    if list(result.module_seconds) != list(groups):
        raise ValueError('missing module timing boundary')
    slowest = sorted(result.timings.items(), key=lambda pair: -pair[1])[:5]
    usage = [resource.getrusage(who) for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    return dict(worker=index, schedule=SCHEDULE, catalog='expanded' if expanded else 'outer',
                assignment=fingerprint([c.id() for c in selected]),
                estimated_seconds=sum(estimates(groups, expanded).values()),
                slowest_modules_seconds={name: round(seconds, 3) for name, seconds in slowest},
                modules=fingerprint(list(groups)),
                module_ms=[round(result.module_seconds[name] * 1000) for name in groups],
                user_seconds=round(sum(x.ru_utime for x in usage), 3),
                system_seconds=round(sum(x.ru_stime for x in usage), 3),
                peak_kib=max(x.ru_maxrss for x in usage))


def pressure():
    """Instantaneous samples, distinct from process lifetime high-water marks."""
    samples = dict(disk_free=shutil.disk_usage(tempfile.gettempdir()).free)
    try:
        group = Path('/sys/fs/cgroup') / Path('/proc/self/cgroup').read_text().strip()[4:]
        if group.resolve().is_relative_to('/sys/fs/cgroup'):
            for key in ('memory.current', 'pids.current'):
                samples[key] = int((group / key).read_text())
    except (OSError, ValueError):
        pass
    return samples


class Observed(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.completed = []
        self.timings = {}

    def startTest(self, test):
        super().startTest(test)
        self.started = time.monotonic()

    def stopTest(self, test):
        module = type(test).__module__
        self.timings[module] = self.timings.get(module, 0) + time.monotonic() - self.started
        super().stopTest(test)

    def addSuccess(self, test):
        super().addSuccess(test)
        self.completed.append(test.id())

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.completed.append(test.id())


def plan(nonce, identity, ids, expected):
    if (not expected or len(ids) != len(set(ids)) or len(expected) != len(set(expected))
            or not set(expected) <= set(ids)):
        raise ValueError('invalid discovery inventory')
    return fingerprint([POLICY, SCHEDULE, nonce, identity, ids, expected])


def worker(fd, width, index, nonce, required):
    os.set_inheritable(fd, False)
    cases = discover()
    selected = partition(cases, width)[index]
    ids = [case.id() for case in cases]
    identity = snapshot(ROOT)
    if required != plan(nonce, identity, ids, [c.id() for c in selected]):
        raise ValueError('worker discovery or input drift')
    result = Observed(unittest.runner._WritelnDecorator(sys.stderr), True, 2)
    result.startTestRun()
    try:
        run_selected(selected, result)
    finally:
        result.stopTestRun()
    result.printErrors()
    if not result.wasSuccessful() or result.testsRun != len(selected):
        print('Worker failed:', len(result.failures), 'failures,', len(result.errors), 'errors', file=sys.stderr)
        return 1
    print(json.dumps(worker_metrics(index, selected, result)), flush=True)
    sys.stderr.flush()
    # Bind the live receipt to the exact outcome and timing stream. pread
    # leaves the shared temporary log offset intact for the parent.
    data = os.pread(1, os.fstat(1).st_size, 0)
    receipt = [plan(nonce, identity, ids, result.completed), len(result.skipped),
               result.testsRun, hashlib.sha256(data).hexdigest()]
    os.write(fd, json.dumps(receipt).encode())
    return 0


# Only ordinary single-line successes are eligible. Keep skips, reasons,
# failures, interleaved diagnostics, timings and both summaries in plain text.
# Frame the complete verified transcript, including its discovery bindings.
MARKER = b'outer-ok-v1 '
PASSES = re.compile(rb'(?:^test_\w+ \(test_\w+(?:\.\w+)+\) \.\.\. ok\r?\n){1,32}', re.M)
MAX_PAYLOAD = 3072
MAX_VERBOSE = 16 * 1024 * 1024  # bound offline decompression only


def compact_log(raw):
    """Lossless display encoding. Never used to decide whether a test passed."""
    if len(raw) < 16384 or len(raw) > MAX_VERBOSE:
        return raw
    if MARKER in raw:
        raise ValueError('reserved outer log marker')
    chunks = 0

    def pack(match):
        nonlocal chunks
        rows = match[0]
        payload = base64.b64encode(zlib.compress(rows, 9))
        if len(payload) > MAX_PAYLOAD or len(payload) + 32 >= len(rows):
            return rows
        chunks += 1
        return MARKER + b'%d %s\n' % (chunks, payload)

    body = PASSES.sub(pack, raw)
    header = b'%d %s %s\n' % (chunks, hashlib.sha256(raw).hexdigest().encode(),
                              hashlib.sha256(body).hexdigest().encode())
    framed = MARKER + b'begin ' + header + body + MARKER + b'end\n'
    if not chunks or len(framed) >= len(raw):
        return raw
    if expand_log(framed) != raw:
        raise ValueError('outer log round trip failed')
    return framed


def expand_log(log):
    """Restore one compact local or hosted transcript for offline inspection.

    Check framing, transport bytes and exact restored bytes. These checksums
    are not signatures. Independently compare the original discovery summary,
    inventory and checkout with the expected run before accepting evidence.
    """
    if re.search(rb'^\d{4}-\S+Z ' + MARKER + rb'begin ', log, re.M):
        log = re.sub(rb'^\d{4}-\S+Z ', b'', log, flags=re.M)
    before, begin, rest = log.partition(MARKER + b'begin ')
    header, _, rest = rest.partition(b'\n')
    body, end, after = rest.partition(MARKER + b'end\n')
    if (not begin or not end or MARKER in before or MARKER in after
            or (before and not before.endswith(b'\n'))
            or not re.fullmatch(rb'[1-9]\d{0,6} [a-f0-9]{64} [a-f0-9]{64}', header)):
        raise ValueError('invalid or incomplete outer log frame')
    count, original, encoded = header.split()
    if len(body) > MAX_VERBOSE or hashlib.sha256(body).hexdigest().encode() != encoded:
        raise ValueError('damaged outer log')
    raw = bytearray()
    chunks = 0
    for line in io.BytesIO(body):
        if line.startswith(MARKER):
            chunks += 1
            prefix = MARKER + b'%d ' % chunks
            payload = line[len(prefix):-1]
            if not line.startswith(prefix) or not line.endswith(b'\n') or len(payload) > MAX_PAYLOAD:
                raise ValueError('invalid outer log chunk')
            decoder = zlib.decompressobj()
            try:
                compressed = base64.b64decode(payload, validate=True)
                if base64.b64encode(compressed) != payload:
                    raise ValueError('noncanonical outer log encoding')
                line = decoder.decompress(compressed, MAX_VERBOSE - len(raw) + 1)
            except zlib.error as error:
                raise ValueError('invalid outer log compression') from error
            if not decoder.eof or decoder.unused_data or not PASSES.fullmatch(line):
                raise ValueError('invalid outer log content')
        raw.extend(line)
        if len(raw) > MAX_VERBOSE:
            raise ValueError('outer log too large')
    if chunks != int(count) or hashlib.sha256(raw).hexdigest().encode() != original:
        raise ValueError('inconsistent outer log')
    return before + raw + after


def emit(raw):
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()


def verbose_skips(log):
    return len(re.findall(rb'^.* \.\.\. skipped [^\r\n]+$', log, re.M))


def verify(raw, required, count, log, *, bound=False):
    skips = verbose_skips(log)
    expected = [required, skips, count]
    if bound:
        expected.append(hashlib.sha256(log).hexdigest())
    if not count or skips > count or raw != json.dumps(expected).encode():
        raise ValueError('incomplete or inconsistent live execution')
    return skips


def replica(root, directory, identity):
    work = directory / 'checkout'
    # No hardlinks, shared Git metadata or checkout credentials.
    git(root, 'clone', '--quiet', '--no-local', '--no-checkout', '--single-branch', '--', str(root), str(work))
    git(work, 'checkout', '--quiet', '--detach', identity[0])
    if snapshot(work) != identity:
        raise ValueError('checkout input drift')
    return work


def reap(children):
    """Wait for the actual launch PIDs and drain adopted Git descendants."""
    finished = {}
    while True:
        try:
            pid, status = os.wait()
        except ChildProcessError:
            break
        if pid in children and children[pid].returncode is None:
            children[pid].returncode = os.waitstatus_to_exitcode(status)
            finished[pid] = time.monotonic()
            if len(children) > 1:
                print('Outer workers remaining', len(children) - len(finished), flush=True)
    if len(finished) != len(children):
        raise RuntimeError('lost worker status')
    return finished


def terminate(children):
    for pid, proc in children.items():
        if proc.returncode is None:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    for proc in children.values():
        proc.wait()


class SerialResult(Observed):
    """Also account for expected failures, which select serial execution."""

    def stopTestRun(self):
        super().stopTestRun()
        if self.wasSuccessful() and (self.testsRun != len(self.discovered)
                                     or self.completed != self.discovered):
            raise ValueError('unresolved serial test identities')

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.completed.append(test.id())


def serial_ids(node):
    if isinstance(node, unittest.TestCase):
        yield node.id()
    else:
        for child in node:
            yield from serial_ids(child)


class SerialRunner(unittest.TextTestRunner):
    resultclass = SerialResult

    def _makeResult(self):
        result = super()._makeResult()
        result.discovered = self.ids
        return result

    def run(self, suite):
        # Inspect the original suite before unittest consumes it. Keep the
        # original suite, discovery order and fixture hooks for execution.
        self.ids = list(serial_ids(suite))
        if (not self.ids or len(set(self.ids)) != len(self.ids)
                or len(self.ids) != suite.countTestCases()):
            raise ValueError('invalid serial discovery inventory')
        return super().run(suite)


def serial_worker(nonce):
    # Keep the anonymous completion stream separate from both test output
    # streams, including writes to fd 1 by subprocesses.
    with os.fdopen(os.dup(1), 'wb') as completion:
        os.dup2(2, 1)

        program = unittest.main(module=None, argv=COMMAND[2:], testRunner=SerialRunner, exit=False)
        result = program.result
        if not result.wasSuccessful():
            return 1
        digest = fingerprint(result.discovered)
        receipt = [nonce, digest, len(result.skipped), result.testsRun, len(result.expectedFailures)]
        completion.write(json.dumps(receipt).encode())
    return 0


SERIAL = """import os, sys
sys.path[0] = os.getcwd()
sys.path.insert(0, os.path.abspath('tests'))
from fresh_discovery_policy import COMMAND, serial_worker
nonce = sys.argv.pop()
sys.argv = COMMAND[2:]
sys.exit(serial_worker(nonce))
"""


def test_env():
    blocked = {'GH_TOKEN', 'GITHUB_TOKEN', 'INPUT_GITHUB_TOKEN', 'MTG_LAB_ADMISSION_OIDC',
               'ACTIONS_ID_TOKEN_REQUEST_TOKEN', 'ACTIONS_ID_TOKEN_REQUEST_URL'}
    return {name: value for name, value in os.environ.items() if name not in blocked}


def serial():
    nonce = secrets.token_hex(32)
    with tempfile.TemporaryFile() as completion, tempfile.TemporaryFile() as log:
        proc = subprocess.Popen([sys.executable, '-c', SERIAL, nonce], stdout=completion, stderr=log, env=test_env(),
                                start_new_session=(sys.platform == 'linux'))
        if sys.platform == 'linux':
            try:
                reap({proc.pid: proc})
            finally:
                terminate({proc.pid: proc})
        else:
            with proc:
                proc.wait()
        log.seek(0)
        raw = log.read()
        completion.seek(0)
        try:
            token, digest, skipped, count, expected = json.loads(completion.read(513))
            summaries = re.findall(rb'^Ran (\d+) tests? in [\d.]+s\r?$', raw, re.M)
            if (proc.returncode or not all(type(n) is int and n >= 0 for n in (count, skipped, expected))
                    or not count or skipped + expected > count
                    or not re.fullmatch('[0-9a-f]{64}', digest)
                    or token != nonce or skipped != verbose_skips(raw)
                    or summaries != [str(count).encode()]):
                raise ValueError('serial execution mismatch')
        except (ValueError, TypeError):
            emit(raw)
            print('Unresolved serial discovery, exit', proc.returncode, file=sys.stderr)
            return 1
        summary = dict(policy=POLICY, mode='serial', ids=digest, discovered=count,
                       executed=count-skipped, skipped=skipped, expected_failures=expected,
                       reused=0, failures=0, errors=0, unresolved=0)
        emit(compact_log(raw + json.dumps(summary).encode() + b'\n'))
        return 0


WORKER = """import os, sys
sys.path[0] = os.getcwd()
sys.path.insert(0, os.path.abspath('tests'))
from fresh_discovery_policy import worker
sys.exit(worker(*map(int, sys.argv[1:4]), *sys.argv[4:]))
"""


def execute(shards, roots, identity, started, cases):
    import resource
    children = {}
    streams = []
    logs = []
    nonce = secrets.token_hex(32)
    ids = [case.id() for case in cases]
    assignments = [[case.id() for case in group] for group in shards]
    if len(roots) != len(shards) or sorted(ids) != sorted(test for group in assignments for test in group):
        raise ValueError('missing or repeated assignment')
    plans = [plan(nonce, identity, ids, group) for group in assignments]
    opening = pressure()
    launched = time.monotonic()
    try:
        for index, root in enumerate(roots):
            temp = root.parent / 'tmp'
            temp.mkdir()
            env = dict(test_env(), PYTHONPATH='src', TMPDIR=str(temp), PYTHONUNBUFFERED='1',
                       PYTHONPYCACHEPREFIX=str(root.parent / 'bytecode'))
            if 'GITHUB_WORKSPACE' in env:
                env['GITHUB_WORKSPACE'] = str(root)
            rd, wr = os.pipe()
            log = tempfile.TemporaryFile(dir=root.parent)
            streams.append((rd, log))
            try:
                proc = subprocess.Popen([sys.executable, '-c', WORKER, str(wr), str(len(roots)),
                                         str(index), nonce, plans[index]], cwd=root, env=env,
                                        stdout=log, stderr=subprocess.STDOUT,
                                        start_new_session=True, pass_fds=(wr,))
                children[proc.pid] = proc
            finally:
                os.close(wr)
        finished = reap(children)
        checked = time.monotonic()
        details = []
        skipped = 0
        for proc, (rd, log), group, required in zip(children.values(), streams, assignments, plans, strict=True):
            log.seek(0)
            raw = log.read()
            logs.append(raw)
            os.set_blocking(rd, False)
            try:
                if proc.returncode:
                    raise ValueError('worker failed')
                skipped += verify(os.read(rd, 513), required, len(group), raw, bound=True)
            except (ValueError, BlockingIOError):
                print('Unresolved worker, exit', proc.returncode, 'assigned', len(group), flush=True)
                continue
            details.append(dict(count=len(group), exit=proc.returncode,
                                assignment=fingerprint(group),
                                seconds=round(finished[proc.pid] - launched, 3)))
        if len(details) != len(roots):
            raise RuntimeError('fresh discovery failed or interrupted')
        if snapshot(ROOT) != identity or any(snapshot(path) != identity for path in roots):
            raise RuntimeError('validation input drift')
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        summary = dict(policy=POLICY, schedule=SCHEDULE, pressure=[opening, pressure()],
                       head=identity[0], tree=identity[1], inputs=identity[2],
                       ids=fingerprint(ids), workers=details, discovered=len(ids),
                       executed=len(ids)-skipped, reused=0, skipped=skipped,
                       failures=0, errors=0, unresolved=0,
                       setup_seconds=round(launched-started, 3),
                       check_seconds=round(time.monotonic()-checked, 3),
                       child_cpu_seconds=round(usage.ru_utime+usage.ru_stime, 3),
                       max_child_kib=usage.ru_maxrss)
        outcome = 'OK'+(' (skipped=%d)' % skipped if skipped else '')
        footer = '%s\nRan %d tests in %.3fs\n\n%s\n' % (
            json.dumps(summary), len(ids), time.monotonic()-started, outcome)
        encoded = compact_log(b''.join(logs) + footer.encode())
        logs.clear()
        emit(encoded)
    finally:
        terminate(children)
        for rd, log in streams:
            os.close(rd)
            log.close()
        for raw in logs:
            emit(raw)


def main():
    if Path.cwd().resolve() != ROOT or len(sys.argv) != 1:
        raise ValueError('run from checkout root without arguments')
    sys.path.insert(0, str(ROOT))
    started = time.monotonic()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    subreaper = sys.platform == 'linux' and ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) == 0
    with tempfile.TemporaryDirectory(prefix='outer-validation-') as tmp:
        try:
            width = capacity()
            if (not subreaper or width < 2 or os.environ.get('PYTHONPATH') != 'src'
                    or any(k.startswith(('MTGLAB_', 'MTG_LAB_', 'GIT_')) and k != 'GIT_PAGER'
                           for k in os.environ)):
                raise Unsupported('environment requires serial discovery')
            identity = snapshot(ROOT)
            cases = discover()
            shards = partition(cases, width)
            roots = [replica(ROOT, Path(tmp) / str(i), identity) for i in range(width)]
        except (Unsupported, OSError, subprocess.SubprocessError) as error:
            print('Full serial discovery:', type(error).__name__, flush=True)
            return serial()
        print('Fresh outer discovery', len(cases), 'cases in', width, 'private checkouts', flush=True)
        execute(shards, roots, identity, started, cases)
    return 0


if __name__ == '__main__':
    sys.exit(main())
