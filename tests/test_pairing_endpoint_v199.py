"""H8B uses only ephemeral loopback listeners and disposable participant storage."""
from contextlib import closing
from http.client import HTTPConnection
import errno
import json
import socket
from threading import Thread
import unittest
from unittest.mock import patch

from openrf.companion_trust import CompanionError, CompanionClient
from openrf.server import create_server
from openrf.storage import Repository
from openrf.survival_sharing import Sharing
from openrf.survival_tls import available
import test_survival_sharing_v271 as fixture


def unused_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@unittest.skipUnless(available(), 'OpenSSL required')
class PairingPortTests(unittest.TestCase):
    setUp = fixture.SharingTests.setUp

    def start(self, port=None, address='127.0.0.1'):
        return self.sharing.start(address, [], 15, pairing_only=True, pairing_port=port)

    def reset_manager(self):
        self.sharing.stop()
        self.sharing = Sharing(self.library)
        self.addCleanup(self.sharing.stop)

    def test_saved_and_automatic_ports_preserve_trust_and_access(self):
        port = unused_port()
        self.assertIsNone(self.sharing.status('pairing')['pairing_endpoint'])
        status = self.start(port)
        self.assertEqual(status['pairing_endpoint']['bound_port'], port)
        self.assertEqual(status['pairing_endpoint']['change'], 'first')
        client = CompanionClient(json.dumps(status['companion_profile']).encode(), status['certificate_sha256'])
        code = self.sharing.moderate(status['pairing']['session_id'], 'pair_invite', 'H8B')['pairing']['invitation']['code']
        receipt = client.pair(code)
        self.reset_manager()
        idle = self.sharing.status('pairing')['pairing_endpoint']
        self.assertEqual(idle, {'address':'127.0.0.1', 'bound_port':port, 'preferred_port':port})
        self.assertNotIn('pairing_endpoint', self.sharing.status('library'))
        self.assertEqual(self.start()['pairing_endpoint']['change'], 'unchanged')
        self.assertEqual(client.me(receipt['key'])['id'], receipt['participant']['id'])
        self.sharing.stop()
        with self.assertRaises(CompanionError):
            client.verify()
        with socket.socket() as occupied:
            occupied.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            occupied.bind(('127.0.0.1', port))
            occupied.listen(1)
            with self.assertRaisesRegex(ValueError, 'in use'):
                self.start()
            self.assertIsNone(self.sharing.session)
            self.assertEqual(self.sharing.status('pairing')['pairing_endpoint'], idle)
            next_status = self.start(0)
        self.assertNotEqual(next_status['pairing_endpoint']['bound_port'], port)
        self.assertEqual(next_status['pairing_endpoint']['change'], 'port')
        self.assertEqual(next_status['certificate_sha256'], status['certificate_sha256'])
        with self.assertRaises(CompanionError):
            client.verify()
        current = CompanionClient(json.dumps(next_status['companion_profile']).encode(), status['certificate_sha256'])
        self.assertEqual(current.me(receipt['key'])['id'], receipt['participant']['id'])
        self.reset_manager()
        self.assertEqual(self.start()['pairing_endpoint']['preferred_port'], 0)

    def test_address_certificate_expiration_and_failed_start(self):
        original = self.start()
        session = self.sharing.session
        self.sharing.moderate(session.id, 'pair_invite', 'Fixture')
        with patch.object(session, 'clock', return_value=session.invite[2] + 1):
            pair = self.sharing.status('pairing')['pairing']
            self.assertTrue(pair['invitation_expired'])
            self.assertIsNone(pair['invitation'])
        session.deadline = session.clock() - 1
        session.stop()
        self.assertTrue(self.sharing.status('pairing')['pairing_expired'])
        self.sharing.stop()
        self.sharing.recover_identity('127.0.0.1')
        changed = self.start()
        self.assertEqual(changed['pairing_endpoint']['change'], 'certificate')
        self.assertNotEqual(original['certificate_sha256'], changed['certificate_sha256'])
        self.sharing.stop()
        with patch('openrf.guest_pairing.PairingServer', side_effect=OSError(errno.EADDRNOTAVAIL, 'fixture')):
            with self.assertRaisesRegex(ValueError, 'no longer assigned'):
                self.start(address='127.0.0.2')
        self.assertEqual(self.sharing.status('pairing')['pairing_endpoint']['address'], '127.0.0.1')
        different = self.start(address='127.0.0.2')
        self.assertEqual(different['pairing_endpoint']['change'], 'address')
        self.assertNotEqual(different['certificate_sha256'], changed['certificate_sha256'])

    def test_failed_preference_write_does_not_leave_guest_service_running(self):
        port = unused_port()
        with patch('openrf.guest_pairing.Participants.remember_endpoint', side_effect=OSError('fixture')):
            with self.assertRaises(OSError):
                self.start(port)
        self.assertIsNone(self.sharing.session)
        self.assertEqual(self.start(port)['pairing_endpoint']['bound_port'], port)

    def test_owner_only_port_validation(self):
        server = create_server(Repository(self.base / 'base.sqlite3'), port=0)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(worker.join, 5)
        self.addCleanup(server.shutdown)

        def call(port, use_pairing=True, auth=True):
            headers = {'Content-Type':'application/json'}
            if auth:
                headers['Authorization'] = 'Bearer ' + server.admin_token
            payload = dict(address='127.0.0.1', minutes=15, files=[], pairing_only=use_pairing,
                           pairing_port=port, confirm=True)
            with closing(HTTPConnection('127.0.0.1', server.server_port, timeout=5)) as client:
                client.request('POST', '/api/emergency/survival-library/sharing/start', json.dumps(payload), headers)
                result = client.getresponse()
                return result.status, result.read()

        self.assertEqual(call(1024, auth=False)[0], 401)
        for bad in (False, True, -1, 1023, 65536, None, '', 1.25, '48085', []):
            self.assertEqual(call(bad)[0], 400)
        self.assertEqual(call(48085, use_pairing=False)[0], 400)
        self.assertIsNone(server.survival_sharing.session)
        port = unused_port()
        code, raw = call(port)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(raw)['url'], f'https://127.0.0.1:{port}/')
