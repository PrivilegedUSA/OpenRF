"""Bounded, opt-in session board over real local TLS."""
import base64
from http.client import HTTPSConnection
import shutil
import ssl
import unittest
from urllib.parse import urlencode, urlsplit
from unittest.mock import patch

import test_survival_sharing_v271 as fixture
from openrf.survival_guest_board import MAX_MESSAGES


class BoardTests(unittest.TestCase):
    setUp = fixture.SharingTests.setUp
    choose = fixture.SharingTests.choose

    def test_opt_in_and_transport(self):
        for kwargs in ({'enable_board': 1}, {'bulletin': 'not opted in'},
                       {'enable_board': True, 'transport': 'http', 'confirm_cleartext': True},
                       {'enable_board': True, 'bulletin': 'x' * 501}):
            with self.assertRaises(ValueError):
                self.sharing.start('127.0.0.1', self.choose('a.txt'), 15, **kwargs)
        self.assertIsNone(self.sharing.session)

    def start_board(self):
        self.status = self.sharing.start('127.0.0.1', self.choose('a.txt'), 15,
                                         enable_board=True, bulletin='<script>host</script>')
        self.session = self.sharing.session
        self.auth = 'Basic ' + base64.b64encode(('openrf:' + self.status['password']).encode()).decode()
        self.port = urlsplit(self.status['url']).port

    def request(self, method='GET', path='/', body=None, headers=None, auth=True):
        # Local test certificate only; production clients must verify its fingerprint.
        conn = HTTPSConnection('127.0.0.1', self.port, timeout=5, context=ssl._create_unverified_context())
        try:
            conn.request(method, path, body=body, headers={**({'Authorization': self.auth} if auth else {}), **(headers or {})})
            response = conn.getresponse()
            return response.status, response.read(), dict(response.getheaders())
        finally:
            conn.close()

    def post(self, message='hello', token=None, headers=None, auth=True):
        return self.request('POST', '/messages', urlencode({'token': self.session.board.token if token is None else token, 'message': message}),
                            {'Origin': self.session.origin, 'Content-Type': 'application/x-www-form-urlencoded', **(headers or {})}, auth)

    @unittest.skipUnless(shutil.which('openssl'), 'optional OpenSSL')
    def test_board_auth_csrf_escape_and_expiry(self):
        self.start_board()
        code, body, headers = self.request()
        self.assertEqual(code, 200)
        self.assertIn(b'&lt;script&gt;host&lt;/script&gt;', body)
        self.assertNotIn(b'<script>', body)
        self.assertIn(b'Not an emergency dispatch service', body)
        self.assertEqual(headers["Referrer-Policy"], "same-origin")
        self.assertIn("form-action 'self'", headers['Content-Security-Policy'])
        self.assertEqual(self.post(auth=False)[0], 401)
        self.assertEqual(self.post(headers={'Origin': 'https://example.org'})[0], 403)
        self.assertEqual(self.post(headers={'Origin': ''})[0], 403)
        self.assertEqual(self.post(token='wrong')[0], 403)
        self.assertEqual(self.post('x'*501)[0], 400)
        self.assertEqual(self.post('')[0], 400)
        self.assertEqual(self.post('<img src=x>')[0], 303)
        self.assertEqual(self.post()[0], 429)
        self.assertIn(b'&lt;img src=x&gt;', self.request()[1])
        self.assertEqual(self.sharing.status()['board']['messages'][0]['text'], '<img src=x>')
        self.assertNotIn('token', self.sharing.status()['board'])
        self.assertEqual(self.request(path='/api/maps')[0], 404)
        self.session.deadline = 0
        self.assertEqual(self.session.board.add("late", self.session), 410)
        self.assertNotIn("board", self.sharing.status())
        self.sharing.stop()
        self.assertEqual(self.session.board.snapshot()['bulletin'], '')
        self.assertEqual(self.session.board.snapshot()['messages'], [])
        self.assertFalse(self.session.board.snapshot()['allow_posts'])

    @unittest.skipUnless(shutil.which('openssl'), 'optional OpenSSL')
    def test_capacity_and_request_bounds(self):
        self.start_board()
        self.assertEqual(self.post(headers={'Content-Type': 'application/json'})[0], 400)
        self.assertEqual(self.request('POST', '/messages', 'x'*8193, {'Origin': self.session.origin, 'Content-Type':'application/x-www-form-urlencoded'})[0], 400)
        self.assertEqual(self.request('POST', '/messages', 'token=a&token=b&message=c', {'Origin': self.session.origin, 'Content-Type':'application/x-www-form-urlencoded'})[0], 400)
        # Advance a simulated monotonic clock for each allowed message.
        clock = self.session.clock
        start = clock()
        with patch.object(self.session, 'clock', side_effect=lambda: start + len(self.session.board.messages)*2):
            for _ in range(MAX_MESSAGES):
                self.assertEqual(self.post()[0], 303)
            self.assertEqual(self.post()[0], 429)
        self.assertEqual(len(self.sharing.status()['board']['messages']), MAX_MESSAGES)
        self.assertIn(b'Board full', self.request()[1])
