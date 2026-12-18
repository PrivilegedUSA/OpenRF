"""H8A owner boundaries on real loopback sessions with disposable identities."""
from http.client import HTTPConnection
import json
from pathlib import Path
from threading import Thread
import unittest

from openrf.server import create_server
from openrf.storage import Repository
from openrf.survival_tls import available
import test_survival_sharing_v271 as fixture


class CommunityPairingTests(unittest.TestCase):
    setUp = fixture.SharingTests.setUp
    choose = fixture.SharingTests.choose

    def test_workspace_ownership(self):
        fragments = Path(__file__).resolve().parents[1] / 'tools/frontend_html'
        manage = (fragments / 'page-community.html').read_text()
        library = (fragments / 'page-emergency.html').read_text()
        self.assertNotIn('data-jump="emergency"', manage)
        self.assertLess(manage.index('id="community-manage-view"'), manage.index('id="community-pairing"'))
        self.assertLess(manage.index('id="community-pairing"'), manage.index('Feed moderation'))
        self.assertEqual(manage.count('id="community-toggle"'), 1)
        for control in ('pair-start', 'pair-recover-identity', 'pair-invite', 'pair-revoke-all', 'pair-list'):
            self.assertIn('id="community-' + control + '"', manage)
            self.assertNotIn('id="survival-library-' + control + '"', library)
        for control in ('share-files', 'share-board', 'share-start', 'portable-export'):
            self.assertIn('id="survival-library-' + control + '"', library)
            self.assertNotIn(control, manage)

    @unittest.skipUnless(available(), 'OpenSSL required')
    def test_cross_view_redaction_busy_and_stale_stop(self):
        sharing = self.sharing
        share = sharing.start('127.0.0.1', self.choose('a.txt'), 15, enable_board=True, bulletin='Local only')
        self.assertEqual(sharing.status('library')['password'], share['password'])
        busy_fields = {'mode', 'state', 'listener_id', 'remaining_seconds', 'addresses', 'https_available'}
        self.assertEqual(set(sharing.status('pairing')), busy_fields)
        with self.assertRaises(ValueError):
            sharing.start('127.0.0.1', [], 15, pairing_only=True)
        self.assertEqual(sharing.status()['board']['bulletin'], 'Local only')
        sharing.stop(share['listener_id'])
        pair = sharing.start('127.0.0.1', [], 15, pairing_only=True)
        self.assertFalse(pair['pairing']['community']['enabled'])
        self.assertNotEqual(share['listener_id'], pair['listener_id'])
        invite = sharing.moderate(pair['pairing']['session_id'], 'pair_invite', 'Fixture')
        self.assertEqual(invite['listener_id'], pair['listener_id'])
        self.assertEqual(set(sharing.status('library')), busy_fields)
        with self.assertRaises(ValueError):
            sharing.stop(share['listener_id'])
        self.assertEqual(sharing.status('pairing')['pairing']['invitation']['code'], invite['pairing']['invitation']['code'])
        self.assertEqual(sharing.stop(pair['listener_id']), {'state': 'stopped'})

    @unittest.skipUnless(available(), 'OpenSSL required')
    def test_owner_http_listener_scope_and_legacy_status(self):
        server = create_server(Repository(self.base / 'owner.sqlite3'), port=0)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(worker.join, 5)
        self.addCleanup(server.shutdown)

        def call(path, payload=None, token=server.admin_token):
            connection = HTTPConnection('127.0.0.1', server.server_port, timeout=10)
            try:
                headers = {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'}
                connection.request('POST' if payload else 'GET', '/api/emergency/survival-library/sharing' + path,
                                   json.dumps(payload) if payload else None, headers)
                response = connection.getresponse()
                return response.status, response.read()
            finally:
                connection.close()

        status, raw = call('/start', {'address': '127.0.0.1', 'pairing_only': True, 'files': [],
                                     'minutes': 15, 'transport': 'https', 'confirm': True})
        self.assertEqual(status, 200)
        data = json.loads(raw)
        stop = {'confirm': True, 'listener_id': data['listener_id']}
        self.assertEqual(call('?view=library&view=pairing')[0], 400)
        self.assertNotIn('pairing', json.loads(call('?view=library')[1]))
        self.assertIn('pairing', json.loads(call('')[1]))
        invitation = server.survival_sharing.moderate(data['pairing']['session_id'], 'pair_invite', 'Fixture')
        profile, key = server.survival_sharing.session.pair(invitation['pairing']['invitation']['code'])
        self.assertEqual(call('?view=pairing', token=key)[0], 401)
        self.assertEqual(call('/stop', stop, token=key)[0], 401)
        for bad in (False, None, '', 'a' * 32):
            self.assertEqual(call('/stop', {**stop, 'listener_id': bad})[0], 400)
        self.assertEqual(call('/stop', {**stop, 'confirm': False})[0], 400)
        person = json.loads(call('?view=pairing')[1])['pairing']['participants'][0]
        self.assertEqual(person['id'], profile['id'])
        self.assertFalse(person['community_granted'])
        self.assertEqual(call('/stop', stop)[0], 200)
        self.assertEqual(json.loads(call('?view=pairing')[1])['state'], 'stopped')
