import http.client
from email.message import Message
from pathlib import Path
import re
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from openrf.browser_password import provision
from openrf.browser_sessions import BrowserSessions, SESSION_SECONDS
from openrf.server import create_server
from openrf.storage import Repository

PASSWORD = 'synthetic-owner-password-159'


class SessionTests(unittest.TestCase):
    def test_expiry_rotation_and_revocation(self):
        s = BrowserSessions(8765)
        h = Message()
        with patch('openrf.browser_sessions.time.monotonic', return_value=100):
            cookie = s.issue(h).split(';')[0]
            h['Cookie'] = cookie
            self.assertTrue(s.valid(h))
            new = s.issue(h).split(';')[0]
            self.assertFalse(s.valid(h))
            h.replace_header('Cookie', new)
            self.assertTrue(s.valid(h))
            self.assertIn('Max-Age=0', s.revoke(h))
            self.assertFalse(s.valid(h))
            h.replace_header('Cookie', s.issue(h).split(';')[0])
        with patch('openrf.browser_sessions.time.monotonic', return_value=100+SESSION_SECONDS):
            self.assertFalse(s.valid(h))
        self.assertFalse(BrowserSessions(8765).valid(h))

    def test_capacity_and_duplicate_cookies(self):
        s = BrowserSessions(8765)
        h = Message()
        first = s.issue(h).split(';')[0]
        for _ in range(8):
            latest = s.issue(h).split(';')[0]
        h['Cookie'] = first
        self.assertFalse(s.valid(h))
        h.replace_header('Cookie', latest+'; '+latest)
        self.assertFalse(s.valid(h))
        h.replace_header('Cookie', latest)
        self.assertTrue(s.valid(h))

    def test_form_rejects_wrong_duplicate_and_unexpected(self):
        s = BrowserSessions(8765)
        self.assertEqual(s.form(urlencode({'csrf':s.form_token,'password':PASSWORD}).encode(),login=True), PASSWORD)
        for raw in (b'csrf=no&password=x', b'csrf=x&csrf=y', b'csrf=%FF', b'csrf=x&password=a&extra=1'):
            self.assertIsNone(s.form(raw,login=True))

    def test_http_login_logout_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            verifier = provision(root/'runtime'/'owner.json', PASSWORD)
            previous_cookie = None
            for _ in range(2):
                server = create_server(Repository(root/'data.sqlite3'),port=0)
                server.browser_password = verifier
                server.browser_sessions = BrowserSessions(server.server_port)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                origin = f'http://127.0.0.1:{server.server_port}'
                def request(method, path, headers=None, body=None):
                    c = http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                    try:
                        c.request(method,path,body=body,headers=headers or {})
                        r=c.getresponse()
                        return r.status,dict(r.getheaders()),r.read()
                    finally:
                        c.close()
                def post(path, values, extra=None):
                    return request('POST',path,{'Origin':origin,'Content-Type':'application/x-www-form-urlencoded',**(extra or {})},urlencode(values))
                try:
                    status,headers,_=request('GET','/')
                    self.assertEqual((status,headers['Location']),(303,'/login'))
                    status,headers,page=request('GET','/login')
                    self.assertEqual(status,200)
                    self.assertIn("form-action 'self'",headers['Content-Security-Policy'])
                    self.assertEqual(headers['Cache-Control'],'no-store')
                    csrf=re.search(rb'name="csrf" value="([^"]+)"',page).group(1).decode()
                    form={'csrf':csrf,'password':PASSWORD}
                    self.assertEqual(request('GET','/login',{'Sec-Fetch-Dest':'iframe'})[0],403)
                    self.assertEqual(post('/login',form,{'Origin':'https://evil.example'})[0],403)
                    expired=post('/login',{'csrf':'invalid','password':PASSWORD})
                    self.assertEqual((expired[0],expired[1]['Location']),(303,'/login?expired=1'))
                    self.assertNotIn('Set-Cookie',expired[1])
                    self.assertEqual(post('/login',{'csrf':'invalid','password':PASSWORD,'extra':'x'})[0],403)
                    self.assertIn(b'sign-in form expired',request('GET','/login?expired=1')[2])
                    nav={'Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'navigate','Sec-Fetch-Dest':'document'}
                    self.assertEqual(request('GET','/?utm_source=example',nav)[1]['Location'],'/login')
                    self.assertEqual(request('GET','/login',nav)[0],200)
                    self.assertEqual(request('GET','/api/meta',nav)[0],403)
                    self.assertEqual(request('GET','/',{**nav,'Sec-Fetch-Dest':'iframe'})[0],403)
                    self.assertEqual(request('GET','/',{**nav,'Sec-Fetch-Mode':'cors'})[0],403)
                    self.assertEqual(request('GET','/',{**nav,'Origin':'https://evil.example'})[0],403)
                    self.assertEqual(post('/login',form,nav)[0],403)
                    self.assertEqual(post('/login',{'csrf':csrf,'password':'wrong'})[1]['Location'],'/login?failed=1')
                    status,headers,_=post('/login',form)
                    self.assertEqual(status,303)
                    self.assertIn('HttpOnly; SameSite=Strict',headers['Set-Cookie'])
                    cookie=headers['Set-Cookie'].split(';')[0]
                    auth={'Cookie':cookie}
                    self.assertEqual(request('GET','/api/meta',auth)[0],200)
                    self.assertIn(b'My Account',request('GET','/',auth)[2])
                    self.assertEqual(request('GET','/api/meta',{'Cookie':cookie,'Sec-Fetch-Site':'cross-site'})[0],403)
                    self.assertEqual(request('DELETE','/api/unknown',auth)[0],403)
                    self.assertEqual(request('POST','/api/unknown',{**auth,'Origin':origin,'Content-Type':'application/json'},'{}')[0],404)
                    self.assertEqual(request('POST','/api/unknown',{**auth,'Origin':'http://evil.example','Content-Type':'application/json'},'{}')[0],403)
                    self.assertEqual(request('GET','/api/meta',{'Authorization':'Bearer '+server.admin_token})[0],200)
                    import base64
                    basic='Basic '+base64.b64encode(('openrf:'+PASSWORD).encode()).decode()
                    self.assertEqual(request('GET','/api/meta',{'Authorization':basic})[0],401)
                    if previous_cookie:
                        self.assertEqual(request('GET','/api/meta',{'Cookie':previous_cookie})[0],401)
                    self.assertEqual(post('/logout',{'csrf':csrf},{'Cookie':cookie,'Origin':'https://evil.example'})[0],403)
                    self.assertEqual(post('/logout',{'csrf':csrf},auth)[0],303)
                    self.assertEqual(request('GET','/api/meta',auth)[0],401)
                    previous_cookie=post('/login',form)[1]['Set-Cookie'].split(';')[0]
                finally:
                    server.shutdown();thread.join(5);server.server_close()
