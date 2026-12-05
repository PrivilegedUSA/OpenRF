"""Request admission, bounded drain and recovery lock ownership on shutdown."""
from http.client import HTTPConnection
import socket
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from unittest.mock import Mock, patch

from openrf import server
from openrf.restore import exclusive_lock


class HttpDrainTests(unittest.TestCase):
    def make_server(self, handler):
        http = server.OpenRFHTTPServer(('127.0.0.1', 0), handler)
        http.request_drain_timeout = .03
        self.addCleanup(http.server_close)
        return http

    def test_active_http_request_defers_services_and_recovery_lock(self):
        entered, release = threading.Event(), threading.Event()
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                entered.set()
                if not release.wait(5):
                    raise RuntimeError('fixture timed out')
                self.server.weather_receiver.use()
                self.send_response(204)
                self.end_headers()
            def log_message(self, *args): pass
        http = self.make_server(Handler)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / 'db.sqlite3'
        lock = exclusive_lock(path)
        lock.__enter__()
        http.recovery_lock = lock
        http.weather_receiver = Mock()
        serving = threading.Thread(target=http.handle_request, daemon=True)
        serving.start()
        client = HTTPConnection('127.0.0.1', http.server_port, timeout=5)
        try:
            client.request('GET', '/')
            self.assertTrue(entered.wait(2))
            serving.join(2)
            self.assertFalse(serving.is_alive())
            with self.assertLogs(level='WARNING'):
                self.assertFalse(http.server_close())
            self.assertEqual(http.socket.fileno(), -1)
            http.weather_receiver.close.assert_not_called()
            self.assertIn(http, server._incomplete_shutdowns)
            with self.assertRaises(ValueError):
                with exclusive_lock(path): pass
            # A socket accepted just before shutdown cannot start a handler.
            a, b = socket.socketpair()
            try:
                b.settimeout(1)
                http.process_request(a, ('127.0.0.1', 1))
                self.assertEqual(b.recv(1), b'')
                self.assertEqual(http._active_requests, 1)
            finally:
                a.close(); b.close()
            release.set()
            self.assertEqual(client.getresponse().status, 204)
            with http._request_condition:
                self.assertTrue(http._request_condition.wait_for(lambda: http._active_requests == 0, 2))
            self.assertTrue(http.server_close())
            self.assertEqual(http.weather_receiver.method_calls, [unittest.mock.call.use(), unittest.mock.call.close()])
            self.assertNotIn(http, server._incomplete_shutdowns)
            with exclusive_lock(path): pass
        finally:
            release.set()
            client.close()
            serving.join(2)
            http.request_drain_timeout = 2
            http.server_close()

    def test_failed_thread_launch_does_not_strand_request_slot(self):
        http = self.make_server(BaseHTTPRequestHandler)
        a, b = socket.socketpair()
        try:
            with patch('socketserver.threading.Thread.start', side_effect=RuntimeError('fixture')):
                with self.assertRaises(RuntimeError):
                    http.process_request(a, ('127.0.0.1', 1))
            self.assertEqual(http._active_requests, 0)
            self.assertTrue(http.server_close())
        finally:
            a.close(); b.close()

    def test_failed_handler_releases_request_slot(self):
        entered = threading.Event()
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                entered.set()
                raise RuntimeError('private fixture')
        http = self.make_server(Handler)
        a, b = socket.socketpair()
        try:
            b.settimeout(2)
            with self.assertLogs(level='WARNING') as logs:
                http.process_request(a, ('127.0.0.1', 1))
                b.sendall(b'GET / HTTP/1.0\r\n\r\n')
                self.assertTrue(entered.wait(2))
                with http._request_condition:
                    self.assertTrue(http._request_condition.wait_for(lambda: http._active_requests == 0, 2))
            self.assertNotIn('private fixture', '\n'.join(logs.output))
            self.assertEqual(b.recv(1), b'')
            self.assertTrue(http.server_close())
        finally:
            a.close(); b.close()

    def test_live_camera_shutdown_reaps_silent_preview_process(self):
        # Real HTTP handler and real child process, with synthetic silent input.
        import subprocess
        import sys
        from openrf.storage import Repository
        with tempfile.TemporaryDirectory() as tmp:
            http = server.create_server(Repository(Path(tmp) / 'db.sqlite3'), 0, require_auth=False)
            camera = http.surveillance_store.save({'name':'FIXTURE', 'rtsp_url':'rtsp://192.168.1.42/live'})
            started = threading.Event()
            children = []
            popen = subprocess.Popen
            def launch(*args, **kwargs):
                child = popen([sys.executable, '-c', 'import time; time.sleep(30)'], **kwargs)
                children.append(child)
                started.set()
                return child
            thread = threading.Thread(target=http.serve_forever, kwargs={'poll_interval':.02}, daemon=True)
            thread.start()
            client = HTTPConnection('127.0.0.1', http.server_port, timeout=5)
            try:
                with patch('openrf.surveillance.capability_report', return_value={'rtsp_mjpeg_preview':True}), \
                     patch('openrf.surveillance.shutil.which', return_value='/usr/bin/ffmpeg'), \
                     patch('openrf.surveillance.subprocess.Popen', side_effect=launch):
                    client.request('GET', f"/api/surveillance/cameras/{camera['id']}/live")
                    response = client.getresponse()
                    self.assertEqual(response.status, 200)
                    self.assertTrue(started.wait(2))
                    http.shutdown(); thread.join(2)
                    self.assertTrue(http.server_close())
                    self.assertIsNotNone(children[0].poll())
                    self.assertTrue(children[0].stdout.closed)
                    self.assertEqual(response.read(), b'')
                    self.assertEqual(http._active_requests, 0)
                    self.assertFalse(http._live_streams)
                    self.assertFalse(http.surveillance_previews.active)
                    self.assertTrue(http.surveillance_previews.semaphore.acquire(blocking=False))
                    http.surveillance_previews.semaphore.release()
                    with exclusive_lock(Path(tmp) / 'db.sqlite3'): pass
            finally:
                client.close()
                for child in children:
                    if child.poll() is None:
                        child.kill(); child.wait(timeout=2)
                http.shutdown(); thread.join(2); http.server_close()

    def test_shared_usb_viewer_cancels_without_stopping_recording(self):
        from openrf.surveillance_recording import SharedUSBPreview
        relay = SharedUSBPreview.__new__(SharedUSBPreview)
        relay.lock = threading.Lock()
        relay.listeners = set()
        relay.closed = threading.Event()
        cancelled = threading.Event()
        output = Mock()
        viewer = threading.Thread(target=relay.stream_to, args=(output,), kwargs={'cancelled':cancelled.is_set}, daemon=True)
        viewer.start()
        cancelled.set(); viewer.join(2)
        self.assertFalse(viewer.is_alive())
        self.assertFalse(relay.closed.is_set())
        self.assertFalse(relay.listeners)
        output.write.assert_not_called()

    def test_preview_slot_released_when_headers_fail(self):
        from openrf.routes.surveillance import live
        from openrf.surveillance import PreviewSlots
        handler = Mock()
        handler.path = '/api/surveillance/cameras/1/live'
        handler.headers = {}
        handler.server.surveillance_store.get_source.return_value = {'id':1,'source':'RTSP','location':'rtsp://192.168.1.42/live'}
        slots = PreviewSlots(capacity=1)
        handler.server.surveillance_previews = slots
        handler.server.register_live_stream.return_value = True
        handler.end_headers.side_effect = BrokenPipeError()
        camera_match = Mock()
        camera_match.group.return_value = '1'
        with patch('openrf.surveillance.capability_report', return_value={'rtsp_mjpeg_preview':True}):
            live(handler, None, camera_match)
        self.assertTrue(slots.semaphore.acquire(blocking=False))
        slots.semaphore.release()
