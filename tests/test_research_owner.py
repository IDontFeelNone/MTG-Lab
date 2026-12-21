"""Offline authentication controls with separately assembled ES256 responses."""
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from owner_fixture import Authenticator, ORIGIN, enc, reopen
from private_research.owner import OwnerGate, OwnerError

PIN = 'sha256:' + '1' * 64
NEXT = 'sha256:' + '2' * 64


class OwnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.auth = Authenticator()
        self.gate = self.auth.gate(self.temp)
        self.scope = dict(operation='standing-factual-sequence-v1', pre_state='initial',
                          destination='operator', implementation='pinned', policy='test',
                          material='ORIGINAL_PROJECT_FIXTURE',
                          children=[dict(manifest_id='synthetic-A', cards=5),
                                    dict(manifest_id='synthetic-B', cards=1)],
                          expires=int(time.time()) + 1000)

    def test_bootstrap_requires_independent_key_and_fresh_owner_binding(self):
        g = self.gate
        for error in ('impostor', 'stale', 'uv', 'origin', 'rp'):
            with self.subTest(error=error):
                options = g.registration()
                changes = {'uv': dict(flags=1), 'origin': dict(origin='https://other.test'),
                           'rp': dict(rp='example.test')}.get(error, {})
                response = self.auth.respond(options, **changes)
                auth = Authenticator() if error == 'impostor' else self.auth
                signature = auth.bootstrap.sign(g.enrollment_message(response))
                if error == 'stale':
                    g.registration()
                with self.assertRaises(OwnerError):
                    g.enroll(response, signature)
                self.assertIsNone(g.checkpoint)
        self.auth.enroll(g)
        with self.assertRaises(OwnerError):
            g.registration()
        with self.assertRaises(OwnerError):
            Authenticator().gate(self.temp, g.checkpoint)

    def test_operation_display_and_decision_are_exact(self):
        g = self.gate
        self.auth.enroll(g)
        self.scope['summary'] = '</pre><script>canary()</script>'
        view = g.issue(self.scope)
        headers, html = g.page()
        self.assertIn("frame-ancestors 'none'", headers['Content-Security-Policy'])
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertNotIn(self.scope['summary'], html)
        self.assertIn('synthetic-A', html)
        view['scope']['children'].clear()
        self.assertEqual(html.split('<pre>')[1].split('</pre>')[0],
                         g.page()[1].split('<pre>')[1].split('</pre>')[0])
        body = json.dumps(dict(review=view['review'], decision='approve',
                               response=self.auth.respond(view['choices']['approve']))).encode()
        for packet in (body[:-1] + b',"approved":true}', body[:-1] + b',"review":0}',
                       b' ' * 65537, b'{}'):
            with self.assertRaises(OwnerError):
                g.submit(packet, origin=ORIGIN)
        with self.assertRaises(OwnerError):
            g.submit(body, origin='https://other.test')
        grant = g.submit(body, origin=ORIGIN)
        g.require(grant, self.scope)
        with self.assertRaises(OwnerError):
            g.submit(body, origin=ORIGIN)
        for key, value in self.scope.items():
            with self.subTest(field=key), self.assertRaises(OwnerError):
                change = value + 1 if type(value) is int else [] if key == 'children' else value + '!'
                g.require(grant, {**self.scope, key: change})
        with self.assertRaises(OwnerError):
            g.require(grant, dict(self.scope, extra=True))
        raw = (g.root/'authority').read_text()
        for field in ('synthetic-A', 'canary', 'clientDataJSON', 'signature', 'authenticatorData'):
            self.assertNotIn(field, raw)

    def test_altered_signed_claims_and_substitution(self):
        g = self.gate
        self.auth.enroll(g)
        for key, value in [('flags', 1), ('flags', 4), ('origin', ORIGIN+'/'),
                           ('rp', 'example.test'), ('crossOrigin', True),
                           ('topOrigin', ORIGIN), ('type', 'webauthn.create'),
                           ('challenge', enc(b'wrong')), ('user', 'substitution'),
                           ('signature', 'tamper'), ('id', 'tamper'), ('decision', 'reject')]:
            with self.subTest(field=key, value=value):
                v = g.issue(self.scope)
                kw = {} if key in ('user', 'signature', 'id', 'decision') else {key: value}
                cred = self.auth.respond(v['choices']['approve'], **kw)
                if key == 'user':
                    cred['response']['userHandle'] = enc(b'other')
                if key == 'signature':
                    cred['response']['signature'] = enc(b'invalid')
                if key == 'id':
                    cred['id'] = cred['rawId'] = enc(b'other')
                with self.assertRaises(OwnerError):
                    g.decide(v['review'], 'reject' if key == 'decision' else 'approve', cred)
                with self.assertRaises(OwnerError):
                    g.decide(v['review'], 'approve', self.auth.respond(v['choices']['approve']))

    def test_nonce_replacement_reject_cancel_and_counter(self):
        g = self.gate
        self.auth.enroll(g)
        for choice in ('reject', 'cancel'):
            v = g.issue(self.scope)
            response = self.auth.respond(v['choices']['reject']) if choice == 'reject' else None
            self.assertIsNone(g.decide(v['review'], choice, response))
            with self.assertRaises(OwnerError):
                g.decide(v['review'], 'approve', self.auth.respond(v['choices']['approve']))
        previous = g.issue(self.scope)
        current = g.issue(self.scope)
        with self.assertRaises(OwnerError):
            g.decide(current['review'], 'approve', self.auth.respond(previous['choices']['approve']))
        for index, count in enumerate([3, 3, 0]):
            v = g.issue(self.scope)
            response = self.auth.respond(v['choices']['approve'], count=count)
            if index == 0:
                accepted = g.decide(v['review'], 'approve', response)
                g.require(accepted, self.scope)
            else:
                with self.assertRaises(OwnerError):
                    g.decide(v['review'], 'approve', response)

    def test_scope_and_credential_revocation_do_not_restore_quota(self):
        g = self.gate
        self.auth.enroll(g)
        first, second = (self.auth.approve(g, self.scope) for _ in range(2))
        g.advance(first, self.scope, None, PIN)
        g.revoke(first)
        g = reopen(g, g.checkpoint)
        with self.assertRaises(OwnerError):
            g.advance(second, self.scope, None, NEXT)
        other = dict(self.scope, destination='other-root')
        third = self.auth.approve(g, other)
        g.require(third, other)
        with self.assertRaises(OwnerError):
            g.advance(first, self.scope, PIN, NEXT)
        v = g.issue(self.scope)
        g.disable()
        with self.assertRaises(OwnerError):
            g.decide(v['review'], 'approve', self.auth.respond(v['choices']['approve']))
        with self.assertRaises(OwnerError):
            reopen(g, g.checkpoint).require(third, other)

    def test_expiry_and_backwards_clock(self):
        g = self.gate
        self.auth.enroll(g)
        grant = self.auth.approve(g, self.scope)
        v = g.issue(self.scope)
        with patch('private_research.owner.time') as clock:
            clock.time.return_value = v['until']
            with self.assertRaises(OwnerError):
                g.decide(v['review'], 'approve', self.auth.respond(v['choices']['approve']))
            g.require(grant, self.scope)
            clock.time.return_value = self.scope['expires']
            with self.assertRaises(OwnerError):
                g.advance(grant, self.scope, None, PIN)
            clock.time.return_value -= 1
            with self.assertRaises(OwnerError):
                g.require(grant, self.scope)

    def test_nonforking_anchor_and_recovery(self):
        g = self.gate
        self.auth.enroll(g)
        grant = self.auth.approve(g, self.scope)
        previous = g.checkpoint
        twin = reopen(g, previous)
        path = g.root/'authority'
        original = path.read_bytes()
        g.advance(grant, self.scope, None, PIN)
        with self.assertRaises(OwnerError):
            twin.advance(grant, self.scope, None, NEXT)
        with self.assertRaises(OwnerError):
            reopen(g, previous)
        g = reopen(g, g.checkpoint)
        self.assertEqual(g.read_pin(grant, self.scope), PIN)
        for old, new in [(None, NEXT), (PIN, None), (PIN, PIN)]:
            with self.assertRaises(OwnerError):
                g.advance(grant, self.scope, old, new)
        g.advance(grant, self.scope, PIN, NEXT)
        with self.assertRaises(OwnerError):
            g.advance(grant, self.scope, NEXT, PIN)
        with self.assertRaises(OwnerError):
            g.advance(grant, self.scope, NEXT, 'sha256:' + '3' * 64)
        path.write_bytes(original)
        with self.assertRaises(OwnerError):
            g.require(grant, self.scope)
        with self.assertRaises(OwnerError):
            reopen(g, g.checkpoint)

    def test_torn_write_stops_new_consumption(self):
        g = self.gate
        self.auth.enroll(g)
        grant = self.auth.approve(g, self.scope)
        old = g.checkpoint
        with patch('private_research.owner.os.fsync', side_effect=OSError('synthetic')):
            with self.assertRaises(OwnerError):
                g.advance(grant, self.scope, None, PIN)
        self.assertEqual(g.checkpoint, old)
        self.assertTrue((g.root/'pending').is_file())
        with self.assertRaises(OwnerError):
            reopen(g, old)

    def test_host_storage_and_input_bounds(self):
        g = self.gate
        for origin in ('http://example.test', ORIGIN + ':123', ORIGIN + '/test',
                       'https://owner@example.test'):
            with self.assertRaises(OwnerError):
                OwnerGate(g.root, origin=origin, user_id=self.auth.user,
                          enrollment_key=self.auth.bootstrap.public_key().public_bytes_raw())
        self.auth.enroll(g)
        cycle = []
        cycle.append(cycle)
        for overrides in (dict(pre_state=None), dict(expires=True), dict(expires=1),
                          dict(expires=2**53), dict(operation='gameplay'), dict(material='real'),
                          dict(summary='x'*32768), dict(summary=cycle)):
            with self.assertRaises(OwnerError):
                g.issue(dict(self.scope, **overrides))
        file = Path(g.root/'authority')
        file.chmod(0o640)
        with self.assertRaises(OwnerError):
            g.issue(self.scope)
