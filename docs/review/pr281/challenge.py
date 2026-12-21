"""Full isolated challenges. Emit counters only. Run from the checkout root."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
import tempfile
import time

from factual_admission_fixture import Fixture, card_key, document, row
from owner_fixture import Authenticator, reopen
from private_research import routes, cohorts


def reference():
    root = Path(__file__).parent
    for pair in (root/'SEAL').read_text().splitlines():
        digest, name = pair.split()
        assert sha256((root/name).read_bytes()).hexdigest() == digest
    return json.loads((root/'expected.json').read_bytes())


def refuse(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError('accepted a forbidden alternative')


def panels(expected):
    groups = {name: group for group in routes.catalog().values() for name in group['subjects']}
    port, snow, tower = (groups[name] for name in ('port-mana', 'snow-wastes-mana', 'tower-mana'))
    q = dict(controlled=[tower, snow, port], opposing=groups['citadel-colorless'],
             eligible=True, priority=True, palette=None, colorless_only=False)
    total = 0
    for case in expected['panels']:
        r = routes.discover(dict(q, palette=list(case['palette']), colorless_only=case['restricted']))
        observed = [(p['paid_from']['choice'], None if not p['response'] else
                     p['response']['choice'] or 'C') for p in r['routes']]
        assert r['complete'] and len(observed) == r['count'] == len(case['pairs'])
        assert set(observed) == set(map(tuple, case['pairs']))
        total += len(observed)
    for priority, eligible, mode, status, complete in expected['obstacles']:
        controlled = dict(none=[port, tower], conditional=[port, tower], fixed=[port, snow])[mode]
        request = dict(q, controlled=controlled[::-1], opposing=tower, priority=priority,
                       eligible=eligible, colorless_only=mode != 'conditional')
        r = routes.discover(request)
        assert r['status'] == status and r['complete'] == complete
        assert r['count'] == (0 if complete else None)
        if status == 'WITNESSED':
            assert len(r['routes']) == 1 and r['routes'][0]['response'] is None
            assert routes.detail(request, r, r['id'], 0)['witness']['state']['resolved'] == 'TAPPED'
    refuse(lambda: routes.discover(dict(q, eligible=False, palette=['Z'])))
    print('panels', len(expected['panels']), 'paths', total, 'obstacles', len(expected['obstacles']))


def sequence(label, pages):
    start = time.monotonic()
    with ExitStack() as stack:
        def temp():
            t = tempfile.TemporaryDirectory()
            stack.enter_context(t)
            return t
        base, owner, dest = temp(), temp(), temp()
        doc = document()
        data = doc['data']
        if label == 'large':
            size, cap = 201, 25
            del data['FJB']
        else:
            size, cap = 19, 2
            extra = [row(300+i, i, f'Canal {i}', i) for i in range(1, size+1) if i%5]
            extra[3]['colors'] = ['G']
            data['FJB']['cards'] = extra
        data['FJA']['cards'] = [row(i, i, f'Canal {i}', i) for i in range(size, 0, -1)]
        fixture = Fixture(base.name, source_document=doc, baseline=False)
        auth = Authenticator()
        gate = auth.gate(owner)
        auth.enroll(gate)
        links = ()
        heads, groups, prints = [], [], 0
        pin = None
        until = int(time.time()) + 1800
        for i, page in enumerate(pages):
            a = fixture.assess(f'step{i}')
            def compile_chain(history, destination=dest):
                return cohorts.plan(a, destination, expected_assessment_id=a.report['assessment_id'],
                                    expires=until+i, batch_size=cap, predecessors=history, gate=gate)
            if i:
                refuse(lambda: compile_chain(links, temp()))
            if i == 2:
                refuse(lambda: compile_chain(links[1:]))
                refuse(lambda: compile_chain(links[::-1]))
            schedule = compile_chain(links)
            assert schedule._groups == tuple(tuple(map(card_key, batch)) for batch in page)
            assert schedule.scope['deferred_groups'] == sum(len(batch) for later in pages[i+1:] for batch in later)
            key = auth.approve(gate, schedule.scope)
            assert gate.read_pin(key, schedule.scope) == pin
            for child, batch in zip(schedule.scope['children'], page, strict=True):
                pin = cohorts.commit(schedule, gate, key, expected_parent=pin,
                                     expected_manifest_id=child['manifest_id'])
                heads.append(pin)
                groups.extend(batch)
                prints += sum(1 if cap == 25 or j%5 == 0 else 2 for j in batch)
            gate = reopen(gate, gate.checkpoint)
            schedule = compile_chain(links)
            view = cohorts.view(schedule, gate, key, expected_head=pin)
            assert len(view.entities) == len(groups)+prints
            assert all(len(view.printings(card_key(j))) == (1 if cap == 25 or j%5 == 0 else 2)
                       for j in groups)
            links += ((key, pin, until+i),)
            print(label, 'grants', len(links), 'children', len(heads), 'Cards', len(groups),
                  'Printings', prints, 'entries', len(list(Path(dest.name).rglob('*'))),
                  'elapsed', round(time.monotonic()-start, 3), flush=True)
        assert len(set(heads)) == len(heads)
        old = cohorts.view(schedule, gate, key, expected_head=pin, rollback_to=heads[0])
        assert len(old.entities) == (50 if cap == 25 else 3)
        assert gate.read_pin(key, schedule.scope) == pin
        refuse(lambda: cohorts.commit(schedule, gate, key, expected_parent=heads[0],
                                      expected_manifest_id=schedule.scope['children'][0]['manifest_id']))
        assert time.monotonic()-start < 1800
        print(label, 'verified rollback, stale refusal, distinct pins')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    os.umask(0o077)
    answers = reference()
    for name in sys.argv[1:] or ('panels', 'uneven', 'large'):
        if name == 'panels':
            panels(answers)
        else:
            sequence(name, answers[name])
