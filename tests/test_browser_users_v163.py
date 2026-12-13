import http.client
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

from openrf import browser_password, browser_policy
from openrf.browser_sessions import BrowserSessions
from openrf.browser_users import BrowserUsers
from openrf.server import create_server
from openrf.storage import Repository


class SharedAccountsTests(unittest.TestCase):
    def test_store_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'runtime' / 'users.json'
            users = BrowserUsers(path)
            for name in ('owner', 'admin', 'openrf', 'a', '<script>'):
                with self.assertRaises(ValueError):
                    users.change('create', name, 'standard', 'sample-password-163')
            with self.assertRaises(ValueError):
                users.change('create', 'alice', 'administrator', 'sample-password-163')
            users.change('create', 'alice', 'standard', 'sample-password-163')
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertNotIn('sample-password-163', path.read_text())
            users = BrowserUsers(path)
            self.assertEqual(users.authenticate('alice', 'sample-password-163'), 'standard')
            users.change('role', 'alice', 'guest')
            self.assertEqual(BrowserUsers(path).listing(), [('alice', 'guest')])
            users.change('delete', 'alice')
            self.assertEqual(BrowserUsers(path).listing(), [])
            path.chmod(0o644)
            with self.assertRaises(PermissionError): BrowserUsers(path)

    def test_http_role_boundary_and_revocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / 'runtime' / 'owner.json'
            owner_pw = 'fixture-owner-password-163'
            user_pw = 'fixture-user-password-163'
            replacement = 'fixture-replacement-password-163'
            server = create_server(Repository(root / 'data.sqlite3'), port=0)
            server.browser_password = browser_password.provision(path, owner_pw)
            server.browser_password_file = path
            server.browser_pin = browser_policy.provision_pin(browser_policy.paths(path)[0], '0384')
            server.browser_users = BrowserUsers(path.with_suffix('.users.json'))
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
            def login(pw, name=None):
                body = {'csrf':csrf,'password':pw}
                if name is not None: body['username'] = name
                r = req('POST','/login',body=body)
                self.assertEqual(r[0],303)
                self.assertIn('Set-Cookie',r[1],r)
                return r[1]['Set-Cookie'].split(';')[0]
            def change(c, action, **fields):
                return req('POST','/users',c,{'csrf':csrf,'action':action,'current':owner_pw,**fields})
            try:
                owner = login(owner_pw)
                self.assertIn(b'Security &amp; users',req('GET','/',owner)[2])
                self.assertEqual(change(owner,'create',username='alice',role='standard',new=user_pw,confirm=user_pw)[0],303)
                self.assertEqual(change(owner,'create',username='bob',role='guest',new=user_pw,confirm=user_pw)[0],303)
                self.assertEqual(change(owner,'mode',mode='shared')[0],303)
                self.assertEqual(browser_policy.load_mode(browser_policy.paths(path)[1]),'shared')
                self.assertEqual(req('GET','/api/meta',owner)[0],401)
                owner=login(owner_pw,'owner'); alice=login(user_pw,'alice'); bob=login(user_pw,'bob')
                self.assertEqual(req('GET','/api/meta',login('0384','owner'))[0],200)
                self.assertEqual(req('POST','/login',body={'csrf':csrf,'username':'alice','password':'0384'})[1]['Location'],'/login?failed=1')
                self.assertEqual(req('GET','/api/meta',owner)[0],200)
                for c in (alice,bob):
                    self.assertEqual(req('GET','/',c)[1]['Location'],'/profile')
                    for endpoint in ('/api/meta','/api/vault','/users','/account'):
                        self.assertEqual(req('GET',endpoint,c)[0],403,endpoint)
                    self.assertEqual(req('POST','/api/observations',c,{'x':'y'})[0],403)
                    self.assertEqual(change(c,'delete',username='alice')[0],403)
                    self.assertEqual(req('POST','/account',c,{'csrf':csrf,'action':'remove-pin','current':owner_pw})[0],403)
                self.assertIn(b'alice',req('GET','/profile',alice)[2]); self.assertNotIn(b'bob',req('GET','/profile',alice)[2])
                self.assertNotIn(b'Change my password',req('GET','/profile',bob)[2])
                form={'csrf':csrf,'current':user_pw,'new':replacement,'confirm':replacement}
                self.assertEqual(req('POST','/profile',bob,form)[0],403)
                self.assertEqual(req('POST','/profile',alice,form,Origin='https://evil.example')[0],403)
                self.assertEqual(req('POST','/profile',alice,form)[0],303)
                self.assertEqual(req('GET','/profile',alice)[0],303)
                alice=login(replacement,'alice')
                self.assertEqual(change(owner,'role',username='alice',role='guest')[0],303)
                self.assertEqual(req('GET','/profile',alice)[0],303)
                self.assertIn(b'(guest)',req('GET','/profile',login(replacement,'alice'))[2])
                self.assertEqual(change(owner,'delete',username='bob')[0],303)
                self.assertEqual(req('GET','/profile',bob)[0],303)
                self.assertEqual(change(owner,'mode',mode='personal')[0],303)
                self.assertEqual(req('GET','/api/meta',login(owner_pw))[0],200)
            finally:
                server.shutdown(); thread.join(5); server.server_close()
