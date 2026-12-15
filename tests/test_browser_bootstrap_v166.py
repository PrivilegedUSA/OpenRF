"""Actual HTTP bootstrap and restart-persistent throttling, without hardware."""
import http.client
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from openrf import browser_bootstrap as boot, browser_password, browser_policy
from openrf.browser_sessions import BrowserSessions
from openrf.browser_users import BrowserUsers
from openrf.server import create_server
from openrf.storage import Repository

PW = 'test-owner-password-166'


class BootstrapTests(unittest.TestCase):
    def test_throttle_restart_lanes_expiry_and_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'private'/'attempts.json'
            for _ in range(4):
                self.assertFalse(boot.LoginThrottle(p).run('pin', lambda: False))
            with patch.object(boot.time, 'time', return_value=1000):
                self.assertFalse(boot.LoginThrottle(p).run('pin', lambda: False))
                t = boot.LoginThrottle(p)
                self.assertIsNone(t.run('pin', lambda: self.fail('blocked verifier executed')))
                self.assertTrue(t.run('password', lambda: True))
            with patch.object(boot.time, 'time', return_value=1301):
                self.assertTrue(boot.LoginThrottle(p).run('pin', lambda: True))
            # Known restricted-account successes cannot erase another account's failures.
            for _ in range(5):
                self.assertFalse(boot.LoginThrottle(p).run('restricted', lambda: False))
                if _ < 4:
                    self.assertTrue(boot.LoginThrottle(p).run('restricted', lambda: 'standard'))
            self.assertIsNone(boot.LoginThrottle(p).run('restricted', lambda: self.fail('restricted verifier executed')))
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)
            p.write_text('')
            with self.assertRaises(ValueError): boot.LoginThrottle(p)
            self.assertTrue(boot.LoginThrottle.recover(p).run('pin', lambda: True))
            p.chmod(0o644)
            with self.assertRaises(PermissionError): boot.LoginThrottle(p)

    def test_crash_reservation_and_setup_expiry(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'private'/'attempts.json'
            def crash(): raise RuntimeError('interruption')
            with self.assertRaises(RuntimeError): boot.LoginThrottle(p).run('pin', crash)
            self.assertEqual(boot.LoginThrottle(p).state['pin'], [1,0])
        grant = boot.SetupGrant()
        code = grant.code
        for _ in range(5): self.assertFalse(grant.permits('wrong'))
        self.assertFalse(grant.permits(code))
        grant = boot.SetupGrant()
        with patch.object(boot.time, 'monotonic', return_value=grant.expires):
            self.assertFalse(grant.permits(grant.code))
        grant = boot.SetupGrant(); code = grant.code
        self.assertTrue(grant.permits(code)); grant.consume()
        self.assertFalse(grant.permits(code))

    def test_http_setup_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); p = root/'runtime'/'owner.json'; ledger = p.with_suffix('.attempts.json')
            for run in range(2):
                server = create_server(Repository(root/'db.sqlite3'), port=0)
                server.browser_password_file = p
                server.browser_password = browser_password.load(p)
                server.browser_pin = browser_policy.load_pin(browser_policy.paths(p)[0])
                server.browser_users = BrowserUsers(p.with_suffix('.users.json'))
                server.browser_sessions = BrowserSessions(server.server_port)
                server.browser_throttle = boot.LoginThrottle(ledger)
                server.browser_setup = boot.SetupGrant() if run == 0 else None
                thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
                origin = f'http://127.0.0.1:{server.server_port}'
                def req(method, path, body=None, cookie=None, **extra):
                    headers = {'Cookie':cookie} if cookie else {}
                    if body is not None: headers.update({'Origin':origin,'Content-Type':'application/x-www-form-urlencoded'})
                    headers.update(extra)
                    conn = http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                    try:
                        conn.request(method,path,urlencode(body) if body is not None else None,headers)
                        r=conn.getresponse(); return r.status,dict(r.getheaders()),r.read()
                    finally: conn.close()
                def login(secret):
                    return req('POST','/login',{'csrf':server.browser_sessions.form_token,'password':secret})
                try:
                    self.assertEqual(req('GET','/api/meta')[0],401)
                    if run == 0:
                        code = server.browser_setup.code
                        response = req('GET','/login')
                        self.assertIn(b'Set up your OpenRF',response[2]); self.assertNotIn(code.encode(),response[2])
                        self.assertEqual(req('GET','/login',**{'Sec-Fetch-Dest':'iframe'})[0],403)
                        form = {'csrf':server.browser_sessions.form_token,'code':code,'name':'Field Pi','password':PW,'confirm':PW}
                        self.assertEqual(req('POST','/login',form,Origin='https://example.com')[0],403)
                        self.assertEqual(req('POST','/login',{**form,'code':'wrong'})[0],200)
                        self.assertFalse(p.exists())
                        self.assertEqual(req('POST','/login',form)[0],303)
                        self.assertEqual(req('POST','/login',form)[0],403)
                        self.assertEqual(browser_policy.load_device_name(p.with_suffix('.name')),'Field Pi')
                        r=login(PW); self.assertEqual(r[0],303); self.assertIn('Set-Cookie',r[1])
                        self.assertEqual(req('GET','/api/meta',cookie=r[1]['Set-Cookie'].split(';')[0])[0],200)
                        server.browser_pin=browser_policy.provision_pin(browser_policy.paths(p)[0],'0384')
                        for _ in range(5): self.assertEqual(login('5938')[1]['Location'],'/login?failed=1')
                    else:
                        self.assertEqual(login('0384')[1]['Location'],'/login?failed=1')
                        r=login(PW); self.assertIn('Set-Cookie',r[1])
                        cookie=r[1]['Set-Cookie'].split(';')[0]
                        for _ in range(5):
                            r=req('POST','/account',{'csrf':server.browser_sessions.form_token,'action':'remove-pin','current':'bad password'},cookie=cookie)
                            self.assertIn(b'Owner password not accepted',r[2])
                        self.assertEqual(login(PW)[1]['Location'],'/login?failed=1')
                        self.assertNotIn(b'Set up your OpenRF',req('GET','/login')[2])
                finally:
                    server.shutdown(); thread.join(5); server.server_close()

    def test_password_prompt_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'private'/'owner.json'
            with patch.object(browser_password.getpass,'getpass',side_effect=['bad','mismatch',PW,PW]):
                self.assertTrue(browser_password.prompt_retry(p).verify_password(PW))
