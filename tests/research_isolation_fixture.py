"""Disposable integration probe in a fresh process. Only counters leave this scope."""
import errno
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

from factual_admission_fixture import Fixture, document, row
from owner_fixture import approved, reopen
from private_research import cohorts, scope
from repository import factual_snapshot


def prove():
    if 'OUTSIDE_CANARY' in os.environ or sys.stdin.buffer.read(1):
        raise AssertionError('unexpected ambient input')
    root = Path.cwd()
    # Actually exercise denied syscalls. Never address a remote endpoint.
    for attempt in (lambda: socket.socket(), lambda: socket.socketpair()):
        try:
            attempt()
        except OSError as exc:
            if exc.errno != errno.EPERM:
                raise
        else:
            raise AssertionError('unconfined process')

    markers = [secrets.token_hex(24) for _ in range(4)]
    audit = dict(opens=0, writes=0, sqlite=0)
    def check(event, args):
        if event == 'open' and not isinstance(args[0], int):
            file, _, flags = args
            audit['opens'] += 1
            if flags & (os.O_CREAT | os.O_TRUNC | os.O_WRONLY | os.O_RDWR):
                if not Path(os.fsdecode(file)).resolve().is_relative_to(root):
                    raise PermissionError('unexpected destination')
                audit['writes'] += 1
        if event == 'sqlite3.connect':
            if not Path(str(args[0]).removeprefix('file:').split('?')[0]).resolve().is_relative_to(root):
                raise PermissionError('sqlite boundary')
            audit['sqlite'] += 1
    sys.addaudithook(check)
    before = audit.copy()
    try:
        scope.index(source=markers[0])
    except scope.Refused as exc:
        if markers[0] in str(exc) or audit != before:
            raise AssertionError('refusal crossed boundary')
    else:
        raise AssertionError('source accepted')

    doc = document()
    for i, code in enumerate(('FJA', 'FJB')):
        entry = row(i + 1, 1, 'Harbor ' + markers[1], 1)
        entry.update(text=markers[2], flavorText=markers[3])
        doc['data'][code]['cards'] = [entry]
    out = tempfile.TemporaryDirectory()
    with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as owner, \
            out:
        fx = Fixture(data, source_document=doc, baseline=False)
        from private_research.isolation import contain
        contain()
        try:
            subprocess.run([sys.executable, '-c', 'pass'], check=True)
        except OSError as exc:
            if exc.errno != errno.EPERM:
                raise
        else:
            raise AssertionError('process launch permitted')
        fx.source.unlink()
        assessment = fx.assess()
        plan = cohorts.plan(assessment, out, expected_assessment_id=assessment.report['assessment_id'],
                            expires=int(time.time()) + 300)
        gate, grant = approved(owner, plan.scope)
        def issue(resume):
            return cohorts.commit(plan, gate, grant, expected_parent=None,
                                  expected_manifest_id=plan.scope['children'][0]['manifest_id'],
                                  resume=resume)
        with patch.object(factual_snapshot.CanonicalPromotionEngine, 'promote',
                          side_effect=InterruptedError(markers[3])):
            try:
                issue(False)
            except cohorts.FactualAdmissionError as error:
                if markers[3] in str(error):
                    raise AssertionError('unsafe public diagnostic')
            else:
                raise AssertionError('interruption not detected')
        gate = reopen(gate, gate.checkpoint)
        head = issue(True)
        view = cohorts.view(plan, gate, grant, expected_head=head)
        if len(view.entities) != 3:
            raise AssertionError('missing cumulative generation')
        locations = set()
        for path in root.rglob('*'):
            if path.stat().st_mode & 0o077 or path.is_symlink():
                raise AssertionError('permissions or link')
            if path.is_file():
                content = path.read_bytes()
                if any(markers[i].encode() in content for i in (0, 2, 3)):
                    raise AssertionError('excluded material persisted')
                if markers[1].encode() in content:
                    if not any(path.is_relative_to(p) for p in (data, out.name)):
                        raise AssertionError('private material copied')
                    locations.add('operator' if path.is_relative_to(out.name) else 'input')
        if locations != {'operator', 'input'}:
            raise AssertionError('no positive control')
    if any(root.iterdir()):
        raise AssertionError('scratch left behind')
    return dict(denied=3, authored_printings=2, restarted=True, cleaned=True, **audit)
