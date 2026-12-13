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


class OwnerAccountTests(unittest.TestCase):
    def test_pin_lengths_and_cooldown(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'runtime' / 'pin.json'
            for value in ('0384', '038472', '0384729195'):
                verifier = policy.provision_pin(path, value)
                self.assertTrue(verifier.verify_password(value))
            for value in ('038', '1234', '1111', '1212', '03847291952', '１２３４'):
                with self.assertRaises(ValueError): policy.provision_pin(path, value)
            verifier = policy.load_pin(path)
            self.assertEqual(verifier.cooldown, 300)
            with patch.object(password.time, 'monotonic', return_value=100):
                self.assertTrue(verifier.verify_password('0384729195'))
                for _ in range(5): self.assertFalse(verifier.verify_password('9384'))
            with patch.object(password.time, 'monotonic', return_value=399):
                self.assertFalse(verifier.verify_password('0384729195'))
            with patch.object(password.time, 'monotonic', return_value=400):
                self.assertTrue(verifier.verify_password('0384729195'))

    def test_account_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / 'runtime' / 'owner.json'
            old = 'fixture-owner-password-162'
            new = 'fixture-replacement-password-162'
            server = create_server(Repository(root / 'data.sqlite3'), port=0)
            server.browser_password = password.provision(path, old)
            server.browser_password_file = path
            server.browser_sessions = BrowserSessions(server.server_port)
            thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
            origin = f'http://127.0.0.1:{server.server_port}'
            csrf = server.browser_sessions.form_token
            def req(method, endpoint, cookie=None, body=None, **extra):
                headers = {'Cookie': cookie} if cookie else {}
                if body is not None:
                    headers.update({'Origin':origin,'Content-Type':'application/x-www-form-urlencoded'})
                headers.update(extra)
                c = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
                try:
                    c.request(method,endpoint,urlencode(body) if body is not None else None,headers)
                    r = c.getresponse(); return r.status,dict(r.getheaders()),r.read()
                finally: c.close()
            def login(value):
                return req('POST','/login',body={'csrf':csrf,'password':value})
            def cookie(value): return login(value)[1]['Set-Cookie'].split(';')[0]
            def change(c,action,current,**kwargs):
                return req('POST','/account',c,{'csrf':csrf,'action':action,'current':current,**kwargs})
            try:
                self.assertEqual(req('GET','/account')[0],303)
                c1,c2=cookie(old),cookie(old)
                page=req('GET','/',c1)[2]
                self.assertGreater(page.index(b'header-account-menu'),page.index(b'id="header-messages-menu"'))
                self.assertIn(b'My Account',page)
                self.assertEqual(req('GET','/account',c1,**{'Sec-Fetch-Dest':'iframe'})[0],403)
                self.assertIn(b'Set or change PIN',req('GET','/account',c1)[2])
                data={'csrf':csrf,'action':'pin','current':old,'new':'0384','confirm':'0384'}
                self.assertEqual(req('POST','/account',body=data)[0],401)
                self.assertEqual(req('POST','/account',c1,data,Origin='https://evil.example')[0],403)
                self.assertEqual(req('POST','/account',c1,{**data,'csrf':'wrong'})[0],403)
                self.assertIn(b'not accepted',change(c1,'pin','wrong',new='0384',confirm='0384')[2])
                self.assertIn(b'Invalid new credential',change(c1,'pin',old,new='1234',confirm='1234')[2])
                self.assertIn(b'do not match',change(c1,'pin',old,new='0384',confirm='9384')[2])
                self.assertEqual(req('POST','/account',c1,data)[0],303)
                for c in (c1,c2): self.assertEqual(req('GET','/api/meta',c)[0],401)
                self.assertTrue(policy.load_pin(policy.paths(path)[0]).verify_password('0384'))
                self.assertIn(b'id="pin-pad"',req('GET','/login')[2])
                c3=cookie('0384')
                self.assertIn(b'not accepted',change(c3,'password','0384',new=new,confirm=new)[2])
                self.assertEqual(change(c3,'password',old,new=new,confirm=new)[0],303)
                self.assertEqual(login(old)[1]['Location'],'/login?failed=1')
                self.assertTrue(password.load(path).verify_password(new))
                c4=cookie(new)
                self.assertEqual(change(c4,'remove-pin',new)[0],303)
                self.assertIsNone(policy.load_pin(policy.paths(path)[0]))
                self.assertEqual(login('0384')[1]['Location'],'/login?failed=1')
                self.assertNotIn(b'id="pin-pad"',req('GET','/login')[2])
            finally:
                server.shutdown(); thread.join(5); server.server_close()
