"""Real lock and worker lifetimes with synthetic, bounded test fixtures."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from openrf import server
from openrf.mesh_monitor import MeshMonitor
from openrf.restore import exclusive_lock
from openrf.weather import WeatherStore
from openrf.weather_recording import WeatherRecorder, WeatherRecordingError


class WorkerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'data.sqlite3'
        self.store = WeatherStore(self.path)
        station = self.store.create_station({'name':'FIXTURE'})['id']
        self.body = dict(station_id=station, source_kind='ECOWITT', source_address='192.168.1.40', interval_seconds=60)
        self.recorder = WeatherRecorder(self.store, ports=lambda: [], serial_snapshot=lambda _: None)
        self.addCleanup(self.recorder.close)

    def test_weather_close_wait_is_bounded_and_rejects_new_starts(self):
        entered, release = threading.Event(), threading.Event()
        def sample(run):
            entered.set()
            release.wait(3)
            return True
        with patch.object(self.recorder, '_sample', side_effect=sample):
            self.recorder.start(self.body)
            try:
                self.assertTrue(entered.wait(2))
                self.assertFalse(self.recorder.close(timeout=.01))
                with self.assertRaises(WeatherRecordingError):
                    self.recorder.start(self.body)
            finally:
                release.set()
                self.assertTrue(self.recorder.close(timeout=2))
        self.assertFalse(self.recorder.status()['running'])
        self.assertEqual(self.store.recordings()[0]['state'], 'STOPPED')

    def test_thread_construction_failure_releases_session(self):
        with patch('openrf.weather_recording.threading.Thread', side_effect=RuntimeError('fixture')):
            with self.assertRaises(RuntimeError):
                self.recorder.start(self.body)
        self.assertFalse(self.recorder.status()['running'])
        self.assertEqual(self.store.recordings()[0]['state'], 'FAILED')

    def test_final_state_write_failure_releases_active_slot(self):
        entered, release = threading.Event(), threading.Event()
        def sample(run):
            entered.set()
            release.wait(3)
            return True
        with patch.object(self.recorder, '_sample', side_effect=sample):
            self.recorder.start(self.body)
            self.assertTrue(entered.wait(2))
            worker = self.recorder._active['thread']
            self.recorder._active['stop'].set()
            with patch.object(self.store, 'update_recording', side_effect=OSError('private fixture')):
                with self.assertLogs(level='WARNING') as logs:
                    release.set()
                    worker.join(2)
                self.assertNotIn('private fixture', '\n'.join(logs.output))
            self.assertFalse(worker.is_alive())
            self.assertFalse(self.recorder.status()['running'])

    def test_mesh_close_reports_live_worker_and_prevents_late_record(self):
        entered, release = threading.Event(), threading.Event()
        history = Mock()
        history.settings.return_value = dict(enabled=True, background_enabled=True, interval_seconds=15)
        def snapshot():
            entered.set()
            release.wait(3)
            return dict(nodes=[], networks=[])
        monitor = MeshMonitor(history, snapshot)
        try:
            self.assertTrue(entered.wait(2))
            self.assertFalse(monitor.close(timeout=.01))
        finally:
            release.set()
            self.assertTrue(monitor.close(timeout=2))
        history.record.assert_not_called()
        monitor.collect()
        history.record.assert_not_called()
        status = monitor.status(); status['failed_protocols'].append('fixture')
        self.assertEqual(monitor.status()['failed_protocols'], [])

    def test_recovery_lock_held_until_retry_succeeds(self):
        http = server.OpenRFHTTPServer(('127.0.0.1', 0), server.Handler)
        lock = exclusive_lock(self.path); lock.__enter__(); http.recovery_lock = lock
        http.mesh_monitor = Mock(); http.mesh_monitor.close.return_value = False
        try:
            with self.assertLogs(level='WARNING'):
                self.assertFalse(http.server_close())
            self.assertEqual(http.socket.fileno(), -1)
            self.assertIn(http, server._incomplete_shutdowns)
            with self.assertRaises(ValueError):
                with exclusive_lock(self.path): pass
        finally:
            http.mesh_monitor.close.return_value = True
            self.assertTrue(http.server_close())
        self.assertNotIn(http, server._incomplete_shutdowns)
        with exclusive_lock(self.path): pass
