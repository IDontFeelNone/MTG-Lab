"""Fresh discovery on the live disposable catalog, one deadline for all children."""
import collections
import contextlib
import ctypes
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

import expanded_inputs as inputs
import fresh_discovery_policy as outer
from production_evidence import admission_validation_v3 as admission


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def runtime():
    return dict(python=sys.version, interpreter=sys.executable,
                dependencies={d: importlib.metadata.version(d)
                              for d in ('jsonschema', 'cryptography', 'PyJWT')})


def installation_files():
    """V2 loads installed source and its package-relative support files."""
    root = admission.ROOT
    tracked = inputs._git(root, 'ls-files', '-z').decode().split('\0')[:-1]
    return sorted(set(tracked).union(admission.release.V3_FILES))


def installation(root, names=None):
    # The two native snapshot drift tests intentionally mutate and restore
    # loaded source. Only their worker-private installation may see these edits.
    if names is None:
        names = sorted(p.relative_to(root).as_posix() for p in root.rglob('*')
                       if p.is_file() or p.is_symlink())
    rows = []
    for name in names:
        path = root / name
        require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
                'unsafe installation input')
        rows.append((name, path.stat().st_mode, hashlib.sha256(path.read_bytes()).hexdigest()))
    return outer.fingerprint(rows)


def private_install(destination, names, expected):
    for name in names:
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(admission.ROOT / name, path, follow_symlinks=False)
        path.chmod((admission.ROOT / name).stat().st_mode & 0o777)
    require(installation(destination) == expected, 'private installation differs')


def layout(width):
    """Do not flatten or repartition an unsupported suite during execution."""
    custom = None
    try:
        cases = outer.discover()
        width = min(width, len(outer.modules(cases)))
        ids = [case.id() for case in cases]
        groups = outer.partition(cases, width, expanded=True) if width > 1 else [cases]
    except outer.Unsupported:
        custom = unittest.TestLoader().discover('tests', pattern='test_*.py')
        ids = list(outer.serial_ids(custom))
        require(custom.countTestCases() == len(ids), 'invalid serial inventory')
        return ids, [ids], None, custom
    assignments = [[case.id() for case in group] for group in groups]
    return ids, assignments, groups, custom


def plans(nonce, policy, catalog, ids, assignments):
    require(ids and len(set(ids)) == len(ids) and 1 <= len(assignments) <= 3
            and all(assignments) and collections.Counter(ids) ==
            collections.Counter(name for group in assignments for name in group),
            'incomplete or duplicate assignment')
    binding = [policy, runtime(), catalog, outer.fingerprint(assignments)]
    return [outer.plan(nonce, [binding, i], ids, names) for i, names in enumerate(assignments)]


def read_log(fd):
    raw = os.pread(fd, admission.MAX_LOG + 1, 0)
    require(0 < len(raw) <= admission.MAX_LOG, 'empty or excessive expanded output')
    return raw


def check_view(root, stamp, catalog, policy):
    require(inputs.snapshot(root) == catalog and inputs.stamp(root) == stamp
            and admission.implementation_identity(root) == policy
            and admission.implementation_identity() == policy, 'expanded inputs changed')


def transcript(diagnostics, outcomes):
    # CLI calls may write a partial line to either standard stream. Keep
    # unittest rows separate and bind both streams, including late writes.
    return (os.pread(diagnostics, admission.MAX_LOG + 1, 0) + b'\n'
            + os.pread(outcomes, admission.MAX_LOG + 1, 0))


def execute(fd, outcomes, width, index, nonce, policy, catalog, source, expected):
    fd, width, index = int(fd), int(width), int(index)
    os.set_inheritable(fd, False)
    stream = os.fdopen(int(outcomes), 'w', encoding='utf-8', buffering=1)
    os.set_inheritable(stream.fileno(), False)
    sys.argv[:] = ['unittest', 'discover', '-s', 'tests', '-p', 'test_*.py', '-v']
    root = Path.cwd()
    stamp = inputs.stamp(root)
    check_view(root, stamp, catalog, policy)
    require(installation(admission.ROOT) == source, 'worker installation differs')
    ids, assignments, groups, suite = layout(width)
    required = plans(nonce, policy, [catalog, source], ids, assignments)
    require(len(required) == width and required[index] == expected, 'worker binding differs')
    result = outer.SerialResult(unittest.runner._WritelnDecorator(stream), True, 2)
    result.discovered = assignments[index]
    started = time.monotonic()
    result.startTestRun()
    try:
        if suite is None:
            outer.run_selected(groups[index], result)
        else:
            suite.run(result)
    finally:
        result.stopTestRun()
    ended = time.monotonic()
    result.printErrors()
    require(result.wasSuccessful() and not result.expectedFailures
            and result.completed == assignments[index]
            and result.testsRun == len(assignments[index]), 'incomplete worker execution')
    require(installation(admission.ROOT) == source, 'worker installation drift')
    check_view(root, stamp, catalog, policy)
    metrics = (outer.worker_metrics(index, groups[index], result, expanded=True)
               if suite is None else dict(worker=index, assignment=outer.fingerprint(ids)))
    metrics.update(start=started, end=ended, seconds=ended-started, count=result.testsRun,
                   skipped=len(result.skipped), binding=expected)
    print(json.dumps({'expanded_worker': metrics}, sort_keys=True), file=stream, flush=True)
    sys.stdout.flush()
    sys.stderr.flush()
    data = transcript(1, stream.fileno())
    stream.close()
    receipt = [required[index], len(result.skipped), result.testsRun, hashlib.sha256(data).hexdigest()]
    os.write(fd, json.dumps(receipt).encode())


BOOT = """import sys,os
sys.path[:0] = [os.path.abspath('tests'), os.getcwd()]
from expanded_validation import execute
execute(*sys.argv[1:])
"""


def abort(*_):
    raise TimeoutError('expanded execution cancelled or deadline reached')


def live_children():
    here = os.getpid()
    children = Path('/proc/self/task') / str(here) / 'children'
    if children.exists():
        yield from map(int, children.read_text().split())
        return
    # Some Linux runtimes expose stat but omit task/children.
    for stat in Path('/proc').glob('[0-9]*/stat'):
        with contextlib.suppress(OSError):
            if int(stat.read_text().rsplit(')', 1)[1].split()[1]) == here:
                yield int(stat.parent.name)


def drain():
    """Only invoked inside the dedicated Linux subreaper, including on partial launch."""
    signal.setitimer(signal.ITIMER_REAL, 0)
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    while True:
        try:
            if not os.waitpid(-1, os.WNOHANG)[0]:
                for pid in live_children():
                    with contextlib.suppress(ProcessLookupError):
                        os.kill(pid, signal.SIGKILL)
                time.sleep(0.01)
        except ChildProcessError:
            return


def collect(jobs, assignments, bindings):
    active = {job.pid: job for job, *_ in jobs}
    adopted = 0
    while True:
        try:
            pid, status = os.wait()
        except ChildProcessError:
            break
        job = active.pop(pid, None)
        if job is None:
            adopted += 1
        else:
            job.returncode = os.waitstatus_to_exitcode(status)
            require(job.returncode == 0, f'worker {pid} failed with {job.returncode}')
            index = next(i for i, row in enumerate(jobs) if row[0] is job)
            account(index, assignments[index], bindings[index], jobs[index])
    require(not active, 'worker status missing')
    return adopted


def account(index, names, binding, job):
    proc, log, receipt, outcomes = job
    raw = transcript(log.fileno(), outcomes.fileno())
    require(len(raw) <= admission.MAX_LOG, 'excessive worker log')
    receipt.seek(0)
    skipped = outer.verify(receipt.read(513), binding, len(names), raw, bound=True)
    record = json.loads(raw.splitlines()[-1])['expanded_worker']
    require(record['worker'] == index and record['assignment'] == outer.fingerprint(names)
            and record['count'] == len(names) and record['binding'] == binding
            and record['skipped'] == skipped and proc.returncode == 0, 'worker record mismatch')
    return dict(record, exit=proc.returncode)


def coordinate(fd, nonce, policy, deadline, catalog):
    fd = int(fd)
    os.set_inheritable(fd, False)
    sys.argv[:] = ['expanded_validation']
    remaining = float(deadline) - time.monotonic()
    require(remaining > 0 and ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) == 0,
            'deadline or subreaper unavailable')
    signal.signal(signal.SIGTERM, abort)
    signal.signal(signal.SIGALRM, abort)
    signal.setitimer(signal.ITIMER_REAL, remaining)
    try:
        validate(fd, nonce, policy, catalog)
    finally:
        drain()


def validate(fd, nonce, policy, catalog):
    original = Path.cwd()
    before = inputs.stamp(original)
    check_view(original, before, catalog, policy)
    ids, assignments, _, _suite = layout(outer.capacity())
    names = installation_files()
    source = installation(admission.ROOT, names)
    bindings = plans(nonce, policy, [catalog, source], ids, assignments)
    width = len(assignments)
    pressure = [outer.pressure()]
    with contextlib.ExitStack() as stack:
        tmp = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='e-')))
        roots = [original] + [inputs.replica(original, tmp / str(i), catalog)
                              for i in range(1, width)]
        stamps = [before] + [inputs.stamp(root) for root in roots[1:]]
        packages = [tmp / ('i%d' % i) for i in range(width)]
        for package in packages:
            private_install(package, names, source)
        pressure.append(outer.pressure())
        jobs = []
        try:
            for i, root in enumerate(roots):
                log = stack.enter_context(tempfile.TemporaryFile())
                outcomes = stack.enter_context(tempfile.TemporaryFile())
                receipt = stack.enter_context(tempfile.TemporaryFile())
                work = tmp / ('t%d' % i)
                work.mkdir()
                env = admission.environment(work / 'bytecode')
                env['PYTHONPATH'] = str(packages[i] / 'src')
                env['TMPDIR'] = str(work)
                proc = subprocess.Popen(
                    [sys.executable, '-P', '-c', BOOT, str(receipt.fileno()), str(outcomes.fileno()), str(width),
                     str(i), nonce, policy, catalog, source, bindings[i]], cwd=root, env=env,
                    stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                    pass_fds=(receipt.fileno(), outcomes.fileno()))
                jobs.append((proc, log, receipt, outcomes))
            adopted = collect(jobs, assignments, bindings)
        except BaseException:
            drain()
            raise
        finally:
            for _, log, _, outcomes in jobs:
                sys.stdout.buffer.write(transcript(log.fileno(), outcomes.fileno()))
            sys.stdout.flush()
        reports = [account(i, assignments[i], bindings[i], job) for i, job in enumerate(jobs)]
        for root, stamp in zip(roots, stamps):
            check_view(root, stamp, catalog, policy)
        require(all(installation(pkg) == source for pkg in packages)
                and installation(admission.ROOT, installation_files()) == source,
                'installed dependency drift')
        pressure.append(outer.pressure())
    skipped = sum(r['skipped'] for r in reports)
    seconds = max(r['end'] for r in reports) - min(r['start'] for r in reports)
    report = dict(implementation=policy, installation=source, inputs=catalog, ids=outer.fingerprint(ids),
                  runtime=runtime(), invocation=outer.fingerprint(nonce), workers=reports,
                  pressure=pressure, adopted=adopted, discovered=len(ids), skipped=skipped,
                  executed=len(ids)-skipped, failures=0, errors=0, reused=0, unresolved=0)
    print(json.dumps({'expanded_v3': report}, sort_keys=True))
    print(f'\nRan {len(ids)} tests in {seconds:.3f}s\n')
    print(f'OK (skipped={skipped})' if skipped else 'OK', flush=True)
    proof = [nonce, policy, hashlib.sha256(read_log(1)).hexdigest()]
    os.write(fd, json.dumps(proof).encode())
