"""Host-only, session-scoped moderation over local TLS and private API."""
import base64
import json
from http.client import HTTPConnection
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

import test_survival_guest_board_v340 as board_fixture
from openrf.server import create_server
from openrf.storage import Repository


@unittest.skipUnless(shutil.which('openssl'), 'optional OpenSSL')
class ModerationTests(unittest.TestCase):
    setUp = board_fixture.BoardTests.setUp
    choose = board_fixture.BoardTests.choose
    request = board_fixture.BoardTests.request
    post = board_fixture.BoardTests.post

    def start(self, allow=False):
        self.status = self.sharing.start('127.0.0.1', self.choose('a.txt'), 15,
                                         enable_board=True, allow_posts=allow)
        self.session = self.sharing.session
        self.port = self.session.server.server_port
        self.auth = 'Basic ' + base64.b64encode(('openrf:' + self.status['password']).encode()).decode()
        self.sid = self.status['board']['session_id']

    def test_read_only_pause_resume_and_moderation(self):
        self.start()
        self.assertIn(b'Guest posting is disabled', self.request()[1])
        self.assertNotIn(b'name="token"', self.request()[1])
        self.assertEqual(self.post()[0], 403)
        self.assertEqual(self.request(path='/file/0')[0], 200)
        self.sharing.moderate(self.sid, 'set_posting', True)
        self.assertEqual(self.post('<b>hello</b>')[0], 303)
        mid = self.sharing.status()['board']['messages'][0]['id']
        self.sharing.moderate(self.sid, 'set_posting', False)
        self.assertEqual(self.post()[0], 403)  # stale form token still cannot post
        self.assertIn(b'&lt;b&gt;hello&lt;/b&gt;', self.request()[1])
        self.sharing.moderate(self.sid, 'set_notice', '<b>new notice</b>')
        self.assertIn(b'&lt;b&gt;new notice&lt;/b&gt;', self.request()[1])
        self.sharing.moderate(self.sid, 'remove', mid)
        self.assertNotIn(b'hello', self.request()[1])
        self.sharing.moderate(self.sid, 'clear')
        self.assertEqual(self.sharing.status()['board']['messages'], [])
        self.assertEqual(self.request('POST', '/api/emergency/survival-library/sharing/moderate', '{}')[0], 405)
        self.assertNotIn(self.sid.encode(), self.request()[1])

    def test_invalid_actions_stale_session_and_expiry(self):
        self.start(True)
        self.assertEqual(self.post()[0], 303)
        for action, value in [('set_posting', 1), ('set_notice', 'x'*501), ('remove', 'bad'), ('clear', True), ('bad', None)]:
            with self.assertRaises(ValueError):
                self.sharing.moderate(self.sid, action, value)
        self.assertEqual(len(self.sharing.status()['board']['messages']), 1)
        old = self.sid
        self.sharing.stop()
        self.start()
        with self.assertRaises(ValueError):
            self.sharing.moderate(old, 'set_posting', True)
        self.session.deadline = 0
        with self.assertRaises(ValueError):
            self.sharing.moderate(self.sid, 'set_posting', True)

    def test_private_api_auth_and_confirmation(self):
        self.start()
        with TemporaryDirectory() as temp:
            server = create_server(Repository(Path(temp)/'local.sqlite3'), port=0)
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            original = server.survival_sharing
            server.survival_sharing = self.sharing
            def call(body, auth=None, extra=None):
                conn = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
                try:
                    conn.request('POST', '/api/emergency/survival-library/sharing/moderate', json.dumps(body),
                                 {'Content-Type':'application/json', **({'Authorization':auth} if auth else {}), **(extra or {})})
                    response = conn.getresponse()
                    return response.status, response.read()
                finally:
                    conn.close()
            try:
                admin = 'Bearer '+server.admin_token
                body = {'confirm': True, 'session_id': self.sid, 'action': 'set_posting', 'value': True}
                self.assertEqual(call(body)[0], 401)
                self.assertEqual(call(body, self.auth)[0], 401)
                self.assertEqual(call(body, admin, {'Origin':'https://example.org'})[0], 403)
                self.assertEqual(call({**body,'confirm':False}, admin)[0], 400)
                self.assertEqual(call({**body,'action':'clear'}, admin)[0], 400)
                self.assertFalse(self.sharing.status()['board']['allow_posts'])
                code, raw = call(body, admin)
                self.assertEqual(code, 200)
                self.assertTrue(json.loads(raw)['board']['allow_posts'])
            finally:
                server.survival_sharing = original
                server.shutdown(); worker.join(5); server.server_close()
