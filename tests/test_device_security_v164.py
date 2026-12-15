"""Device configuration and authorization across actual loopback requests."""
import http.client
from pathlib import Path
import tempfile
import sqlite3
import zipfile
import threading
import unittest
from urllib.parse import urlencode
from email.message import Message

from openrf import browser_policy as policy, browser_password
from openrf.browser_sessions import BrowserSessions
from openrf.browser_users import BrowserUsers
from openrf.server import create_server
from openrf.storage import Repository


class DeviceSecurityTests(unittest.TestCase):
    def test_private_name_and_dim_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'runtime' / 'name'
            self.assertEqual(policy.load_device_name(path), 'OpenRF')
            self.assertEqual(policy.load_dim_minutes(path.with_suffix('.dim')), 0)
            name = 'Pi café <&> 🏕'
            policy.save_device_name(path, name)
            self.assertEqual(policy.load_device_name(path), name)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            for bad in ('', ' x', 'x ', 'a\nb', '\u202efoo', 'a'*49):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    policy.save_device_name(path, bad)
            self.assertEqual(policy.load_device_name(path), name)
            path.chmod(0o644)
            with self.assertRaises(PermissionError): policy.load_device_name(path)
            dim = path.with_suffix('.dim')
            policy.save_idle_minutes(dim, 2)
            self.assertEqual(policy.load_dim_minutes(dim), 2)
            dim.write_text('121\n')
            with self.assertRaises(ValueError): policy.load_dim_minutes(dim)

    def test_private_runtime_excluded_from_backup(self):
        from openrf.local_backup import create, GROUPS
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / 'data'; data.mkdir()
            db = data / 'main.sqlite3'
            with sqlite3.connect(db) as conn:
                conn.execute('CREATE TABLE fixture (value TEXT)')
            path = data / 'runtime' / 'admin-8765.browser.json'
            browser_password.provision(path, 'fixture-owner-backup-164')
            policy.provision_pin(policy.paths(path)[0], '0384')
            policy.save_mode(policy.paths(path)[1], 'personal')
            policy.save_device_name(path.with_suffix('.name'), 'Fixture Pi')
            policy.save_idle_minutes(path.with_suffix('.idle'), 3)
            policy.save_idle_minutes(path.with_suffix('.dim'), 2)
            users = BrowserUsers(path.with_suffix('.users.json'))
            users.change('create', 'alice', 'standard', 'fixture-user-backup-164')
            out = root / 'backup.zip'
            create(db, out, GROUPS, confirmation='CREATE PRIVATE BACKUP')
            with zipfile.ZipFile(out) as archive:
                self.assertIn('data/main.sqlite3', archive.namelist())
                self.assertFalse(any('/runtime/' in n for n in archive.namelist()))
                self.assertFalse(any('admin-8765' in n for n in archive.namelist()))

    def test_configure_idle_revokes_all_roles(self):
        s = BrowserSessions(8765)
        a, b = Message(), Message()
        a['Cookie'] = s.issue(a).split(';')[0]
        b['Cookie'] = s.issue(b, ('guest', 'guest')).split(';')[0]
        s.configure_idle(120)
        self.assertEqual(s.idle_seconds, 120)
        self.assertFalse(s.valid(a)); self.assertFalse(s.valid(b))
        with self.assertRaises(ValueError): s.configure_idle(-1)

    def test_http_settings_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pw = 'fixture-local-owner-164'
            path = root / 'runtime' / 'owner.json'
            browser_password.provision(path, pw)
            old_cookie = None
            for run in range(2):
                server = create_server(Repository(root/'data.sqlite3'), port=0)
                server.browser_password_file = path
                server.browser_password = browser_password.load(path)
                server.browser_users = BrowserUsers(path.with_suffix('.users.json'))
                server.browser_mode = policy.load_mode(policy.paths(path)[1])
                server.browser_device_name = policy.load_device_name(path.with_suffix('.name'))
                server.browser_idle_minutes = policy.load_idle_minutes(path.with_suffix('.idle'))
                server.browser_dim_minutes = policy.load_dim_minutes(path.with_suffix('.dim'))
                server.browser_sessions = BrowserSessions(server.server_port, 0 if server.browser_mode == 'open' else server.browser_idle_minutes * 60)
                thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
                csrf = server.browser_sessions.form_token
                origin = f'http://127.0.0.1:{server.server_port}'
                def req(method, endpoint, cookie=None, body=None, **extra):
                    headers = {'Cookie':cookie} if cookie else {}
                    if body is not None: headers.update({'Origin':origin,'Content-Type':'application/x-www-form-urlencoded'})
                    headers.update(extra)
                    conn = http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                    try:
                        conn.request(method,endpoint,urlencode(body) if body is not None else None,headers)
                        r=conn.getresponse(); return r.status,dict(r.getheaders()),r.read()
                    finally: conn.close()
                def login():
                    r=req('POST','/login',body={'csrf':csrf,'password':pw})
                    self.assertEqual(r[0],303)
                    return r[1]['Set-Cookie'].split(';')[0]
                def change(cookie, action, **fields):
                    return req('POST','/users',cookie,{'csrf':csrf,'current':pw,'action':action,**fields})
                try:
                    if run:
                        self.assertEqual(server.browser_device_name,'Home Pi <&> 🏕')
                        self.assertEqual(server.browser_idle_minutes,3)
                        self.assertEqual(server.browser_dim_minutes,2)
                        self.assertEqual(server.browser_mode,'personal')
                        self.assertEqual(req('GET','/api/meta',old_cookie)[0],401)
                        page=req('GET','/login')[2]
                        self.assertIn('Home Pi &lt;&amp;&gt; 🏕'.encode(),page)
                        self.assertIn(b'id="lock-dim-minutes" hidden>2',page)
                        self.assertEqual(req('GET','/api/meta',login())[0],200)
                        continue
                    self.assertEqual(req('GET','/users')[0],303)
                    self.assertEqual(change(None,'name',name='No access')[0],403)
                    owner=login(); second=login()
                    status,headers,page=req('GET','/users',owner)
                    self.assertEqual(status,200)
                    self.assertIn(b'Device name and lock settings',page)
                    self.assertIn(b'id="owner-lock-form"',page)
                    self.assertIn(b'/static/frontend-core.js',page)
                    self.assertIn("connect-src 'self'",headers['Content-Security-Policy'])
                    self.assertIn(b'id="owner-lock-form"',req('GET','/account',owner)[2])
                    self.assertEqual(req('POST','/users',owner,{'csrf':csrf,'current':pw,'action':'name','name':'Bad'},Origin='https://evil.example')[0],403)
                    self.assertIn(b'not accepted',req('POST','/users',owner,{'csrf':csrf,'current':'wrong','action':'name','name':'Bad'})[2])
                    self.assertEqual(change(owner,'name',name='Home Pi <&> 🏕')[0],303)
                    self.assertIn('Home Pi &lt;&amp;&gt; 🏕'.encode(),req('GET','/users',owner)[2])
                    self.assertIn(b'Choose a device name',change(owner,'name',name='x\ny')[2])
                    self.assertIn(b'Choose whole minutes',change(owner,'idle',minutes='121')[2])
                    self.assertEqual(change(owner,'dim',minutes='2')[0],303)
                    self.assertEqual(change(owner,'idle',minutes='3')[0],303)
                    for c in (owner,second): self.assertEqual(req('GET','/api/meta',c)[0],401)
                    owner=login()
                    self.assertEqual(server.browser_sessions.idle_seconds,180)
                    self.assertIn(b'Type OPEN',change(owner,'open',confirmation='yes')[2])
                    self.assertEqual(server.browser_mode,'personal')
                    self.assertIn(b'Choose Personal',change(owner,'mode',mode='open')[2])
                    self.assertEqual(change(owner,'open',confirmation='OPEN')[0],303)
                    self.assertEqual(server.browser_sessions.idle_seconds,0)
                    self.assertEqual(req('GET','/api/meta',owner)[0],401)
                    r=req('GET','/login'); self.assertEqual(r[0],303)
                    owner=r[1]['Set-Cookie'].split(';')[0]
                    self.assertIn(b'data-session-mode="open"',req('GET','/',owner)[2])
                    self.assertEqual(req('GET','/api/meta',owner)[0],200)
                    self.assertEqual(change(owner,'mode',mode='personal')[0],303)
                    self.assertEqual(server.browser_sessions.idle_seconds,180)
                    self.assertEqual(req('GET','/api/meta',owner)[0],401)
                    self.assertEqual(req('GET','/login')[0],200)
                    old_cookie=login()
                finally:
                    server.shutdown(); thread.join(5); server.server_close()
