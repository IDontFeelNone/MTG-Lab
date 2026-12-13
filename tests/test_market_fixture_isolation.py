"""Loopback clients retain fresh TLS and Git verification on every connection."""
from contextlib import closing
from pathlib import Path
import socket
import ssl
import unittest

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
