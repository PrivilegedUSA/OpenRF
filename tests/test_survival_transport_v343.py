"""Transport consent, certificate validity, cipher negotiation and expiry."""
import shutil
import socket
import ssl
import subprocess
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

import test_survival_sharing_v271 as fixture
from openrf import survival_sharing as sharing, survival_tls


class TransportPolicyTests(unittest.TestCase):
    setUp = fixture.SharingTests.setUp
    choose = fixture.SharingTests.choose
    start = fixture.SharingTests.start
    request = fixture.SharingTests.request

    def test_cleartext_needs_literal_consent(self):
        for approval in (False, 1, 'true', None):
            with self.subTest(approval=approval), self.assertRaises(ValueError):
                self.sharing.start('127.0.0.1', self.choose('a.txt'), 15, 'http', confirm_cleartext=approval)
            self.assertIsNone(self.sharing.session)
        self.start('a.txt')
        self.assertEqual(self.status['transport'], 'http')
        self.assertEqual(self.request()[0], 200)
        self.sharing.stop()
        with self.assertRaises(ValueError):
            self.sharing.start('127.0.0.1', self.choose('a.txt'), 15, 'http')

    def test_missing_openssl_default_fails_closed_even_with_cleartext_approval(self):
        with patch.object(survival_tls.shutil, 'which', return_value=None):
            for approval in (False, True):
                with self.assertRaisesRegex(ValueError, 'No HTTP fallback'):
                    self.sharing.start('127.0.0.1', self.choose('a.txt'), 15, confirm_cleartext=approval)
                self.assertIsNone(self.sharing.session)

    def test_failed_certificate_generation_does_not_start_listener(self):
        with patch.object(survival_tls.shutil, 'which', return_value='/fixture/openssl'), \
             patch.object(survival_tls.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'fixture')), \
             patch.object(sharing, 'GuestServer') as server:
            with self.assertRaisesRegex(ValueError, 'no HTTP fallback'):
                self.sharing.start('127.0.0.1', self.choose('a.txt'), 15)
            server.assert_not_called()
            self.assertIsNone(self.sharing.session)

    @unittest.skipUnless(shutil.which('openssl'), 'optional OpenSSL not installed')
    def test_default_tls_dates_fingerprint_and_cipher_handshakes(self):
        status = self.sharing.start('127.0.0.1', self.choose('a.txt'), 15)
        self.assertEqual(status['transport'], 'https')
        self.assertEqual(len(status['certificate_sha256'].split(':')), 32)
        port = urlsplit(status['url']).port
        ctx = ssl._create_unverified_context()
        ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_2
        ctx.set_ciphers('ECDHE-RSA-AES128-GCM-SHA256')
        with socket.create_connection(('127.0.0.1', port), timeout=3) as raw:
            with ctx.wrap_socket(raw, server_hostname='127.0.0.1') as conn:
                self.assertEqual(conn.version(), 'TLSv1.2')
                self.assertEqual(conn.cipher()[0], 'ECDHE-RSA-AES128-GCM-SHA256')
                pem = ssl.DER_cert_to_PEM_cert(conn.getpeercert(binary_form=True))
        # Trust only this exact test-session certificate, and verify its IP SAN.
        trusted = ssl.create_default_context(cadata=pem)
        with socket.create_connection(('127.0.0.1', port), timeout=3) as raw:
            with trusted.wrap_socket(raw, server_hostname='127.0.0.1') as conn:
                cert = conn.getpeercert()
                self.assertIn(('IP Address', '127.0.0.1'), cert['subjectAltName'])
                self.assertAlmostEqual(time.time()-ssl.cert_time_to_seconds(cert['notBefore']), 86400, delta=120)
                self.assertAlmostEqual(ssl.cert_time_to_seconds(cert['notAfter'])-time.time(), 172800, delta=120)
        # A TLS 1.2 client offering only CBC or static RSA must not connect.
        for suite in ('ECDHE-RSA-AES128-SHA', 'AES128-GCM-SHA256'):
            ctx.set_ciphers(suite + ':@SECLEVEL=0')
            with self.subTest(suite=suite), socket.create_connection(('127.0.0.1', port), timeout=3) as raw:
                with self.assertRaises(ssl.SSLError):
                    ctx.wrap_socket(raw, server_hostname='127.0.0.1')
        names = {c['name'] for c in self.sharing.session.server.context.get_ciphers() if c['protocol'] != 'TLSv1.3'}
        self.assertEqual(names, set(survival_tls.TLS12_CIPHERS.split(':')))

    def test_expiration_uses_session_clock_and_hides_credentials(self):
        now = [100.0]
        with patch.object(sharing, 'session_clock', return_value=lambda: now[0]):
            self.start('a.txt')
            session = self.sharing.session
            self.assertEqual(session.status()['remaining_seconds'], 900)
            now[0] += 400
            self.assertEqual(session.status()['remaining_seconds'], 500)
            # Simulate resume after the original deadline, without waiting 15 minutes.
            now[0] += 501
            self.assertFalse(session.alive())
            self.assertIn(session.status()['state'], ('stopping', 'stopped'))
            self.assertNotIn('password', session.status())
            self.sharing.stop()

    def test_clock_boottime_selected_when_supported(self):
        with patch.object(sharing.time, 'CLOCK_BOOTTIME', 7, create=True), \
             patch.object(sharing.time, 'clock_gettime', side_effect=[100., 100., 1000.]) as clock:
            read = sharing.session_clock()
            self.assertEqual(read(), 100.)
            self.assertEqual(read(), 1000.)
            self.assertEqual(clock.call_count, 3)

    def test_clock_fallback_never_moves_backwards(self):
        with patch.object(sharing.time, 'CLOCK_BOOTTIME', None, create=True), \
             patch.object(sharing.time, 'monotonic', side_effect=[10., 11., 12., 13., 100.]), \
             patch.object(sharing.time, 'time', side_effect=[100., 101., 150., 80., 81.]):
            read = sharing.session_clock()
            self.assertEqual([read() for _ in range(4)], [11., 60., 60., 100.])
