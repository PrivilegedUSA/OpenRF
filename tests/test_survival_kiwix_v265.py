import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from http.client import HTTPConnection
from openrf.survival_library import Library
from openrf.survival_kiwix import KiwixReader

# Test double: validates native argv and lifecycle, not real ZIM parsing.
FAKE = '''#!/usr/bin/env python3
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
assert sys.argv[1] == '--address=127.0.0.1'
assert sys.argv[2].startswith('--port=')
assert sys.argv[3].endswith('.zim')
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200);self.end_headers();self.wfile.write(b'fixture')
HTTPServer(('127.0.0.1', int(sys.argv[2].split('=')[1])), Handler).serve_forever()
'''

class KiwixTests(unittest.TestCase):
    def setUp(self):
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
            with self.assertRaisesRegex(ValueError,'changed'):self.reader.start(self.archive.name)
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
