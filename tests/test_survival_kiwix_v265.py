import json
import os
import socket
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from http.client import HTTPConnection
from openrf.survival_library import Library
from openrf.survival_kiwix import KiwixReader, native_child_environment, owns_loopback_listener

# Test double: validates native argv and lifecycle, not real ZIM parsing.
FAKE = '''#!/usr/bin/env python3
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
assert sys.argv[1] == '--address=127.0.0.1'
assert sys.argv[2].startswith('--port=')
assert sys.argv[3].endswith('.zim')
with open(sys.argv[3], 'rb') as archive:
    assert archive.read(4) == b'ZIM\\x04'
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200);self.end_headers();self.wfile.write(b'fixture')
HTTPServer(('127.0.0.1', int(sys.argv[2].split('=')[1])), Handler).serve_forever()
'''

class KiwixTests(unittest.TestCase):
    def setUp(self):
        # Test-only trusted Python executable; kernel enforcement tested separately.
        from unittest.mock import patch as test_patch
        policy = test_patch('openrf.survival_kiwix.isolation_mode', return_value='trusted-local')
        policy.start(); self.addCleanup(policy.stop)
        tmp = tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.media = self.base/'media';self.media.mkdir()
        self.archive = self.media/'sample archive.zim';self.archive.write_bytes(b'ZIM\x04fixture')
        (self.media/'wrong.zim').write_bytes(b'invalid')
        self.library = Library(self.base/'library.sqlite3');self.library.set_root(self.media);self.library.scan()
        self.reader = KiwixReader(self.library);self.addCleanup(self.reader.close)
        self.fake = self.base/'kiwix-serve';self.fake.write_text(FAKE);self.fake.chmod(0o700)
    def test_missing_dependency(self):
        with patch('openrf.survival_kiwix.shutil.which',return_value=None):
            self.assertFalse(self.reader.status()['installed'])
            with self.assertRaisesRegex(ValueError,'not installed'): self.reader.start(self.archive.name)
    def test_validation(self):
        with patch('openrf.survival_kiwix.shutil.which',return_value=str(self.fake)):
            for path in ['../outside.zim','/etc/passwd','unknown.zim','wrong.zim']:
                with self.subTest(path=path),self.assertRaises(ValueError):self.reader.start(path)
            self.archive.write_bytes(b'ZIM\x04changed')
            with self.assertRaisesRegex(ValueError,'[Cc]hanged'):self.reader.start(self.archive.name)
    def test_start_http_stop(self):
        with patch('openrf.survival_kiwix.shutil.which',return_value=str(self.fake)):
            status=self.reader.start(self.archive.name);self.assertEqual(status['state'],'running')
            proc=self.reader.process
            conn=HTTPConnection('127.0.0.1',self.reader.port,timeout=2)
            try:
                conn.request('GET','/');self.assertEqual(conn.getresponse().read(),b'fixture')
            finally:conn.close()
            self.assertEqual(self.reader.stop()['state'],'stopped');self.assertIsNotNone(proc.poll())
    def test_disconnect_and_cleanup(self):
        with patch('openrf.survival_kiwix.shutil.which',return_value=str(self.fake)):
            self.reader.start(self.archive.name);proc=self.reader.process
            self.media.rename(self.base/'removed')
            status=self.reader.status();self.assertEqual(status['state'],'failed');self.assertIsNone(status['url']);self.assertIsNotNone(proc.poll())
    def test_process_failure(self):
        self.fake.write_text('#!/bin/sh\nexit 2\n')
        with patch('openrf.survival_kiwix.shutil.which',return_value=str(self.fake)):
            with self.assertRaisesRegex(ValueError,'exited'):self.reader.start(self.archive.name)
            self.assertEqual(self.reader.status()['state'],'failed')
            self.assertIsNone(self.reader.process)

    def test_listener_must_belong_to_selected_child(self):
        with patch('openrf.survival_kiwix.shutil.which',return_value=str(self.fake)):
            state = self.reader.start(self.archive.name)
            self.assertEqual(state['state'], 'running')
            proc = self.reader.process
            self.assertTrue(owns_loopback_listener(proc, self.reader.port))
            with socket.socket() as unrelated:
                unrelated.bind(('127.0.0.1', 0)); unrelated.listen()
                self.assertFalse(owns_loopback_listener(proc, unrelated.getsockname()[1]))
            self.reader.stop()
            self.assertFalse(owns_loopback_listener(proc, 12345))

    def test_ownership_loss_revokes_reader_session(self):
        with patch('openrf.survival_kiwix.shutil.which',return_value=str(self.fake)):
            self.reader.start(self.archive.name); proc = self.reader.process
            with patch('openrf.survival_kiwix.owns_loopback_listener',return_value=False):
                state = self.reader.status()
                self.assertEqual(state['state'], 'failed')
                self.assertIsNone(state['url']); self.assertIsNone(state['session'])
                self.assertIn('ownership lost', state['error'])
                self.assertIsNotNone(proc.poll())

    def test_unverified_start_never_probes_http(self):
        with patch('openrf.survival_kiwix.shutil.which',return_value=str(self.fake)), \
             patch('openrf.survival_kiwix.owns_loopback_listener',return_value=False), \
             patch('openrf.survival_kiwix.time.monotonic',side_effect=[0,1,9]), \
             patch('openrf.survival_kiwix.http.client.HTTPConnection') as http:
            with self.assertRaisesRegex(ValueError,'verified loopback listener'):
                self.reader.start(self.archive.name)
            http.assert_not_called()
            self.assertIsNone(self.reader.process)
            self.assertIsNone(self.reader.status()['url'])

    def test_policy_disables_start_before_process_launch(self):
        with patch.dict(os.environ, {'OPENRF_DISABLE_NATIVE_KIWIX':'1'}), \
             patch('openrf.survival_kiwix.subprocess.Popen') as launch:
            self.assertFalse(self.reader.status()['enabled'])
            self.assertEqual(self.reader.status()['access'], 'disabled')
            with self.assertRaisesRegex(ValueError,'disabled by hardened launch policy'):
                self.reader.start(self.archive.name)
            launch.assert_not_called()
            self.assertIsNone(self.reader.status()['url'])

    def test_policy_revokes_running_reader(self):
        with patch.dict(os.environ, {'OPENRF_DISABLE_NATIVE_KIWIX':'0'}), \
             patch('openrf.survival_kiwix.shutil.which',return_value=str(self.fake)):
            state=self.reader.start(self.archive.name); proc=self.reader.process
            self.assertTrue(state['enabled'])
            self.assertEqual(state['access'],'unauthenticated_loopback')
            with patch.dict(os.environ, {'OPENRF_DISABLE_NATIVE_KIWIX':'1'}):
                state=self.reader.status()
                self.assertEqual(state['state'],'failed')
                self.assertIsNone(state['url']);self.assertIsNone(state['session'])
                self.assertIsNotNone(proc.poll())

    def test_other_ipv4_address_on_same_port_rejected(self):
        with patch('openrf.survival_kiwix.shutil.which',return_value=str(self.fake)):
            self.reader.start(self.archive.name)
            with socket.socket() as other:
                other.bind(('127.0.0.2',self.reader.port));other.listen()
                self.assertFalse(owns_loopback_listener(self.reader.process,self.reader.port))

    def test_ipv6_listener_on_same_port_rejected(self):
        with patch('openrf.survival_kiwix.shutil.which',return_value=str(self.fake)):
            self.reader.start(self.archive.name)
            try:
                with socket.socket(socket.AF_INET6) as other:
                    other.setsockopt(socket.IPPROTO_IPV6,socket.IPV6_V6ONLY,1)
                    other.bind(('::1',self.reader.port));other.listen()
                    self.assertFalse(owns_loopback_listener(self.reader.process,self.reader.port))
            except OSError as exc:
                self.skipTest(f'IPv6 socket unavailable: {exc}')

    def test_native_environment_is_allowlisted(self):
        with patch.dict(os.environ, {'PATH':'/usr/bin:/bin', 'HOME':'/home/operator',
                                    'LANG':'C', 'LC_MESSAGES':'C', 'TZ':'UTC',
                                    'OPENRF_ADMIN_TOKEN':'fixture-secret',
                                    'API_TOKEN':'fixture-secret', 'HTTPS_PROXY':'fixture-proxy',
                                    'LD_PRELOAD':'fixture-loader', 'PYTHONPATH':'fixture-path',
                                    'LC_SECRET':'fixture-secret'}, clear=True):
            self.assertEqual(native_child_environment(), {
                'PATH':'/usr/bin:/bin', 'LANG':'C',
                'LC_MESSAGES':'C', 'TZ':'UTC'})

    def test_real_child_inherits_no_privilege_gain_or_secrets(self):
        # A real Linux subprocess running the test double, not native Kiwix.
        self.fake.write_text(FAKE.replace('import sys', """import sys, os
from pathlib import Path
assert 'OPENRF_ADMIN_TOKEN' not in os.environ
assert 'API_TOKEN' not in os.environ
assert 'HTTPS_PROXY' not in os.environ
assert 'PYTHONPATH' not in os.environ
assert os.getcwd() == os.environ['HOME']
assert Path(os.environ['HOME']).name.startswith('openrf-kiwix-')
assert os.umask(0o077) == 0o077
assert 'NoNewPrivs:\t1' in Path('/proc/self/status').read_text()
"""))
        with patch.dict(os.environ, {'OPENRF_ADMIN_TOKEN':'fixture-secret',
                                     'API_TOKEN':'fixture-secret',
                                     'HTTPS_PROXY':'fixture-proxy',
                                     'PYTHONPATH':'fixture-path'}), \
             patch('openrf.survival_kiwix.shutil.which', return_value=str(self.fake)):
            state = self.reader.start(self.archive.name)
            self.assertEqual(state['state'], 'running')
            self.assertEqual(state['access'], 'unauthenticated_loopback')
            status = Path(f'/proc/{self.reader.process.pid}/status').read_text()
            self.assertIn('NoNewPrivs:\t1', status)
            self.assertTrue(owns_loopback_listener(self.reader.process, self.reader.port))

    def test_hardened_launcher_failure_does_not_publish_reader(self):
        self.fake.write_text('#!/bin/sh\nexit 125\n')
        with patch('openrf.survival_kiwix.shutil.which', return_value=str(self.fake)):
            with self.assertRaisesRegex(ValueError, 'hardened startup'):
                self.reader.start(self.archive.name)
            state = self.reader.status()
            self.assertEqual(state['state'], 'failed')
            self.assertIsNone(state['url'])
            self.assertIsNone(state['session'])
            self.assertIsNone(self.reader.process)
