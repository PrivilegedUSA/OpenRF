import http.client
from email.message import Message
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from openrf import browser_policy, medical_id
from openrf.browser_password import provision
from openrf.browser_sessions import BrowserSessions, SESSION_SECONDS
from openrf.server import create_server
from openrf.storage import Repository


class OwnerLockTests(unittest.TestCase):
    def test_idle_only_explicit_activity_and_absolute_limit(self):
        sessions = BrowserSessions(8765, 60)
        headers = Message()
        with patch('openrf.browser_sessions.time.monotonic', return_value=100):
            headers['Cookie'] = sessions.issue(headers).split(';')[0]
        with patch('openrf.browser_sessions.time.monotonic', return_value=150):
            self.assertTrue(sessions.valid(headers))
        with patch('openrf.browser_sessions.time.monotonic', return_value=159):
            self.assertTrue(sessions.activity(headers))
        with patch('openrf.browser_sessions.time.monotonic', return_value=218):
            self.assertTrue(sessions.valid(headers))
        with patch('openrf.browser_sessions.time.monotonic', return_value=219):
            self.assertFalse(sessions.activity(headers))
            self.assertFalse(sessions.valid(headers))
        sessions = BrowserSessions(8765, 0)
        with patch('openrf.browser_sessions.time.monotonic', return_value=100):
            headers.replace_header('Cookie', sessions.issue(headers).split(';')[0])
        with patch('openrf.browser_sessions.time.monotonic', return_value=100+SESSION_SECONDS-1):
            self.assertTrue(sessions.activity(headers))
        with patch('openrf.browser_sessions.time.monotonic', return_value=100+SESSION_SECONDS):
            self.assertFalse(sessions.valid(headers))

    def test_timeout_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'runtime' / 'owner.idle'
            self.assertEqual(browser_policy.load_idle_minutes(path), 10)
            for minutes in (0, 1, 120):
                browser_policy.save_idle_minutes(path, minutes)
                self.assertEqual(browser_policy.load_idle_minutes(path), minutes)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            for bad in (-1, 121, True, '10'):
                with self.assertRaises(ValueError): browser_policy.save_idle_minutes(path, bad)
            path.write_text('bad\n')
            with self.assertRaises(ValueError): browser_policy.load_idle_minutes(path)
            path.unlink(); path.symlink_to('/dev/null')
            with self.assertRaises(OSError): browser_policy.load_idle_minutes(path)

    def test_real_http_lock_and_idle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = Repository(root / 'data.sqlite3')
            server = create_server(repo, port=0)
            server.browser_password = provision(root/'runtime'/'owner.json', 'synthetic-owner-password-161')
            server.browser_sessions = BrowserSessions(server.server_port, 60)
            thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
            origin = f'http://127.0.0.1:{server.server_port}'
            sessions = server.browser_sessions
            def req(method, path, headers=None, body=None):
                c = http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                try:
                    c.request(method,path,body,headers or {})
                    r=c.getresponse();return r.status,dict(r.getheaders()),r.read()
                finally: c.close()
            def post(path, cookie='', password=None, origin_value=origin, csrf=None):
                values={'csrf':sessions.form_token if csrf is None else csrf}
                if password is not None: values['password']=password
                return req('POST',path,{'Origin':origin_value,'Cookie':cookie,'Content-Type':'application/x-www-form-urlencoded'},urlencode(values))
            def login(): return post('/login',password='synthetic-owner-password-161')[1]['Set-Cookie'].split(';')[0]
            try:
                cookie=login(); auth={'Cookie':cookie}
                self.assertIn(b'Lock device',req('GET','/',auth)[2])
                self.assertEqual(req('GET','/session-status',auth)[0],200)
                self.assertEqual(post('/session-activity',cookie,csrf='wrong')[0],403)
                self.assertEqual(post('/lock',cookie,origin_value='http://evil.example')[0],403)
                self.assertEqual(post('/session-activity',cookie)[0],200)
                status, headers, _ = post('/lock',cookie)
                self.assertEqual((status,headers['Location']),(303,'/login?locked=1'))
                self.assertEqual(req('GET','/api/meta',auth)[0],401)
                self.assertEqual(req('GET','/session-status',auth)[0],401)
                self.assertEqual(post('/session-activity',cookie)[0],401)
                self.assertEqual(req('GET','/api/health')[0],200)
                self.assertEqual(req('GET','/api/meta',{'Authorization':'Bearer '+server.admin_token})[0],200)
                page=req('GET','/login?locked=1')[2]
                self.assertIn(b'Device locked',page); self.assertIn(b'owner-clock',page)
                self.assertNotIn(b'Emergency Medical ID',page)
                medical_id.change(repo,{'action':'save','confirmed':True,'revision':0,'fields':{'allergies':'fixture only'},'enabled':True})
                page=req('GET','/login?locked=1')[2]
                self.assertIn(b'Emergency Medical ID',page); self.assertNotIn(b'fixture only',page)
                self.assertEqual(req('GET','/medical-id')[0],200)
                cookie=login();auth={'Cookie':cookie}
                with sessions._lock:
                    key=next(iter(sessions._sessions)); expiry,_=sessions._sessions[key]
                    sessions._sessions[key]=(expiry,time.monotonic()-61)
                self.assertEqual(req('GET','/api/meta',auth)[0],401)
                self.assertEqual(post('/session-activity',cookie)[0],401)
                self.assertEqual(req('GET','/api/meta',{'Cookie':login()})[0],200)
                server.browser_mode='open'
                cookie=login() if server.browser_mode=='personal' else req('GET','/login')[1]['Set-Cookie'].split(';')[0]
                self.assertNotIn(b'Lock device',req('GET','/',{'Cookie':cookie})[2])
                self.assertEqual(post('/lock',cookie)[0],403)
            finally:
                server.shutdown();thread.join(5);server.server_close()
