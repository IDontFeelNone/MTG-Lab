"""Synthetic release graphs for the V3 public validation contract."""
import base64
import hashlib
import json
from pathlib import Path
import unittest
import zlib

import release_validation as ci
from release_evidence_fixture import Graph, REPO, writer

ROOT = Path(__file__).resolve().parents[1]


def installed_id():
    return ci.v3_identity(lambda name: (ROOT/name).read_bytes())


def inventory(count, skips=0, offset=0):
    names = [f'test_sample.T.test_{i:05}' for i in range(offset, offset+count)]
    rows = [f"{name.split('.')[-1]} ({name}) ... " +
            ("skipped 'fixture reason'" if i < skips else "ok") for i, name in enumerate(names)]
    return rows, hashlib.sha256(json.dumps(names, separators=(',', ':')).encode()).hexdigest()


def nested_log(receipt):
    nested = receipt['nested_discovery']
    count, skips = nested['tests'], nested['skipped']
    rows, identity = inventory(count, skips)
    worker = dict(worker=0, count=count, skipped=skips, assignment=identity, binding='3'*64,
                  start=200., end=295., catalog='expanded')
    record = dict(discovered=count, executed=count-skips, skipped=skips, errors=0, failures=0,
                  unresolved=0, reused=0, implementation=receipt['validation_budget']['implementation_id'],
                  ids=nested['ids'], inputs=nested['inputs'], workers=[dict(worker, exit=0)])
    lines = rows + [json.dumps(dict(expanded_worker=worker), sort_keys=True),
             json.dumps(dict(expanded_v3=record), sort_keys=True)]
    lines.extend((f'Ran {count} tests in 95.000s', '', f'OK (skipped={skips})' if skips else 'OK'))
    return ('\n'.join(lines)+'\n').encode()


def v3_receipt(row):
    row['validation_budget'] = dict(policy=ci.V3_POLICY, deadline_seconds=7200,
                                    implementation_id=installed_id(), remaining_seconds=7100.)
    metadata = dict(elapsed_seconds=100., suite_seconds=95., inputs='1'*64, ids=inventory(row['nested_discovery']['tests'])[1], workers=1)
    row['nested_discovery'].update(metadata)
    metadata['log_sha256'] = hashlib.sha256(nested_log(row)).hexdigest()
    row['validation'].update(metadata)
    row['nested_discovery'].update(metadata)
    return row


def frame(raw):
    encoded = base64.b64encode(zlib.compress(raw, 9)).decode()
    chunks = [encoded[i:i+3072] for i in range(0, len(encoded), 3072)]
    return [f'expanded-log-v3 begin {len(chunks)} {hashlib.sha256(raw).hexdigest()}',
            *(f'expanded-log-v3 {i} {chunk}' for i, chunk in enumerate(chunks, 1)),
            'expanded-log-v3 end']


def v3_frame(receipt):
    return frame(nested_log(receipt))


def v3_rows(rows):
    """Build successor fixture data without changing historical V2 graphs."""
    item = v3_receipt(writer())
    for key in rows:
        if not key.endswith('/logs'):
            continue
        output = []
        for line in rows[key].splitlines():
            stamp, body = line.split(' ', 1)
            if body.startswith('{"actual_writer_card_count"'):
                output.extend(stamp+' '+chunk for chunk in v3_frame(item))
                body = json.dumps(item, sort_keys=True)
            elif body.startswith('{') and 'evidence' in body:
                scope = json.loads(body)
                scope['evidence']['validation']['writer'] = item
                body = json.dumps(scope, sort_keys=True)
            output.append(stamp+' '+body)
        rows[key] = '\n'.join(output)+'\n'
    return rows


def verify_v3(g):
    return ci.release_evidence_v3(g, REPO, g.commit, g.tree, g.parents, g.paths, 777,
                                  validation_id=installed_id())


class PolicyV3(unittest.TestCase):
    def test_each_bound_dependency_changes_identity_and_forces_full(self):
        files = {name:(ROOT/name).read_bytes() for name in ci.V3_FILES}
        self.assertEqual(len(files), len(ci.V3_FILES))
        for path in files:
            with self.subTest(path=path):
                self.assertTrue(ci.high_risk([path]))
                self.assertNotEqual(installed_id(), ci.v3_identity(
                    lambda name: files[name]+(b'\n' if name == path else b'')))

    def test_direct_and_eligible_reuse_require_their_own_version(self):
        for reuse in (False, True):
            g = Graph(reuse=reuse)
            with self.assertRaises(ci.Inconclusive):
                verify_v3(g)
            g = Graph(reuse=reuse)
            v3_rows(g.rows)
            self.assertIs(verify_v3(g)['reused'], reuse)
            self.assertEqual(len(g.calls), 10 if reuse else 4)
            g.calls.clear()
            with self.assertRaises(ci.Inconclusive):
                g.verify()

    def test_altered_receipt_or_expanded_evidence_refuses(self):
        for key, value in (('workers', True), ('workers', 4), ('elapsed_seconds', 96.0),
                           ('ids', '4'*64), ('inputs', 'changed'), ('suite_seconds', 7201.0),
                           ('implementation_id', 'sha256:'+'a'*64), ('deadline_seconds', 7201),
                           ('policy', 'isolated-admission-validation-budget-v2')):
            with self.subTest(key=key):
                g = Graph()
                v3_rows(g.rows)
                original = v3_receipt(writer())
                changed = v3_receipt(writer())
                for section in ('validation_budget', 'nested_discovery'):
                    if key in changed[section]:
                        changed[section][key] = value
                path = '/actions/jobs/778/logs'
                g.rows[path] = g.rows[path].replace(json.dumps(original, sort_keys=True),
                                                    json.dumps(changed, sort_keys=True))
                with self.assertRaises(ci.Inconclusive):
                    verify_v3(g)
        g = Graph()
        path = '/actions/jobs/778/logs'
        v3_rows(g.rows)
        chunk = v3_frame(v3_receipt(writer()))[1]
        g.rows[path] = g.rows[path].replace(chunk, frame(b'other payload')[1])
        with self.assertRaises(ci.Inconclusive):
            verify_v3(g)

    def test_expanded_frame_integrity(self):
        raw = b''.join(hashlib.sha256(str(i).encode()).digest() for i in range(300))
        rows = frame(raw)
        self.assertEqual(ci.v3_decode('\n'.join(rows).encode()), raw)
        for changed in (rows[:-1], rows[1:], rows[:-2]+rows[-1:],
                        rows[:1]+[rows[2],rows[1]]+rows[3:], rows[:2]+rows[1:],
                        rows+rows, frame(b'x'*(8*1024*1024+1))):
            with self.assertRaises(ci.Inconclusive):
                ci.v3_decode('\n'.join(changed).encode())

    def test_forged_matching_hash_cannot_hide_worker_or_policy_drift(self):
        for edit in ({'implementation':'sha256:'+'a'*64}, {'discovered':1},
                     {'workers':[dict(count=4216, exit=1)]}, {'workers':[]},
                     {'errors':False}, {'reused':1}, {'unresolved':1}, {'skipped':1}):
            with self.subTest(edit=edit):
                g = Graph()
                path = '/actions/jobs/778/logs'
                v3_rows(g.rows)
                row = v3_receipt(writer())
                original = nested_log(row)
                worker, first, *rest = original.rsplit(b'\n', 5)
                body = b'\n'.join(rest)
                unpacked = json.loads(first)
                unpacked['expanded_v3'].update(edit)
                changed = b'\n'.join([worker, json.dumps(unpacked, sort_keys=True).encode(), body])
                def encoded(payload):
                    return '\n'.join('2026-12-01T00:00:00.0000000Z '+line for line in frame(payload))
                g.rows[path] = g.rows[path].replace(encoded(original), encoded(changed))
                g.rows[path] = g.rows[path].replace(hashlib.sha256(original).hexdigest(),
                                                    hashlib.sha256(changed).hexdigest())
                self.assertEqual(ci.v3_decode(g.rows[path].encode()), changed)
                with self.assertRaises(ci.Inconclusive):
                    verify_v3(g)

    def test_v2_success_cannot_skip_successor_ci(self):
        from test_ci_workflow_efficiency import API, BASE, HEAD, MERGE, REPOSITORY, TESTED, TREE
        from release_evidence_fixture import log
        api = API()
        api.log = log(TESTED)
        result = ci.decide('push', dict(ref='refs/heads/main', before=BASE, after=MERGE),
                           REPOSITORY, MERGE, TREE, [BASE, HEAD], ['docs/example.md'], api)
        self.assertTrue(result['full'])
        self.assertIn('incompatible nested validation', result['reason'])

    def test_matching_worker_and_coordinator_claims_still_require_unique_execution(self):
        emitted, record, *rest = nested_log(v3_receipt(writer())).splitlines(keepends=True)[4216:]
        tail = b''.join(rest)
        first = dict(json.loads(emitted)['expanded_worker'], count=2108, assignment=inventory(2108)[1])
        second = dict(first, worker=1, assignment=inventory(2108, offset=2108)[1], binding='5'*64)
        report = json.loads(record)['expanded_v3']

        def candidate(other):
            rows = [first, other]
            aggregate = dict(report, workers=[dict(row, exit=0) for row in rows])
            output = []
            for i, row in enumerate(rows):
                output.extend(inventory(2108, offset=i*2108)[0])
                output.append(json.dumps(dict(expanded_worker=row)))
            output.append(json.dumps(dict(expanded_v3=aggregate)))
            return ('\n'.join(output)+'\n').encode()+tail

        self.assertEqual(ci.v3_report(candidate(second), installed_id())[1], 95.)
        for key in ('worker', 'assignment', 'binding'):
            with self.subTest(key=key), self.assertRaises(ci.Inconclusive):
                ci.v3_report(candidate(dict(second, **{key:first[key]})), installed_id())

    def test_verbose_inventory_is_a_required_independent_witness(self):
        current = v3_receipt(writer())
        current['nested_discovery'].update(tests=4, skipped=1)
        raw = nested_log(current)
        policy = installed_id()
        ok = raw.replace(b' ... ok', b' ... diagnostic\nok', 1)
        self.assertEqual(ci.v3_report(ok, policy)[0]['skipped'], 1)
        a, b, c, d, rest = raw.split(b'\n', 4)
        for malformed in ([a,b,b,d], [a,b,c], [a,c,b,d], [a,b,c,d,d],
                          [a,b,c,d.replace(b' ... ok', b' ... ERROR')],
                          [a,b,c,d.replace(b'00003', b'00004')],
                          [a.replace(b"'fixture reason'", b"''"),b,c,d]):
            with self.subTest(rows=malformed), self.assertRaises(ci.Inconclusive):
                ci.v3_report(b'\n'.join([*malformed, rest]), policy)
