"""Single-owner WebAuthn review adapter. Host-only construction and recovery.

The separately secured host authenticates enrollment with an independently
provisioned owner key. The client can submit only a decision and a credential.
The private high-water record lives outside the rollbackable catalog.
"""
from contextlib import contextmanager
from hashlib import sha256
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import stat
from threading import RLock
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
import webauthn
from webauthn.helpers import bytes_to_base64url as encode, base64url_to_bytes as decode
from webauthn.helpers.cose import COSEAlgorithmIdentifier
from webauthn.helpers.structs import (AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor, ResidentKeyRequirement, UserVerificationRequirement)

from .owner_page import render


class OwnerError(ValueError):
    """Sanitized refusal. Failure cannot be treated as an authorization."""


def _check(ok):
    if not ok:
        raise OwnerError("owner authorization refused")


def _canonical(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(',', ':')).encode()


def _hash(value):
    return sha256(_canonical(value)).hexdigest()


def _distinct(pairs):
    result = dict(pairs)
    _check(len(result) == len(pairs))
    return result


def _copy(value, limit):
    # Bound before serialization, including cycles and shared subtrees.
    remaining = limit

    def visit(value, depth):
        nonlocal remaining
        remaining -= 1
        _check(remaining >= 0 and depth <= 10)
        if type(value) is dict:
            for key, item in value.items():
                _check(type(key) is str)
                visit(key, depth + 1)
                visit(item, depth + 1)
        elif type(value) is list:
            for item in value:
                visit(item, depth + 1)
        elif type(value) is str:
            remaining -= len(value)
            _check(remaining >= 0)
        else:
            _check(value is None or type(value) is bool or
                   type(value) is int and abs(value) < 2**53)

    visit(value, 0)
    raw = _canonical(value)
    _check(len(raw) <= limit)
    return json.loads(raw, object_pairs_hook=_distinct)


def _scope(scope):
    _check(type(scope) is dict and scope.get('operation') == 'standing-factual-sequence-v1')
    _check(scope.get('material') == 'ORIGINAL_PROJECT_FIXTURE')
    _check(type(scope.get('children')) is list and 1 <= len(scope['children']) <= 8)
    for field in ('policy', 'pre_state', 'implementation', 'destination'):
        _check(type(scope.get(field)) is str and scope[field].strip())
    _check(type(scope.get('expires')) is int)
    return _hash(scope)


def _guard_client(response):
    _check(type(response) is dict)
    client = json.loads(decode(response['response']['clientDataJSON']),
                        object_pairs_hook=_distinct)
    _check(client.get('crossOrigin', False) is False and 'topOrigin' not in client)


_UV = UserVerificationRequirement.REQUIRED
_ALGORITHMS = [COSEAlgorithmIdentifier.ECDSA_SHA_256]
_WINDOW = 180


class OwnerGate:
    """One trusted host, one owner, one outstanding challenge. No HTTP listener."""

    def __init__(self, root, *, origin, user_id, enrollment_key, checkpoint=None):
        self.root = Path(root).absolute()
        _check(type(user_id) is bytes and len(user_id) == 32)
        _check(type(origin) is str and len(origin) <= 261 and re.fullmatch(
            r'https://(?:[a-z0-9][a-z0-9-]{0,61}[a-z0-9]?\.)+[a-z]{2,63}', origin))
        self._rp = origin[8:]
        self._origin = origin
        self._user = user_id
        self._key = Ed25519PublicKey.from_public_bytes(enrollment_key)
        self._host = _hash(['owner-gate-v1', str(self.root), origin,
                           encode(user_id), encode(enrollment_key)])
        self._lock = RLock()
        self._pending = None
        self._stamp = checkpoint
        self._clock = 0
        with self._record(enroll=checkpoint is None):
            pass

    @property
    def checkpoint(self):
        """Externally retain after every update. Never derive it from restored files."""
        return self._stamp

    def _now(self):
        now = int(time.time())
        _check(now >= self._clock)
        self._clock = now
        return now

    @contextmanager
    def _record(self, *, enroll=False, active=None):
        # The host directory and its ancestors must remain under trusted custody.
        with self._lock:
            try:
                _check(all(not p.is_symlink() and not (p/'.git').is_file()
                           and not (p/'.git'/'HEAD').is_file()
                           for p in (self.root, *self.root.parents)))
                info = self.root.stat()
                _check(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700)
                fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    path = self.root / 'authority'
                    if enroll:
                        _check(self._stamp is None and not any(self.root.iterdir()))
                        record = {}
                    else:
                        _check(set(self.root.iterdir()) == {path})
                        info = path.lstat()
                        _check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                               and info.st_uid == os.geteuid() and info.st_size <= 262144
                               and stat.S_IMODE(info.st_mode) == 0o600)
                        raw = path.read_bytes()
                        _check(sha256(raw).hexdigest() == self._stamp)
                        record = json.loads(raw)
                        _check(record['host'] == self._host and self._now() >= record['updated'])
                    before = _canonical(record)
                    yield record
                    if before != _canonical(record):
                        record['updated'] = self._now()
                        if active is not None:
                            destination = record['grants'][active]['destination']
                            _check(all(record['updated'] < g['expires']
                                       for g in record['grants'].values()
                                       if g['destination'] == destination and g['pins']))
                        data = _canonical(record)
                        _check(len(data) <= 262144)
                        with open(self.root/'pending', 'xb', opener=lambda p, flags:
                                  os.open(p, flags, 0o600)) as out:
                            out.write(data)
                            out.flush()
                            os.fsync(out.fileno())
                        os.replace(self.root/'pending', path)
                        os.fsync(fd)
                        self._stamp = sha256(data).hexdigest()
                finally:
                    os.close(fd)
            except Exception:
                raise OwnerError('owner boundary refused') from None

    def registration(self):
        """For an already independently authenticated host ceremony only."""
        with self._record(enroll=True):
            options = webauthn.generate_registration_options(
                rp_id=self._rp, rp_name='MTG Lab private research',
                user_name='Owner', user_id=self._user,
                supported_pub_key_algs=_ALGORITHMS,
                authenticator_selection=AuthenticatorSelectionCriteria(
                    resident_key=ResidentKeyRequirement.REQUIRED, user_verification=_UV))
            self._pending = ('register', self._now() + _WINDOW, options.challenge)
            return json.loads(webauthn.options_to_json(options))

    def enrollment_message(self, response):
        """Offline bootstrap signer must independently inspect these exact bindings."""
        return _canonical(['enroll-owner-v1', self._host, _hash(response)])

    def enroll(self, response, owner_signature):
        with self._record(enroll=True) as record:
            pending, self._pending = self._pending, None
            kind, expiry, challenge = pending
            _check(kind == 'register' and self._now() < expiry)
            response = _copy(response, 65536)
            _guard_client(response)
            self._key.verify(owner_signature, self.enrollment_message(response))
            verified = webauthn.verify_registration_response(
                credential=response, expected_challenge=challenge, expected_rp_id=self._rp,
                expected_origin=self._origin, require_user_verification=True,
                supported_pub_key_algs=_ALGORITHMS)
            record.update(host=self._host, credential=encode(verified.credential_id),
                          key=encode(verified.credential_public_key), count=verified.sign_count,
                          grants={}, disabled=False)

    def issue(self, scope):
        """Start a new review, invalidating any preceding unanswered challenge."""
        with self._record() as record:
            _check(not record['disabled'] and len(record['grants']) < 64)
            scope = _copy(scope, 32768)
            _scope(scope)
            now = self._now()
            _check(now < scope['expires'] <= now + 32 * 86400)
            session = secrets.token_hex(32)
            deadline = min(now + _WINDOW, scope['expires'])
            view = dict(review=session, origin=self._origin, until=deadline, scope=scope)
            choices = {}
            for decision in ('approve', 'reject'):
                options = webauthn.generate_authentication_options(
                    rp_id=self._rp, user_verification=_UV,
                    challenge=sha256(_canonical([self._host, view, decision])).digest(),
                    allow_credentials=[PublicKeyCredentialDescriptor(id=decode(record['credential']))])
                choices[decision] = json.loads(webauthn.options_to_json(options))
            view['choices'] = choices
            self._pending = _canonical(view)
            return json.loads(self._pending)

    def page(self):
        with self._record():
            view = json.loads(self._pending)
            _check(self._now() < view['until'])
            return render(view)

    def submit(self, body, *, origin):
        """For the trusted host's JSON POST route. Origin comes from HTTP headers."""
        try:
            _check(origin == self._origin and type(body) is bytes and len(body) <= 65536)
            packet = json.loads(body.decode('utf-8'), object_pairs_hook=_distinct)
            _check(type(packet) is dict and set(packet) == {'review', 'decision', 'response'})
        except Exception:
            raise OwnerError('invalid decision request') from None
        return self.decide(**packet)

    def decide(self, review, decision, response=None):
        """Consumes the challenge even on invalid signatures. Returns an opaque grant or None."""
        with self._record() as record:
            pending, self._pending = self._pending, None
            view = json.loads(pending)
            _check(not record['disabled'] and self._now() < view['until']
                   and review == view['review'] and view['origin'] == self._origin)
            if decision == 'cancel':
                return None
            challenge = view['choices'][decision]['challenge']
            response = _copy(response, 65536)
            _guard_client(response)
            handle = response['response'].get('userHandle')
            _check(handle is None or handle == encode(self._user))
            _check(response['id'] == record['credential'])
            verified = webauthn.verify_authentication_response(
                credential=response, expected_challenge=decode(challenge),
                expected_rp_id=self._rp, expected_origin=self._origin,
                credential_public_key=decode(record['key']),
                credential_current_sign_count=record['count'], require_user_verification=True)
            _check(encode(verified.credential_id) == record['credential'])
            record['count'] = verified.new_sign_count
            scope = view['scope']
            grant_id = _hash([self._host, review, decision, challenge])
            now = self._now()
            _check(now < view['until'])
            record['grants'][grant_id] = dict(scope=_scope(scope), decision=decision, at=now,
                                              destination=_hash(scope['destination']),
                                              limit=len(scope['children']), expires=scope['expires'],
                                              parent=scope.get('continuation', {}).get('head'),
                                              revoked=False, pins=[])
            if decision == 'approve':
                return grant_id
            return None

    def _live(self, record, grant_id, scope):
        grant = record['grants'][grant_id]
        _check(not record['disabled'] and not grant['revoked']
               and grant['decision'] == 'approve' and grant['scope'] == _scope(_copy(scope, 32768))
               and self._now() < grant['expires'])
        return grant

    def completed(self, grant_id, scope, head):
        """Verify historical consumption without authorizing a write or a fork."""
        with self._record() as record:
            grant = self._live(record, grant_id, scope)
            _check(len(grant['pins']) == grant['limit'] and grant['pins'][-1] == head)

    def _active(self, record, grant_id, scope):
        grant = self._live(record, grant_id, scope)
        # Every other spent grant on this root must occur exactly once on
        # the authenticated parent chain. Competing approvals can race to
        # consume a first child, but only one may win the durable CAS.
        others = [g for k, g in record['grants'].items() if k != grant_id and
                  g['pins'] and g['destination'] == grant['destination']]
        parent = grant.get('parent')
        while parent is not None:
            matches = [g for g in others if g['pins'][-1] == parent]
            _check(len(matches) == 1)
            prior = matches[0]
            _check(prior['decision'] == 'approve' and not prior['revoked'] and
                   len(prior['pins']) == prior['limit'] and self._now() < prior['expires'])
            others.remove(prior)
            parent = prior.get('parent')
        _check(not others)
        return grant

    def require(self, grant_id, scope):
        with self._record() as record:
            self._active(record, grant_id, scope)

    def read_pin(self, grant_id, scope):
        with self._record() as record:
            grant = self._active(record, grant_id, scope)
            return grant['pins'][-1] if grant['pins'] else grant.get('parent')

    def advance(self, grant_id, scope, previous, new):
        """Single durable commit point for cumulative child consumption."""
        with self._record(active=grant_id) as record:
            grant = self._active(record, grant_id, scope)
            pins = grant['pins']
            _check(previous == (pins[-1] if pins else grant.get('parent'))
                   and len(pins) < record['grants'][grant_id]['limit']
                   and type(new) is str and re.fullmatch('sha256:[0-9a-f]{64}', new)
                   and not any(new in g['pins'] for g in record['grants'].values()
                               if g['destination'] == grant['destination']))
            pins.append(new)

    def revoke(self, grant_id):
        with self._record() as record:
            record['grants'][grant_id]['revoked'] = True

    def disable(self):
        """Trusted-host emergency denial. No reset, unlock or replacement path."""
        with self._record() as record:
            record['disabled'] = True
            self._pending = None
