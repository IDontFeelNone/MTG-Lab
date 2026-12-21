"""Ephemeral synthetic bootstrap and ES256 authenticator. No credential persistence."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import secrets

import cbor2
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519

from private_research.owner import OwnerGate

ORIGIN = 'https://private.example.test'
RP = 'private.example.test'


def enc(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip('=')


class Authenticator:
    def __init__(self):
        self.user = secrets.token_bytes(32)
        self.bootstrap = ed25519.Ed25519PrivateKey.generate()
        self.signer = ec.generate_private_key(ec.SECP256R1())
        self.cid = secrets.token_bytes(32)

    def gate(self, temp, checkpoint=None):
        root = Path(temp if isinstance(temp, (str, Path)) else temp.name)/'owner'
        root.mkdir(mode=0o700, exist_ok=True)
        return OwnerGate(root, origin=ORIGIN, user_id=self.user,
                         enrollment_key=self.bootstrap.public_key().public_bytes_raw(),
                         checkpoint=checkpoint)

    def respond(self, options, *, rp=RP, count=0, flags=5, **changes):
        enroll = 'user' in options
        client = dict(type='webauthn.create' if enroll else 'webauthn.get',
                      challenge=options['challenge'], origin=ORIGIN, crossOrigin=False)
        client.update(changes)
        raw = json.dumps(client).encode()
        info = sha256(rp.encode()).digest() + bytes([flags | (64 if enroll else 0)])
        info += count.to_bytes(4, 'big')
        response = {'clientDataJSON': enc(raw)}
        if enroll:
            public = self.signer.public_key().public_numbers()
            cose = {1: 2, 3: -7, -1: 1, -2: public.x.to_bytes(32), -3: public.y.to_bytes(32)}
            info += bytes(16) + len(self.cid).to_bytes(2, 'big') + self.cid + cbor2.dumps(cose)
            response['attestationObject'] = enc(cbor2.dumps(
                dict(fmt='none', authData=info, attStmt={})))
        else:
            sig = self.signer.sign(info + sha256(raw).digest(), ec.ECDSA(hashes.SHA256()))
            response.update(authenticatorData=enc(info), userHandle=enc(self.user),
                            signature=enc(sig))
        return dict(id=enc(self.cid), rawId=enc(self.cid), type='public-key', response=response)

    def enroll(self, gate):
        response = self.respond(gate.registration())
        gate.enroll(response, self.bootstrap.sign(gate.enrollment_message(response)))

    def approve(self, gate, scope):
        view = gate.issue(scope)
        return gate.decide(view['review'], 'approve', self.respond(view['choices']['approve']))


def approved(temp, scope):
    auth = Authenticator()
    gate = auth.gate(temp)
    auth.enroll(gate)
    return gate, auth.approve(gate, scope)


def reopen(gate, checkpoint):
    return OwnerGate(gate.root, origin=ORIGIN, user_id=gate._user,
                     enrollment_key=gate._key.public_bytes_raw(), checkpoint=checkpoint)
