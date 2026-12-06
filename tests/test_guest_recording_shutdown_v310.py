"""Real guest transport and injected recording cleanup failures; no physical camera."""
import socket
import sqlite3
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from openrf import server
from openrf.surveillance_recording import RecordingManager, SurveillanceError
from openrf.survival_kiwix import KiwixReader
from openrf.survival_library import Library
from openrf.survival_sharing import Sharing, GuestHandler

class ShutdownTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'openrf.db'

    def test_guest_handler_drain_retains_session_and_reader(self):
        lib = Library(self.path)
        root = self.path.parent/'library'; root.mkdir(); (root/'a.txt').write_text('fixture')
        lib.set_root(root); lib.scan()
        row = lib.resources()[0]
        manager = Sharing(lib)
        selection = [{'file':row['relative_path'],'revision':row['revision']}]
        manager.start('127.0.0.1',selection,15,'http',confirm_cleartext=True)
        session = manager.session
        entered, release = threading.Event(), threading.Event()
        def blocked(handler):
            entered.set(); release.wait(5)
        try:
            with patch.object(GuestHandler,'do_GET',blocked), patch.object(session.zim,'close',wraps=session.zim.close) as cleanup:
                with socket.create_connection(session.server.server_address,timeout=2) as conn:
                    conn.sendall(b'GET / HTTP/1.0\r\n\r\n')
                    self.assertTrue(entered.wait(2))
                    original = session.stop
                    with patch.object(session,'stop',side_effect=lambda: original(.02)):
                        self.assertFalse(manager.close())
                    self.assertIs(manager.session,session)
                    self.assertEqual(manager.status()['state'],'stopping')
                    cleanup.assert_not_called()
                    with self.assertRaises(ValueError): manager.start('127.0.0.1',selection,15,'http',confirm_cleartext=True)
                    release.set()
                    self.assertTrue(manager.close())
                    cleanup.assert_called_once()
                    self.assertIsNone(manager.session)
        finally:
            release.set(); manager.close()

    def test_recording_keeps_process_on_wait_failure(self):
        manager = RecordingManager(self.path)
        proc = Mock(pid=123, returncode=None, stdout=None)
        proc.poll.return_value = None
        proc.wait.side_effect = subprocess.TimeoutExpired('fixture',1)
        manager.active[1] = (1,proc)
        with patch('openrf.surveillance_recording.os.killpg'):
            self.assertFalse(manager.close())
            self.assertIs(manager.active[1][1],proc)
            with self.assertRaises(SurveillanceError): manager.start({'id':2})
            proc.poll.return_value = 0; proc.returncode = 0
            self.assertTrue(manager.close())
        self.assertFalse(manager.active)

    def test_recording_keeps_relay_until_closed(self):
        manager = RecordingManager(self.path)
        proc = Mock(returncode=0,stdout=None); proc.poll.return_value=0
        relay = Mock(); relay.closed.is_set.return_value=False; relay.closed.wait.return_value=False
        manager.active[1]=(1,proc); manager.shared_usb[1]=relay
        self.assertFalse(manager.close()); self.assertIn(1,manager.active)
        relay.closed.wait.return_value=True
        self.assertTrue(manager.close()); self.assertFalse(manager.shared_usb)

    def test_server_defers_recorder_dependency(self):
        http=server.OpenRFHTTPServer(('127.0.0.1',0),server.Handler)
        http.surveillance_live_motion=Mock(); http.surveillance_live_motion.close.return_value=False
        http.surveillance_recordings=Mock(); http.surveillance_recordings.close.return_value=True
        try:
            self.assertFalse(http.server_close())
            http.surveillance_recordings.close.assert_not_called()
        finally:
            http.surveillance_live_motion.close.return_value=True
            self.assertTrue(http.server_close())
        http.surveillance_recordings.close.assert_called_once()

    def test_kiwix_retains_unreaped_process_but_hides_url(self):
        reader=KiwixReader(Library(self.path))
        proc=Mock(); proc.poll.return_value=None
        proc.wait.side_effect=subprocess.TimeoutExpired('fixture',1)
        reader.process=proc; reader.port=1234; reader.state='running'
        with self.assertRaises(subprocess.TimeoutExpired):reader.close()
        self.assertIs(reader.process,proc); self.assertIsNone(reader.status()['url'])
        proc.wait.side_effect=None;proc.poll.return_value=0
        self.assertTrue(reader.close());self.assertIsNone(reader.process)

    def test_failed_guest_launch_closes_listener_and_allows_retry(self):
        lib = Library(self.path)
        root = self.path.parent/'library'; root.mkdir(); (root/'a.txt').write_text('fixture')
        lib.set_root(root); lib.scan(); row = lib.resources()[0]
        selection = [{'file':row['relative_path'],'revision':row['revision']}]
        manager = Sharing(lib); self.addCleanup(manager.close)
        original = threading.Thread.start
        started = []
        def launch(thread):
            if started:
                raise RuntimeError('monitor launch fixture')
            started.append(thread)
            return original(thread)
        with patch('openrf.survival_sharing.threading.Thread.start', new=launch):
            with self.assertRaises(RuntimeError):manager.start('127.0.0.1',selection,15,'http',confirm_cleartext=True)
        self.assertIsNone(manager.session)
        self.assertFalse(started[0].is_alive())
        self.assertEqual(manager.start('127.0.0.1',selection,15,'http',confirm_cleartext=True)['state'],'running')

    def test_recording_database_failure_keeps_finalization_retryable(self):
        manager = RecordingManager(self.path)
        proc = Mock(returncode=0,stdout=None); proc.poll.return_value=0
        manager.active[1]=(1,proc)
        with patch.object(manager,'_db',side_effect=sqlite3.OperationalError('fixture')):
            self.assertFalse(manager.close()); self.assertIn(1,manager.active)
        self.assertTrue(manager.close()); self.assertFalse(manager.active)
