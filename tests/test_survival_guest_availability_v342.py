"""Guest transport and fail-closed recovery regressions (real local sockets)."""
import socket
import sqlite3
import subprocess
import ssl
import shutil
import threading
import time
import unittest
from contextlib import closing
from unittest.mock import patch

import test_survival_sharing_v271 as fixture
from openrf import survival_sharing as sharing


class GuestAvailabilityTests(unittest.TestCase):
    setUp = fixture.SharingTests.setUp
    choose = fixture.SharingTests.choose
    start = fixture.SharingTests.start
    request = fixture.SharingTests.request

    def wait_for(self, condition, timeout=4):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if condition():
                return
            time.sleep(.01)
        self.fail('Guest condition did not become true')

    def connect(self, source='127.0.0.1'):
        conn = socket.create_connection(('127.0.0.1', self.port), timeout=2,
                                        source_address=(source, 0))
        self.addCleanup(conn.close)
        return conn

    def active_count(self):
        server = self.sharing.session.server
        with server.connections_lock:
            return len(server.connections)

    def test_absolute_header_deadline_releases_dripping_client(self):
        with patch.object(sharing, 'HEADER_TIMEOUT', .45):
            self.start('a.txt')
            conn = self.connect()
            conn.sendall(b'GET / HTTP/1.1\r\nX-Drip: ')
            self.wait_for(lambda: self.active_count() == 1)
            deadline = time.monotonic() + 2
            # Keep sending faster than an ordinary per-recv timeout.
            while time.monotonic() < deadline and self.active_count():
                try:
                    conn.sendall(b'x')
                except OSError:
                    break
                time.sleep(.05)
            self.wait_for(lambda: self.active_count() == 0, 1)
            self.assertEqual(conn.recv(1), b'')
            self.assertEqual(self.request()[0], 200)

    def test_header_byte_budget(self):
        with patch.object(sharing, 'MAX_HEADER_BYTES', 512):
            self.start('a.txt')
            conn = self.connect()
            conn.sendall(b'GET / HTTP/1.1\r\nX-Large: ' + b'x' * 2048)
            try:
                self.assertEqual(conn.recv(1), b'')
            except ConnectionResetError:
                pass
            self.wait_for(lambda: self.active_count() == 0)
            self.assertEqual(self.request()[0], 200)

    def test_per_ip_and_global_connection_limits(self):
        self.start('a.txt')
        for _ in range(sharing.MAX_PER_CLIENT):
            self.connect()
        self.wait_for(lambda: self.active_count() == sharing.MAX_PER_CLIENT)
        rejected = self.connect()
        self.assertEqual(rejected.recv(1), b'')
        # Other source addresses still have capacity.
        other = self.connect('127.0.0.2')
        other.sendall(f'GET / HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\n\r\n'.encode())
        self.assertIn(b'401', other.recv(4096).split(b'\r\n', 1)[0])
        self.wait_for(lambda: self.active_count() == sharing.MAX_PER_CLIENT)
        for _ in range(sharing.MAX_PER_CLIENT):
            self.connect('127.0.0.2')
        self.wait_for(lambda: self.active_count() == sharing.MAX_CONNECTIONS)
        overflow = self.connect('127.0.0.3')
        self.assertEqual(overflow.recv(1), b'')

    def test_authentication_precedes_database_and_session_state(self):
        self.start('a.txt')
        session = self.sharing.session
        calls = []
        original = session.validity

        def checked():
            if threading.current_thread() is not session.monitor:
                calls.append(True)
            return original()

        with patch.object(session, 'validity', side_effect=checked):
            for path in ('/', '/file/0', '/not-present', '/api/private'):
                self.assertEqual(self.request(path, auth=False)[0], 401)
            self.assertEqual(self.request(auth=False, method='POST')[0], 401)
            self.assertEqual(self.request(headers={'Authorization': 'Basic invalid'})[0], 401)
            self.assertEqual(calls, [])
            self.assertEqual(self.request()[0], 200)
            self.assertTrue(calls)

    def test_database_lock_pauses_then_resumes_same_session(self):
        self.start('a.txt')
        session = self.sharing.session
        with closing(sqlite3.connect(self.library.db_path)) as db:
            db.execute('BEGIN EXCLUSIVE')
            try:
                # The monitor must observe more than one failed check without revoking.
                self.wait_for(lambda: not session.available.is_set())
                self.assertEqual(self.request(auth=False)[0], 401)
                self.assertEqual(self.request()[0], 503)
                self.assertEqual(self.request('/file/0')[0], 503)
                self.assertEqual(self.sharing.status()['state'], 'paused')
                self.assertNotIn('password', self.sharing.status())
                self.assertTrue(session.alive())
            finally:
                db.rollback()
        self.wait_for(lambda: session.available.is_set())
        self.assertIs(self.sharing.session, session)
        self.assertEqual(self.sharing.status()['password'], self.status['password'])
        self.assertEqual(self.request('/file/0')[:2], (200, b'Water and shelter'))

    def test_root_change_revokes_even_if_original_root_restored(self):
        self.start('a.txt')
        session = self.sharing.session
        other = self.base / 'other'
        other.mkdir()
        self.library.set_root(other)
        self.assertEqual(session.validity(), 'stopped')
        self.library.set_root(self.root)
        self.assertFalse(session.alive())
        self.assertEqual(session.validity(), 'stopped')
        self.wait_for(lambda: session.complete)

    def test_preview_capacity_does_not_block_downloads(self):
        self.start('unsafe.html', 'a.txt')
        session = self.sharing.session
        entries = {item['file']: index for index, item in enumerate(session.files)}
        self.assertTrue(session.render_slot.acquire(False))
        try:
            self.assertEqual(self.request(f'/read/{entries["unsafe.html"]}')[0], 503)
            self.assertEqual(self.request(f'/file/{entries["a.txt"]}')[:2], (200, b'Water and shelter'))
        finally:
            session.render_slot.release()
        self.assertEqual(self.request(f'/read/{entries["unsafe.html"]}')[:2], (200, b'Guide'))

    def test_cleanup_retry_without_admin_action(self):
        self.start('a.txt')
        session = self.sharing.session
        with patch.object(sharing, 'MONITOR_INTERVAL', .05), patch.object(session.zim, 'close', side_effect=[False, True]) as close:
            self.assertFalse(session.stop())
            self.wait_for(lambda: session.complete)
            self.assertEqual(close.call_count, 2)
        self.assertEqual(self.sharing.status()['state'], 'stopped')

    def test_inventory_busy_does_not_queue_guest_file_reads(self):
        self.start('a.txt')
        with self.library.lock:
            self.assertEqual(self.request('/read/0')[0], 503)
            self.assertEqual(self.request('/file/0')[0], 503)
            self.assertEqual(self.request()[0], 200)
        self.assertEqual(self.request('/file/0')[:2], (200, b'Water and shelter'))

    def test_cleanup_timeout_exception_is_retryable(self):
        self.start('a.txt')
        session = self.sharing.session
        with patch.object(sharing, 'MONITOR_INTERVAL', .05), patch.object(
                session.zim, 'close', side_effect=[subprocess.TimeoutExpired('private', 1), True]) as close:
            self.assertFalse(session.stop())
            self.wait_for(lambda: session.complete)
            self.assertEqual(close.call_count, 2)
        self.assertEqual(self.sharing.status()['state'], 'stopped')

    @unittest.skipUnless(shutil.which('openssl'), 'optional OpenSSL unavailable')
    def test_tls_has_same_absolute_header_budget(self):
        from urllib.parse import urlsplit
        with patch.object(sharing, 'HEADER_TIMEOUT', .45):
            status = self.sharing.start('127.0.0.1', self.choose('a.txt'), 15, 'https')
            self.port = urlsplit(status['url']).port
            # Synthetic test endpoint: no credentials transmitted here.
            with ssl._create_unverified_context().wrap_socket(self.connect(), server_hostname='127.0.0.1') as conn:
                conn.sendall(b'GET / HTTP/1.1\r\nX-Drip: ')
                self.wait_for(lambda: self.active_count() == 1)
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline and self.active_count():
                    try:
                        conn.sendall(b'x')
                    except OSError:
                        break
                    time.sleep(.05)
                self.wait_for(lambda: self.active_count() == 0, 1)

    def test_unexpected_worker_error_logs_no_private_details(self):
        self.start('a.txt')
        session = self.sharing.session
        with patch.object(session.server, 'finish_request', side_effect=RuntimeError('private-path-secret')):
            with self.assertLogs('openrf.survival_sharing', level='WARNING') as log:
                conn = self.connect()
                conn.sendall(b'GET /private HTTP/1.1\r\n\r\n')
                try:
                    self.assertEqual(conn.recv(1), b'')
                except ConnectionResetError:
                    pass
                self.wait_for(lambda: self.active_count() == 0)
            self.assertEqual(len(log.output), 1)
            self.assertIn('Unexpected guest sharing worker error', log.output[0])
            self.assertNotIn('private', log.output[0])
            self.assertNotIn('127.0.0.1', log.output[0])
        self.assertEqual(self.request()[0], 200)


if __name__ == '__main__':
    unittest.main()
