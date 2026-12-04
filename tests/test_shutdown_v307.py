"""0H regional worker cancellation and server cleanup failure injection."""
import io
import json
import tempfile
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock, patch

from openrf import camera_catalog as cam, server
from openrf.camera_jobs import ImportManager
from openrf.restore import exclusive_lock
from openrf.storage import Repository

BOUNDS = [-121, 38, -120, 39]
FEATURE = {'type': 'Feature', 'id': 'node/1', 'geometry': {'type': 'Point', 'coordinates': [-120.5, 38.5]}, 'properties': {'camera_type': 'SPEED'}}


class ShutdownTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Repository(Path(tmp.name) / 'db.sqlite3')

    def test_regional_close_interrupts_provider_retry_and_preserves_rows(self):
        cam.add_manual(self.repo, {'type': 'RED_LIGHT', 'label': 'keep', 'latitude': 38.5, 'longitude': -120.5, 'source': 'notes'})
        entered, release = threading.Event(), threading.Event()
        class Reply(io.BytesIO):
            def read(self, n):
                entered.set()
                release.wait(3)
                return super().read(n)
        raw = json.dumps({'elements': [{'type':'node','id':1,'lat':38.5,'lon':-120.5,'tags':{'highway':'speed_camera'}}]}).encode()
        manager = ImportManager(self.repo)
        with patch.object(cam.urllib.request, 'urlopen', return_value=Reply(raw)) as network:
            manager.start(BOUNDS)
            try:
                self.assertTrue(entered.wait(2))
                self.assertFalse(manager.close(timeout=.01))
                self.assertTrue(manager.status()['running'])
                with self.assertRaises(RuntimeError):
                    manager.start(BOUNDS)
            finally:
                release.set()
                self.assertTrue(manager.close(timeout=3))
            self.assertEqual(network.call_count, 1)
        self.assertEqual(manager.status()['phase'], 'cancelled')
        self.assertEqual([s['label'] for s in cam.list_sites(self.repo, BOUNDS)['sites']], ['keep'])

    def test_regional_cancel_after_sql_write_rolls_back(self):
        feed = {'type':'FeatureCollection', 'features':[FEATURE]}
        cam.import_feed(self.repo, BOUNDS, fetch=lambda: feed)
        before = cam.list_sites(self.repo, BOUNDS)['sites']
        changed = dict(FEATURE, geometry={'type':'Point', 'coordinates':[-120.4,38.4]})
        stop = threading.Event()
        original = self.repo._connect
        @contextmanager
        def connection():
            with original() as db:
                proxy = Mock(wraps=db)
                def write(*args):
                    db.executemany(*args)
                    stop.set()
                proxy.executemany.side_effect = write
                yield proxy
        with patch.object(self.repo, '_connect', connection):
            with self.assertRaises(cam.ImportCancelled):
                cam.import_feed(self.repo, BOUNDS, fetch=lambda: dict(feed,features=[changed]), cancelled=stop.is_set)
        self.assertEqual(cam.list_sites(self.repo, BOUNDS)['sites'], before)

    def test_untrusted_error_text_not_reported(self):
        manager = ImportManager(self.repo)
        with patch.object(cam, 'import_feed', side_effect=ValueError('private path / secret token')):
            manager.start(BOUNDS)
            manager.thread.join(3)
        self.assertEqual(manager.status()['phase'], 'failed')
        self.assertNotIn('secret', str(manager.status()))
        with patch.object(cam.urllib.request, 'urlopen', side_effect=ValueError('secret provider text')):
            with self.assertRaises(cam.AreaQueryError) as error:
                cam._read_osm_area(BOUNDS)
        self.assertNotIn('secret', str(error.exception))

    def test_partial_startup_closes_initialized_managers_and_releases_lock(self):
        captured = []
        first = Mock()
        first.close.side_effect = RuntimeError('secret path')
        second = Mock()
        def initialize(http, repo):
            captured.append(http)
            http.survival_education = first
            http.camera_import_manager = second
            raise ValueError('startup fixture')
        with patch.object(server, '_initialize_server', side_effect=initialize):
            with self.assertLogs(level='WARNING') as logs:
                with self.assertRaisesRegex(ValueError, 'startup fixture'):
                    server.create_server(self.repo, 0)
        first.close.assert_called_once()
        second.close.assert_called_once()
        self.assertNotIn('secret path', '\n'.join(logs.output))
        self.assertEqual(captured[0].socket.fileno(), -1)
        with self.assertRaises(ValueError):
            with exclusive_lock(self.repo.path):
                pass
        first.close.side_effect = None
        self.assertTrue(captured[0].server_close())
        with exclusive_lock(self.repo.path):
            pass
        self.assertEqual(first.close.call_count, 2)
        second.close.assert_called_once()

    def test_failed_lock_acquisition_does_not_exit_unentered_context(self):
        lock = Mock()
        lock.__enter__ = Mock(side_effect=ValueError('busy fixture'))
        lock.__exit__ = Mock()
        with patch.object(server, 'restore_exclusive_lock', return_value=lock):
            with self.assertRaisesRegex(ValueError, 'busy fixture'):
                server.create_server(self.repo, 0)
        lock.__exit__.assert_not_called()

    def test_close_reports_timeout_and_keeps_cleaning(self):
        http = server.OpenRFHTTPServer(('127.0.0.1', 0), server.Handler)
        http.camera_import_manager = Mock()
        http.camera_import_manager.close.return_value = False
        http.topo_jobs = Mock()
        http.topo_jobs.close.side_effect = RuntimeError('private diagnostic')
        http.weather_receiver = Mock()
        lock = Mock()
        lock.__exit__ = Mock()
        http.recovery_lock = lock
        with self.assertLogs(level='WARNING') as logs:
            http.server_close()
        http.weather_receiver.close.assert_called_once()
        lock.__exit__.assert_not_called()
        self.assertEqual(http.socket.fileno(), -1)
        http.camera_import_manager.close.return_value = True
        http.topo_jobs.close.side_effect = None
        self.assertTrue(http.server_close())
        lock.__exit__.assert_called_once_with(None,None,None)
        http.weather_receiver.close.assert_called_once()
        self.assertIn('worker still active', '\n'.join(logs.output))
        self.assertNotIn('private diagnostic', '\n'.join(logs.output))
