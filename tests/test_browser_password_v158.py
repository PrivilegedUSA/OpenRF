import base64
from email.message import Message
import http.client
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from openrf import browser_password as bp
from openrf.server import create_server
from openrf.storage import Repository

PASSWORD = 'local-test-password-158'


def basic(password):
    return 'Basic ' + base64.b64encode(('openrf:' + password).encode()).decode()


def headers(value):
    h = Message()
    h['Authorization'] = value
    return h


class PasswordTests(unittest.TestCase):
    def test_private_hash_persistence_and_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'private' / 'browser.json'
            self.assertIsNone(bp.load(path))
            bp.provision(path, PASSWORD)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(PASSWORD, path.read_text())
            saved = bp.load(path)
            self.assertTrue(saved.authorized(headers(basic(PASSWORD))))
            self.assertFalse(saved.authorized(headers('Bearer ' + PASSWORD)))
            self.assertFalse(saved.authorized(headers(basic('wrong'))))
            bp.provision(path, 'new-local-password-158')
            changed = bp.load(path)
            self.assertFalse(changed.authorized(headers(basic(PASSWORD))))
            self.assertTrue(changed.authorized(headers(basic('new-local-password-158'))))

    def test_unsafe_or_malformed_record_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'private' / 'browser.json'
            bp.provision(path, PASSWORD)
            path.chmod(0o644)
            with self.assertRaises(PermissionError):
                bp.load(path)
            path.chmod(0o600)
            path.write_text('{}')
            with self.assertRaises(ValueError):
                bp.load(path)
            path.unlink()
            path.symlink_to('/dev/null')
            with self.assertRaises(OSError):
                bp.load(path)

    def test_rate_limit_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'private' / 'browser.json'
            verifier = bp.provision(path, PASSWORD)
            with patch.object(bp, 'derive', wraps=bp.derive) as derive:
                self.assertTrue(verifier.authorized(headers(basic(PASSWORD))))
                self.assertTrue(verifier.authorized(headers(basic(PASSWORD))))
                self.assertEqual(derive.call_count, 1)
                for _ in range(5):
                    self.assertFalse(verifier.authorized(headers(basic('wrong'))))
                self.assertFalse(verifier.authorized(headers(basic('another'))))
                self.assertEqual(derive.call_count, 6)
                self.assertTrue(verifier.authorized(headers(basic(PASSWORD))))

    def test_prompt_rejects_mismatch_and_short(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'private' / 'browser.json'
            with patch.object(bp.getpass, 'getpass', side_effect=['a', 'b']):
                with self.assertRaises(ValueError):
                    bp.prompt(path)
            with self.assertRaises(ValueError):
                bp.provision(path, 'short')
            self.assertFalse(path.exists())

    def test_http_gate_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'private' / 'browser.json'
            bp.provision(path, PASSWORD)
            db = Path(tmp) / 'db.sqlite3'
            previous_token = None
            for _ in range(2):
                server = create_server(Repository(db), port=0)
                server.browser_password = bp.load(path)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                def request(method, url, auth=None, **extra):
                    conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
                    h = dict(extra)
                    if auth: h['Authorization'] = auth
                    try:
                        conn.request(method, url, headers=h)
                        res = conn.getresponse()
                        res.read()
                        return res.status
                    finally:
                        conn.close()
                try:
                    for url in ('/', '/api/meta', '/api/device/storage'):
                        self.assertEqual(request('GET', url), 401)
                        self.assertEqual(request('GET', url, basic(PASSWORD)), 401)  # Owner passwords are session-only from v0.3.159.
                    self.assertEqual(request('GET', '/api/meta', 'Bearer '+PASSWORD), 401)
                    self.assertEqual(request('GET', '/api/meta', 'Bearer '+server.admin_token), 200)
                    self.assertEqual(request('GET', '/api/meta', basic(PASSWORD), **{'Sec-Fetch-Site':'cross-site'}), 403)
                    self.assertEqual(request('POST', '/api/unknown', None), 401)
                    self.assertEqual(request('DELETE', '/api/unknown', None), 401)
                    if previous_token:
                        self.assertEqual(request('GET', '/api/meta', 'Bearer '+previous_token), 401)
                    previous_token = server.admin_token
                finally:
                    server.shutdown(); thread.join(5); server.server_close()
