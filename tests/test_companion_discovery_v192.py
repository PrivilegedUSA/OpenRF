"""H3 fixed-size discovery hints and actual disposable UDP/TLS reconnection."""
from contextlib import redirect_stdout, redirect_stderr
import io
import json
from pathlib import Path
import socket
import sys
import time
import unittest
from unittest.mock import patch

from openrf import companion_discovery as discovery
from openrf.companion_trust import CompanionClient, CompanionError
from openrf.guest_pairing import PairingHandler
from openrf.survival_library import Library
from openrf.survival_sharing import Sharing
from openrf.survival_tls import available
import test_guest_security_v168 as fixture


class DiscoveryProtocolTests(unittest.TestCase):
    def test_exact_protocol_and_private_address_validation(self):
        nonce = bytes(range(16))
        query = discovery.query_packet(nonce)
        self.assertEqual(len(query), discovery.PACKET_SIZE)
        answer = discovery.answer_packet(query, 65535)
        self.assertEqual(len(answer), len(query))
        self.assertEqual(discovery.answer_port(answer, nonce), 65535)
        for invalid in (b'', query+b'\0', query[:-1], b'X'+query[1:], query[:-1]+b'1', answer):
            self.assertIsNone(discovery.answer_packet(invalid, 1234))
        for port in (0, 65536, True, '123'):
            self.assertIsNone(discovery.answer_packet(query, port))
        for invalid in (b'', answer+b'\0', answer[:-1], query, answer[:24]+bytes(8), answer[:-1]+b'1'):
            with self.assertRaises(ValueError):
                discovery.answer_port(invalid, nonce)
        with self.assertRaises(ValueError):
            discovery.answer_port(answer, bytes(16))
        for host in ('0.0.0.0', '8.8.8.8', '224.0.0.1', '255.255.255.255', 'example.invalid', '::1'):
            with self.assertRaises(ValueError):
                discovery.local_address(host)


@unittest.skipUnless(available(), 'OpenSSL required')
class DiscoveryLifecycleTests(unittest.TestCase):
    def setUp(self):
        fixture.GuestSecurityTests.setUp(self)
        # A disposable UDP port avoids collision with real services in test hosts.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        self.port_patch = patch.object(discovery, 'DISCOVERY_PORT', port)
        self.port_patch.start()
        self.addCleanup(self.port_patch.stop)

    start = fixture.GuestSecurityTests.start
    request = fixture.GuestSecurityTests.request
    invite = fixture.GuestSecurityTests.invite
    pair = fixture.GuestSecurityTests.pair
    joined = fixture.GuestSecurityTests.joined
    action = fixture.GuestSecurityTests.action

    def client(self, status=None):
        status = status or self.status
        return CompanionClient(json.dumps(status['companion_profile']).encode(),
                               status['certificate_sha256'])

    def assert_port_free(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(('127.0.0.1', discovery.DISCOVERY_PORT))

    def test_opt_in_restart_and_same_identity_reconnect(self):
        self.start()
        self.assertEqual(self.sharing.status()['pairing']['discovery']['state'], 'disabled')
        self.assert_port_free()
        client = self.client()
        key = client.pair(self.invite('Phone'))['key']
        original = client.origin
        self.action('pair_discovery', True)
        self.action('pair_discovery', True)  # Idempotent, no second bind/worker.
        self.assertEqual(self.sharing.status()['pairing']['discovery']['state'], 'running')
        self.assertEqual(discovery.discover_port('127.0.0.1'), self.session.server.server_port)
        self.action('pair_discovery', False)
        self.assert_port_free()
        # Turning discovery off never changes authorization or HTTP availability.
        self.assertEqual(client.me(key)['name'], 'Phone')
        self.action('pair_discovery', True)
        self.sharing.stop()
        self.assert_port_free()
        self.start()
        self.assertEqual(self.sharing.status()['pairing']['discovery']['state'], 'disabled')
        self.action('pair_discovery', True)
        new = client.reconnect()
        self.assertEqual(new.origin, self.status['url'])
        self.assertEqual(client.origin, original)
        self.assertEqual(new.me(key)['name'], 'Phone')
        self.assertFalse(new.capabilities(key)['community_available'])

    def test_conflicting_port_and_stale_or_invalid_owner_request(self):
        self.start()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as conflict:
            conflict.bind(('127.0.0.1', discovery.DISCOVERY_PORT))
            with self.assertRaisesRegex(ValueError, 'Cannot start local discovery'):
                self.action('pair_discovery', True)
            self.assertEqual(self.sharing.status()['pairing']['discovery']['state'], 'disabled')
            self.client().verify()
        for value in (1, None, 'true', {}):
            with self.assertRaises(ValueError):
                self.action('pair_discovery', value)
        with self.assertRaises(ValueError):
            self.sharing.moderate('stale', 'pair_discovery', True)
        self.action('pair_discovery', True)
        self.assertEqual(discovery.discover_port('127.0.0.1'), self.session.server.server_port)

    def test_malformed_datagram_never_receives_answer(self):
        self.start()
        self.action('pair_discovery', True)
        nonce = bytes(range(16))
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(('127.0.0.1', discovery.DISCOVERY_PORT))
            sock.settimeout(.3)
            for bad in (b'hello', discovery.query_packet(nonce)+b'x',
                        discovery.query_packet(nonce)[:-1]+b'x'):
                sock.send(bad)
                with self.assertRaises(socket.timeout):
                    sock.recv(100)
            # Stretch only the test cooldown to avoid scheduling-dependent timing.
            with patch.object(discovery, 'REPLY_INTERVAL', 60):
                sock.send(discovery.query_packet(nonce))
                response = sock.recv(100)
                self.assertEqual(len(response), discovery.PACKET_SIZE)
                self.assertEqual(discovery.answer_port(response, nonce), self.session.server.server_port)
                sock.send(discovery.query_packet(bytes(16)))
                with self.assertRaises(socket.timeout):
                    sock.recv(100)

    def test_wrong_base_hint_never_sends_http_or_credentials(self):
        self.start()
        remembered = self.client()
        other = Sharing(Library(Path(self.base)/'other.sqlite3'))
        self.addCleanup(other.stop)
        status = other.start('127.0.0.1', [], 15, pairing_only=True)
        other.moderate(status['pairing']['session_id'], 'pair_discovery', True)
        with patch.object(PairingHandler, 'do_GET', autospec=True) as get, \
             patch.object(PairingHandler, 'do_POST', autospec=True) as post:
            with self.assertRaisesRegex(CompanionError, 'Cannot verify base HTTPS connection|TLS peer differs'):
                remembered.reconnect()
            get.assert_not_called()
            post.assert_not_called()
        self.assertEqual(remembered.origin, self.status['url'])
        # The legitimate other base can verify its own certificate without
        # immediately sending a second query into the global reply cooldown.
        self.client(status).verify()

    def test_expiry_closes_discovery_and_disables_after_restart(self):
        self.start()
        self.action('pair_discovery', True)
        session = self.session
        session.deadline = session.clock()-1
        deadline = time.monotonic()+4
        while not session.complete and time.monotonic() < deadline:
            time.sleep(.05)
        self.assertTrue(session.complete)
        self.assert_port_free()
        self.assertEqual(session.discovery.status()['state'], 'disabled')
        self.start()
        self.assertEqual(self.sharing.status()['pairing']['discovery']['state'], 'disabled')

    def test_untrusted_hint_port_does_not_mutate_original(self):
        self.start()
        client = self.client()
        original = client.origin
        with patch('openrf.companion_trust.discover_port', side_effect=ValueError('bad')):
            with self.assertRaisesRegex(CompanionError, 'No valid local discovery hint'):
                client.reconnect()
        self.assertEqual(client.origin, original)
        client.verify()

    def test_probe_explicit_discovery_verify_and_no_pair(self):
        from tools import companion_probe
        self.start()
        profile_path = Path(self.base)/'remembered.json'
        profile_path.write_text(json.dumps(self.status['companion_profile']), encoding='utf-8')
        self.action('pair_discovery', True)
        args = ['--discover', '--profile', str(profile_path),
                '--fingerprint', self.status['certificate_sha256']]
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(sys, 'argv', ['companion_probe.py', 'verify', *args]), redirect_stdout(stdout):
            companion_probe.main()
        self.assertIn('Verified local TLS base: '+self.status['url'], stdout.getvalue())
        with patch.object(sys, 'argv', ['companion_probe.py', 'pair', *args]), redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as error:
                companion_probe.main()
        self.assertEqual(error.exception.code, 2)
        self.assertIn('discovery is for reconnection', stderr.getvalue())
