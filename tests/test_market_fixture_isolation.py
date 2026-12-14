"""Loopback clients retain fresh TLS and Git verification on every connection."""
from contextlib import closing
from datetime import datetime
from pathlib import Path
import socket
import ssl
import unittest
from unittest.mock import patch

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from market import watchlist_platform as platform
from market_production_fixture import ControlledProduction, git


class FixtureTrustTests(unittest.TestCase):
    def test_python_fresh_context_and_hostname_check(self):
        original = ssl.create_default_context
        with closing(ControlledProduction()) as fixture:
            expected = ssl.PEM_cert_to_DER_cert((fixture.root / 'certificate.pem').read_text())
            context = ssl.create_default_context()
            self.assertIsNot(context, ssl.create_default_context())
            self.assertEqual(context.get_ca_certs(binary_form=True), [expected])
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
            self.assertTrue(context.check_hostname)
            with socket.create_connection(fixture.server.server_address, timeout=5) as client:
                with self.assertRaises(ssl.SSLCertVerificationError):
                    context.wrap_socket(client, server_hostname='wrong.invalid')
            self.assertEqual(fixture.requests, [])
        self.assertIs(ssl.create_default_context, original)

    def test_preloaded_same_host_trust_is_excluded_before_http(self):
        key = ec.generate_private_key(ec.SECP256R1())
        host = 'api.github.com'
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Synthetic ambient trust')])
        alternate = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                     .public_key(key.public_key()).serial_number(2345)
                     .not_valid_before(datetime(2020, 1, 1)).not_valid_after(datetime(2035, 1, 1))
                     .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
                     .add_extension(x509.SubjectAlternativeName([x509.DNSName(host)]), critical=False)
                     .sign(key, hashes.SHA256()))
        der = alternate.public_bytes(serialization.Encoding.DER)
        original = ssl.SSLContext.__new__

        def preloaded(cls, protocol):
            context = original(cls, protocol)
            if protocol == ssl.PROTOCOL_TLS_CLIENT:
                context.load_verify_locations(cadata=der)
            return context

        with patch.object(ssl.SSLContext, '__new__', staticmethod(preloaded)), closing(ControlledProduction()) as fixture:
            # These sockets close at handshake, before HTTP can drain session tickets.
            fixture.server.socket.context.num_tickets = 0
            ambient = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            self.assertIn(der, ambient.get_ca_certs(binary_form=True))
            expected = ssl.PEM_cert_to_DER_cert((fixture.root / 'certificate.pem').read_text())
            context = ssl.create_default_context()
            self.assertIsNot(context, ssl.create_default_context())
            self.assertEqual(context.get_ca_certs(binary_form=True), [expected])
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
            self.assertTrue(context.check_hostname)
            with socket.create_connection(fixture.server.server_address, timeout=5) as client:
                with context.wrap_socket(client, server_hostname=host) as verified:
                    self.assertEqual(verified.getpeercert(binary_form=True), expected)
            extra = fixture.root / 'alternate.pem'
            extra.write_bytes(alternate.public_bytes(serialization.Encoding.PEM) +
                              key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                serialization.NoEncryption()))
            fixture.server.socket.context.load_cert_chain(extra)
            with socket.create_connection(fixture.server.server_address, timeout=5) as client:
                with ambient.wrap_socket(client, server_hostname=host) as verified:
                    self.assertEqual(verified.getpeercert(binary_form=True), der)
            with socket.create_connection(fixture.server.server_address, timeout=5) as client:
                with self.assertRaises(ssl.SSLCertVerificationError):
                    context.wrap_socket(client, server_hostname=host)
            # Simulate a root loaded later by a lazy certificate directory.
            context.load_verify_locations(cadata=der)
            with socket.create_connection(fixture.server.server_address, timeout=5) as client:
                with self.assertRaisesRegex(ssl.SSLCertVerificationError, 'unexpected loopback certificate'):
                    context.wrap_socket(client, server_hostname=host)
            self.assertEqual(fixture.requests, [])

    def test_git_checks_fixture_trust_even_after_success(self):
        original = platform.git_environment
        with closing(ControlledProduction()) as fixture:
            env = platform.git_environment()
            self.assertEqual(list(Path(env['GIT_SSL_CAPATH']).iterdir()), [])
            self.assertNotIn('GIT_SSL_NO_VERIFY', env)
            certificate = Path(env['GIT_SSL_CAINFO'])
            self.assertEqual(certificate, fixture.root / 'certificate.pem')
            tip = git(fixture.remote, 'rev-parse', 'market-state')
            result = platform.record_git(fixture.records, ('ls-remote',))
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout.decode().strip(), tip+'\trefs/heads/market-state')
            accepted = list(fixture.git_service.transactions)
            self.assertTrue(accepted)
            certificate.write_text('invalid fixture trust material\n')
            self.assertNotEqual(platform.record_git(fixture.records, ('ls-remote',)).returncode, 0)
            self.assertEqual(fixture.git_service.transactions, accepted)
        self.assertIs(platform.git_environment, original)
