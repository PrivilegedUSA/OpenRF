import http.client
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.parse import urlencode
from unittest.mock import patch

from openrf import browser_policy as policy, browser_password as password
from openrf.browser_sessions import BrowserSessions
from openrf.server import create_server
from openrf.storage import Repository


class BrowserPolicyTests(unittest.TestCase):
    def test_policy_storage_and_invalid_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'runtime'
            pin, mode = policy.paths(root / 'owner.json')
            self.assertEqual(policy.load_mode(mode), 'personal')
            policy.save_mode(mode, 'open')
            self.assertEqual(policy.load_mode(mode), 'open')
            self.assertEqual(mode.stat().st_mode & 0o777, 0o600)
            mode.write_text('invalid\n')
            with self.assertRaises(ValueError): policy.load_mode(mode)
            mode.chmod(0o644)
            with self.assertRaises(PermissionError): policy.load_mode(mode)
            mode.unlink(); mode.symlink_to('/dev/null')
            with self.assertRaises(OSError): policy.load_mode(mode)
            self.assertFalse(pin.exists())

    def test_pin_validation_and_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            pin = Path(tmp) / 'runtime' / 'pin.json'
            for value in ('12345678', '123123123', '11111111', '1234567', '12345678901', '１２３４５６７８', 'abcdefgh'):
                with self.subTest(value=value), self.assertRaises(ValueError): policy.provision_pin(pin, value)
            with patch.object(policy.getpass, 'getpass', side_effect=['03847291', '93847291']):
                with self.assertRaises(ValueError): policy.prompt_pin(pin)
            self.assertFalse(pin.exists())
            policy.provision_pin(pin, '03847291')
            self.assertNotIn('03847291', pin.read_text())
            self.assertEqual(pin.stat().st_mode & 0o777, 0o600)
            verifier = password.load(pin)
            self.assertTrue(verifier.verify_password('03847291'))
            for _ in range(5): self.assertFalse(verifier.verify_password('93847291'))
            with patch.object(password, 'derive', side_effect=AssertionError('blocked')):
                self.assertFalse(verifier.verify_password('83847291'))
            policy.clear_pin(pin); policy.clear_pin(pin)
            self.assertIsNone(password.load(pin))

    def test_http_modes_and_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pw = root / 'runtime' / 'owner.json'
            pin, mode = policy.paths(pw)
            password.provision(pw, 'synthetic-owner-160')
            policy.provision_pin(pin, '03847291')
            old_cookie = None
            for selected in ('personal', 'open', 'personal'):
                policy.save_mode(mode, selected)
                server = create_server(Repository(root / 'data.sqlite3'), port=0)
                server.browser_password = password.load(pw)
                server.browser_pin = password.load(pin)
                server.browser_mode = policy.load_mode(mode)
                server.browser_sessions = BrowserSessions(server.server_port)
                thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
                origin = f'http://127.0.0.1:{server.server_port}'
                def req(method, path, headers=None, body=None):
                    c = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
                    try:
                        c.request(method, path, body, headers or {})
                        r=c.getresponse(); return r.status, dict(r.getheaders()), r.read()
                    finally: c.close()
                def login(value):
                    return req('POST','/login',{'Origin':origin,'Content-Type':'application/x-www-form-urlencoded'},urlencode({'csrf':server.browser_sessions.form_token,'password':value}))
                try:
                    self.assertEqual(req('GET','/api/meta')[0],401)
                    self.assertEqual(req('GET','/login',{'Sec-Fetch-Site':'cross-site'})[0],403)
                    self.assertEqual(req('GET','/login',{'Sec-Fetch-Dest':'iframe'})[0],403)
                    self.assertEqual(req('GET','/')[1]['Location'],'/login')
                    if old_cookie: self.assertEqual(req('GET','/api/meta',{'Cookie':old_cookie})[0],401)
                    if selected == 'open':
                        self.assertEqual(req('GET','/login',{'Sec-Fetch-Dest':'image'})[0],403)
                        response=req('GET','/login',{'Sec-Fetch-Dest':'document'})
                        self.assertEqual(login('03847291')[0],403)
                    else:
                        self.assertIn(b'Owner password or PIN', req('GET','/login')[2])
                        self.assertEqual(login('93847291')[1]['Location'],'/login?failed=1')
                        self.assertEqual(login('synthetic-owner-160')[1]['Location'],'/')
                        response=login('03847291')
                    self.assertEqual(response[0],303)
                    cookie=response[1]['Set-Cookie'].split(';')[0]
                    self.assertEqual(req('GET','/api/meta',{'Cookie':cookie})[0],200)
                    self.assertEqual(req('POST','/api/unknown',{'Cookie':cookie,'Origin':'http://evil.example'})[0],403)
                    self.assertEqual(req('GET','/api/meta',{'Authorization':'Bearer '+server.admin_token})[0],200)
                    old_cookie=cookie
                finally:
                    server.shutdown(); thread.join(5); server.server_close()
