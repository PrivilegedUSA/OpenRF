"""Default-enabled HTTP auth, before route resolution/body reading, including early routes."""
import base64
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from openrf.local_auth import new_token, publish_token, remove_token, credential_path
from openrf.server import create_server, ROUTER
from openrf.storage import Repository


class CredentialTests(unittest.TestCase):
    def test_random_and_private_atomic_file(self):
        one, two = new_token(), new_token()
        self.assertEqual(len(one), 43)
        self.assertNotEqual(one, two)
        with tempfile.TemporaryDirectory() as tmp:
            p = credential_path(8765, Path(tmp))
            publish_token(p, one)
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)
            self.assertEqual(p.parent.stat().st_mode & 0o777, 0o700)
            publish_token(p, two)
            remove_token(p, one)
            self.assertEqual(p.read_text().strip(), two)
            remove_token(p, two)
            self.assertFalse(p.exists())
            p.parent.chmod(0o755)
            with self.assertRaises(PermissionError):
                publish_token(p, one)

    def test_cleanup_refuses_nonregular_insecure_and_linked_files(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            p = credential_path(8765, Path(tmp))
            token = new_token()
            publish_token(p, token)
            p.chmod(0o644)
            remove_token(p, token)
            self.assertTrue(p.exists())
            p.unlink()
            os.mkfifo(p, 0o600)
            remove_token(p, token)
            self.assertTrue(p.exists())
            p.unlink()
            target = Path(tmp) / 'unrelated'
            target.write_text(token + '\n')
            target.chmod(0o600)
            p.symlink_to(target)
            remove_token(p, token)
            self.assertTrue(p.is_symlink())
            publish_token(p, token)
            self.assertFalse(p.is_symlink())
            remove_token(p, token)
            self.assertTrue(target.exists())
            old = p.parent.with_name('old-runtime')
            p.parent.rename(old)
            p.parent.symlink_to(old, target_is_directory=True)
            with self.assertRaises(OSError):
                publish_token(p, token)

    def test_cli_cleanup_on_startup_failure_before_listener_close(self):
        from openrf.server import main
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as tmp:
            p = credential_path(8765, Path(tmp))
            server = Mock(server_port=8765, admin_token=new_token())
            def check_closed():
                self.assertFalse(p.exists())
            server.server_close.side_effect = check_closed
            with patch('sys.argv', ['openrf', '--db', str(Path(tmp)/'db.sqlite')]), \
                 patch('openrf.server.create_server', return_value=server), \
                 patch('openrf.server.credential_path', return_value=p), \
                 patch('openrf.valhalla_startup.ensure_existing_valhalla', side_effect=RuntimeError('startup failed')):
                with self.assertRaisesRegex(RuntimeError, 'startup failed'):
                    main()
            server.server_close.assert_called_once()
            server.serve_forever.assert_not_called()


class DefaultAuthHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.server = create_server(Repository(Path(cls.tmp.name) / 'db.sqlite3'), port=0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.token = cls.server.admin_token
        cls.bearer = 'Bearer ' + cls.token
        cls.basic = 'Basic ' + base64.b64encode(('openrf:' + cls.token).encode()).decode()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(5)
        cls.server.server_close()
        cls.tmp.cleanup()

    def call(self, method, path, auth=None, extra=None, body=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        headers = dict(extra or {})
        if auth is not None: headers['Authorization'] = auth
        try:
            conn.request(method, path, body=body, headers=headers)
            res = conn.getresponse()
            return res.status, dict(res.getheaders()), res.read()
        finally:
            conn.close()

    def test_default_gate_all_exact_routes_before_dispatch(self):
        with patch.object(ROUTER, 'dispatch', side_effect=AssertionError('unauthenticated dispatch')):
            for method, path in ROUTER.routes:
                if (method, path) == ('GET', '/api/health'): continue
                with self.subTest(method=method, path=path):
                    status, headers, raw = self.call(method, path)
                    self.assertEqual(status, 401)
                    self.assertIn('Basic realm=', headers['WWW-Authenticate'])
                    self.assertEqual(headers['Cache-Control'], 'no-store')
                    self.assertNotIn(self.token.encode(), raw)
                    self.assertEqual(self.call(method, path, self.bearer,
                                               {'Sec-Fetch-Site': 'cross-site'})[0], 403)
            for method, path in [('GET','/api/surveillance/recordings/1/file'), ('GET','/api/surveillance/cameras/1/live'), ('POST','/api/surveillance/cameras/1/probe'), ('DELETE','/api/surveillance/cameras/1'), ('POST','/api/unknown'),('DELETE','/api/unknown'),('GET','/api/unknown')]:
                self.assertEqual(self.call(method,path)[0],401)

    def test_public_health_and_static_only(self):
        status, _, raw = self.call('GET','/api/health')
        self.assertEqual(status,200)
        self.assertEqual(set(json.loads(raw)), {'status','version'})
        self.assertEqual(self.call('GET','/static/app.js')[0],200)
        for path in ('/','/index.html','/api/meta','/api/device/storage'):
            self.assertEqual(self.call('GET',path)[0],401)
            self.assertEqual(self.call('GET',path,self.basic)[0],200)
            self.assertEqual(self.call('GET',path,self.bearer)[0],200)

    def test_wrong_token_query_and_invalid_headers(self):
        for invalid in ('Bearer '+new_token(),'Basic !!!!','Basic '+base64.b64encode(('wrong:'+self.token).encode()).decode(),'Bearer '+self.token+'x','Digest '+self.token):
            self.assertEqual(self.call('GET','/api/meta',invalid)[0],401)
        self.assertEqual(self.call('GET','/api/meta?token='+self.token)[0],401)
        # Duplicated auth headers must not be accepted.
        conn=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        try:
            conn.putrequest('GET','/api/meta');conn.putheader('Authorization',self.bearer);conn.putheader('Authorization',self.bearer);conn.endheaders()
            res=conn.getresponse(); self.assertEqual(res.status,401);res.read()
        finally:conn.close()

    def test_cross_origin_still_rejected_with_valid_credential(self):
        for extra in ({'Host':'evil.example'}, {'Origin':'https://evil.example'}, {'Sec-Fetch-Site':'cross-site'}, {'Sec-Fetch-Site':'same-site'}, {'Origin':f'http://localhost:{self.server.server_port}'}):
            for method,path in [('GET','/api/meta'),('POST','/api/weather/stations'),('DELETE','/api/unknown')]:
                self.assertEqual(self.call(method,path,self.basic,extra)[0],403)
        self.assertEqual(self.call('GET','/api/meta',self.basic,{'Origin':f'http://127.0.0.1:{self.server.server_port}','Sec-Fetch-Site':'same-origin'})[0],200)

    def test_auth_precedes_body_decoding_and_csp(self):
        self.assertEqual(self.call('POST','/api/weather/stations',self.bearer,{'Content-Type':'text/plain'},'bad')[0],400)
        self.assertEqual(self.call('POST','/api/weather/stations',None,{'Content-Type':'text/plain'},'bad')[0],401)
        status, headers, raw = self.call('GET','/',self.basic)
        self.assertEqual(status,200)
        csp=headers['Content-Security-Policy']
        self.assertIn("script-src 'self';",csp)
        self.assertNotIn('unpkg.com',csp)
        for directive in ("object-src 'none'", "base-uri 'none'", "frame-ancestors 'none'", "form-action 'self'"):
            self.assertIn(directive,csp)
        self.assertNotIn(self.token.encode(),raw)

    def test_response_policy_and_admin_frame_rejection(self):
        for path in ('/', '/index.html'):
            for destination in ('iframe', 'frame', 'object', 'embed'):
                status, headers, _ = self.call('GET', path, self.basic, {'Sec-Fetch-Dest':destination})
                self.assertEqual(status,403)
                self.assertEqual(headers['Cross-Origin-Resource-Policy'],'same-origin')
                self.assertIn("frame-src 'none'",headers['Content-Security-Policy'])
            status, headers, _ = self.call('GET',path,self.basic,{'Sec-Fetch-Dest':'document'})
            self.assertEqual(status,200)
            self.assertIn('frame-src https: http://127.0.0.1:*',headers['Content-Security-Policy'])
        for path in ('/api/meta','/api/health','/static/app.js','/static/app.css','/favicon.ico'):
            status, headers, _ = self.call('GET',path,self.basic)
            self.assertEqual(status,200)
            self.assertEqual(headers['Cross-Origin-Resource-Policy'],'same-origin')
            self.assertEqual(headers['X-Frame-Options'],'DENY')
            self.assertIn("frame-src 'none'",headers['Content-Security-Policy'])
        status, headers, _ = self.call('GET','/api/meta',self.basic)
        self.assertIn("default-src 'none'",headers['Content-Security-Policy'])
        self.assertNotIn('https:',headers['Content-Security-Policy'])

    def test_guest_and_admin_credentials_are_not_interchangeable(self):
        library = self.server.survival_library
        root = Path(self.tmp.name) / 'share-fixture'
        root.mkdir(exist_ok=True)
        (root / 'guide.txt').write_text('Public fixture')
        library.set_root(root); library.scan()
        item = library.resources()[0]
        sharing = self.server.survival_sharing
        info = sharing.start('127.0.0.1', [{'file':item['relative_path'],'revision':item['revision']}], 15, 'http', confirm_cleartext=True)
        try:
            from urllib.parse import urlsplit
            guest = 'Basic ' + base64.b64encode(('openrf:' + info['password']).encode()).decode()
            self.assertEqual(self.call('GET','/api/meta',guest)[0],401)
            def guest_request(path, auth):
                c=http.client.HTTPConnection('127.0.0.1',urlsplit(info['url']).port,timeout=5)
                try:
                    c.request('GET',path,headers={'Authorization':auth});r=c.getresponse();r.read();return r.status
                finally:c.close()
            self.assertEqual(guest_request('/',self.basic),401)
            self.assertEqual(guest_request('/',guest),200)
            self.assertEqual(guest_request('/api/meta',guest),404)
        finally:sharing.stop()


    def test_all_registered_pattern_routes_reject_before_dispatch(self):
        # Use a concrete path for each currently registered regex; fail if a
        # new expression requires a different witness or shadows this one.
        from collections import Counter
        checked = Counter()
        with patch.object(ROUTER, 'dispatch', side_effect=AssertionError('unauthenticated dispatch')) as dispatch:
            for route, expression in ROUTER.patterns:
                path = route.path
                for syntax, witness in (
                    ('(?:/[1-9][0-9]{0,9})?', '/341'),
                    ('(?:.*/)?', '341/'),
                    ('([1-9][0-9]{0,9})', '341'),
                    ('(start|stop)', 'start'),
                    ('(record|stop|snapshot)', 'record'),
                    ('[^/]*', '341'), ('.*', '341'), (r'\.', '.'),
                ):
                    path = path.replace(syntax, witness)
                with self.subTest(method=route.method, pattern=route.path):
                    self.assertIsNotNone(expression.fullmatch(path))
                    self.assertIs(ROUTER.match(route.method, path, route.stage), route)
                    status, headers, raw = self.call(route.method, path)
                    self.assertEqual(status, 401)
                    self.assertEqual(headers['Cache-Control'], 'no-store')
                    self.assertNotIn(self.token.encode(), raw)
                    self.assertEqual(self.call(route.method, path, self.bearer,
                                               {'Sec-Fetch-Site': 'cross-site'})[0], 403)
                    checked[route.stage] += 1
            dispatch.assert_not_called()
        self.assertEqual(sum(checked.values()), len(ROUTER.patterns))
        self.assertGreater(checked['early'], 0)

    def test_private_paths_never_served_through_static_aliases(self):
        for path in ('/static/../local-data/openrf.sqlite3',
                     '/static/%2e%2e/local-data/openrf.sqlite3',
                     '/static/../index.html', '/static/index.html',
                     '/static/../__init__.py', '/local-data/openrf.sqlite3',
                     '/.openrf-state/admin.token', '/static/assets/private.txt'):
            with self.subTest(path=path):
                self.assertEqual(self.call('GET', path)[0], 404)
                self.assertEqual(self.call('GET', path, self.bearer)[0], 404)

    def test_http_diagnostics_redact_unrecognized_paths_and_parser_errors(self):
        import io
        import socket
        secret = 'SYNTHETIC_PRIVATE_MARKER_341'
        logs = io.StringIO()
        with patch('sys.stderr', logs):
            self.assertEqual(self.call('GET', '/api/' + secret + '?q=' + secret)[0], 401)
            self.assertEqual(self.call('GET', '/api/meta?q=' + secret, self.bearer)[0], 200)
            self.assertEqual(self.call(secret, '/api/meta')[0], 501)
            with socket.create_connection(('127.0.0.1', self.server.server_port), timeout=5) as sock:
                sock.sendall(('GET /' + secret + ' HTTP/INVALID\r\n\r\n').encode('ascii'))
                sock.shutdown(socket.SHUT_WR)
                received = bytearray()
                while True:
                    chunk = sock.recv(4096)
                    if not chunk:
                        break
                    received.extend(chunk)
                self.assertIn(b'400', received)
        output = logs.getvalue()
        self.assertNotIn(secret, output)
        self.assertNotIn(self.token, output)
        self.assertIn('GET /api/unknown 401', output)
        self.assertIn('GET /api/meta 200', output)
        self.assertIn('HTTP request rejected or interrupted', output)
