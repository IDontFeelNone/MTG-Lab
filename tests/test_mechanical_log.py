"""Display-only compaction must preserve the original fresh execution record."""
import base64
import hashlib
import json
import re
import unittest
import zlib

import fresh_discovery_policy as policy
import test_fresh_discovery_policy as fixtures


def digest(raw):
    return hashlib.sha256(raw).hexdigest().encode()


class MechanicalLogTests(unittest.TestCase):
    def checkout(self):
        repo = fixtures.DiscoveryTests()
        self.addCleanup(repo.doCleanups)
        repo.setUp()
        repo.write('tests/test_a.py', fixtures.SAMPLE + """
    def test_diagnostic(self):
        print('timing diagnostic', flush=True)

for i in range(400):
    setattr(Example, 'test_compact_success_%04d' % i, lambda self: None)
""")
        repo.commit()
        return repo

    def test_live_success_matches_original_serial_inventory_in_both_modes(self):
        repo = self.checkout()
        original = repo.invoke(serial=True).encode()
        rows = re.compile(rb'^test_\w+ \((test_\w+\.[^)]+)\)', re.M)
        ids = rows.findall(original)
        self.assertEqual(len(set(ids)), 405)
        for force_serial in (False, True):
            if force_serial:
                repo.write('untracked', 'force fallback')
            output = repo.invoke().encode()
            self.assertLess(len(output), len(original) // 2)
            self.assertIn(b"test_c.Example.test_known) ... skipped 'original reason'", output)
            self.assertIn(b'timing diagnostic', output)
            self.assertIn(b'Ran 405 tests', output)
            restored = policy.expand_log(output)
            self.assertEqual(sorted(rows.findall(restored)), sorted(ids))
            report, = [json.loads(x) for x in output.splitlines() if x.startswith(b'{"policy"')]
            self.assertEqual(report['ids'], policy.fingerprint([x.decode() for x in ids]))
            self.assertEqual([report[k] for k in ('discovered', 'executed', 'skipped', 'reused',
                                                 'failures', 'errors', 'unresolved')], [405, 404, 1, 0, 0, 0, 0])
            if force_serial or policy.capacity() < 2:
                self.assertEqual(report['mode'], 'serial')
                self.assertEqual(rows.findall(restored), ids)
            else:
                self.assertEqual(report['head'], policy.git(repo.root, 'rev-parse', 'HEAD').decode().strip())
                self.assertEqual(len(report['workers']), output.count(b'"slowest_modules_seconds"'))

    def test_live_failure_and_interruption_keep_raw_diagnostics(self):
        repo = self.checkout()
        repo.write('tests/test_b.py', fixtures.SAMPLE + '        self.fail("failure detail")\n')
        repo.commit()
        failed = repo.invoke(success=False)
        self.assertIn('failure detail', failed)
        repo.write('tests/test_b.py', fixtures.SAMPLE + '        os._exit(0)\n')
        interrupted = repo.invoke(success=False)
        self.assertIn('Unresolved serial discovery', interrupted)
        for log in failed, interrupted:
            self.assertNotIn('outer-ok-v1 ', log)
            self.assertNotIn('{"policy"', log)
            self.assertIn('test_a.Example.test_compact_success_0399) ... ok', log)

    def test_independent_decode_with_hosted_prefixes_and_exact_skip_bytes(self):
        passes = b''.join(b'test_%d (test_module.Suite.test_%d) ... ok\n' % (i, i) for i in range(600))
        visible = b"test_s (test_module.Suite.test_s) ... skipped 'original reason'\n"
        raw = passes + visible + b'\nRan 601 tests in 0.100s\n\nOK (skipped=1)\n'
        output = policy.compact_log(raw)
        self.assertEqual(output, policy.compact_log(raw))
        self.assertEqual(policy.compact_log(raw[:100]), raw[:100])
        self.assertIn(visible, output)
        parts = output.splitlines(keepends=True)
        self.assertEqual(parts[-1], b'outer-ok-v1 end\n')
        marker, begin, count, original, encoded = parts[0].split()
        self.assertEqual((marker, begin), (b'outer-ok-v1', b'begin'))
        self.assertEqual(encoded, digest(b''.join(parts[1:-1])))
        restored = bytearray()
        n = 0
        for line in parts[1:-1]:
            if line.startswith(b'outer-ok-v1 '):
                n += 1
                _, index, payload = line.split()
                self.assertEqual(int(index), n)
                self.assertLessEqual(len(payload), 3072)
                line = zlib.decompress(base64.b64decode(payload, validate=True))
            restored.extend(line)
        self.assertEqual(int(count), n)
        self.assertEqual(restored, raw)
        self.assertEqual(digest(restored), original)
        hosted = b''.join(b'2026-12-15T14:54:15.5345049Z ' + line
                           for line in [b'checkout\n', *parts, b'publication\n'])
        self.assertEqual(policy.expand_log(hosted), b'checkout\n' + raw + b'publication\n')

    def test_truncated_duplicated_reordered_and_malformed_frames(self):
        raw = b'test_ok (test_module.Suite.test_ok) ... ok\n' * 600 + b'{"ids": "current"}\n'
        frame = policy.compact_log(raw)
        head, first, second, rest = frame.split(b'\n', 3)
        body = frame.split(b'\n', 1)[1].removesuffix(b'outer-ok-v1 end\n')

        def repack(changed):
            return head.replace(digest(body), digest(changed)) + b'\n' + changed + b'outer-ok-v1 end\n'

        payload = first.split()[-1]
        compressed = base64.b64decode(payload)
        for bad in (b'', frame[:-1], frame + frame, frame.replace(b'current', b'stale'),
                    frame.replace(digest(raw), b'0' * 64), frame.replace(first, second),
                    repack(body.replace(first + b'\n', b'')), repack(body.replace(first, second)),
                    repack(second + b'\n' + first + b'\n' + rest.removesuffix(b'outer-ok-v1 end\n')),
                    repack(body.replace(payload, b'!')), repack(body.replace(payload, b'A' * 3076)),
                    repack(body.replace(payload, base64.b64encode(compressed[:-1]))),
                    repack(body.replace(payload, base64.b64encode(compressed * 2))),
                    repack(body.replace(payload, base64.b64encode(zlib.compress(b'OK\n'))))):
            with self.assertRaises(ValueError):
                policy.expand_log(bad)
