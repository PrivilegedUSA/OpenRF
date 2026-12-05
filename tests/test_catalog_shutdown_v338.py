"""Catalog refresh ownership and SQLite closure on setup failure."""
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, PropertyMock, patch

from openrf import server
from openrf.breadcrumbs import BreadcrumbStore
from openrf.cellular_catalog import Catalog as CellularCatalog, TOWER_SOURCE
from openrf.emergency import EmergencyStore
from openrf.offline_trails import TrailStore
from openrf.restore import exclusive_lock
from openrf.surveillance import SurveillanceStore
from openrf.surveillance_recording import RecordingManager
from openrf.survival_catalog import Catalog as SurvivalCatalog
from openrf.survival_library import Library
from test_survival_catalog_v266 import FEED


class CatalogShutdownTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cell = CellularCatalog(self.root / 'cellular.sqlite3')
        self.lib = Library(self.root / 'library.sqlite3')
        self.catalog = SurvivalCatalog(self.lib, fetch=lambda: FEED)
        self.addCleanup(self.cell.close)
        self.addCleanup(self.catalog.close)

    def test_library_blocked_fetch_retains_old_cache_and_worker(self):
        self.catalog.start()
        self.catalog.thread.join(3)
        old = self.catalog.browse()
        self.assertEqual(old['total'], 2)
        entered, release = threading.Event(), threading.Event()
        def fetch():
            entered.set()
            release.wait(3)
            return FEED.replace(b'iFixit', b'Changed')
        self.catalog.fetch = fetch
        self.catalog.start()
        worker = self.catalog.thread
        try:
            self.assertTrue(entered.wait(2))
            self.catalog.start()
            self.assertIs(self.catalog.thread, worker)
            self.assertFalse(self.catalog.close(timeout=.01))
            self.assertIs(self.catalog.thread, worker)
            with self.assertRaises(ValueError):
                self.catalog.start()
        finally:
            release.set()
            self.assertTrue(self.catalog.close(timeout=2))
        result = self.catalog.browse()
        self.assertEqual(result['resources'], old['resources'])
        self.assertEqual(result['refreshed'], old['refreshed'])
        self.assertEqual(result['state'], 'error')

    def test_tower_cancel_during_transaction_rolls_back(self):
        self.cell.replace_points('towers', [('old', -120, 38, {})], TOWER_SOURCE)
        old = self.cell.metadata()['towers']
        entered, release = threading.Event(), threading.Event()
        def records(progress):
            yield 'new', -121, 39, {}
            progress(phase='downloading', completed=1, total=2)
            entered.set()
            release.wait(3)
            yield 'second', -122, 40, {}
        with patch('openrf.cellular_catalog.tower_records', records):
            self.cell.refresh()
            worker = self.cell.thread
            try:
                self.assertTrue(entered.wait(2))
                self.cell.refresh()
                self.assertIs(self.cell.thread, worker)
                self.assertFalse(self.cell.close(timeout=.01))
                with self.assertRaises(ValueError):
                    self.cell.refresh()
            finally:
                release.set()
                self.assertTrue(self.cell.close(timeout=2))
        self.assertEqual(self.cell.metadata()['towers'], old)
        view = self.cell.view([-130, 30, -110, 45], ['towers'], [])
        self.assertEqual([row['id'] for row in view['points']], ['old'])
        self.assertEqual(self.cell.status()['job']['phase'], 'failed')

    def test_cancel_after_final_record_rolls_back(self):
        self.cell.replace_points('towers', [('old', -120, 38, {})], TOWER_SOURCE)
        def records(progress):
            yield 'new', -121, 39, {}
            self.cell.stop.set()
        with patch('openrf.cellular_catalog.tower_records', records):
            self.cell.refresh()
            self.cell.thread.join(3)
        self.assertFalse(self.cell.thread.is_alive())
        self.assertEqual(self.cell.status()['job']['phase'], 'failed')
        self.assertEqual(self.cell.view([-130, 30, -110, 45], ['towers'], [])['points'][0]['id'], 'old')

    def test_worker_start_and_construction_failures_are_retryable(self):
        for manager, launch in ((self.cell, self.cell.refresh), (self.catalog, self.catalog.start)):
            for target in ('threading.Thread', 'threading.Thread.start'):
                with self.subTest(manager=type(manager).__module__, target=target):
                    with patch(target, side_effect=RuntimeError('private launch detail')):
                        with self.assertRaises(OSError) as error:
                            launch()
                    self.assertNotIn('private launch detail', str(error.exception))
                    self.assertIsNone(manager.thread)
        with patch('openrf.cellular_catalog.tower_records', return_value=iter([('new', -120, 38, {})])):
            self.cell.refresh()
            self.cell.thread.join(3)
        self.catalog.start()
        self.catalog.thread.join(3)
        self.assertEqual(self.cell.status()['job']['phase'], 'complete')
        self.assertEqual(self.catalog.browse()['state'], 'cached')

    def test_server_retains_recovery_lock_for_both_catalogs(self):
        http = server.OpenRFHTTPServer(('127.0.0.1', 0), server.Handler)
        path = self.root / 'main.sqlite3'
        lock = exclusive_lock(path)
        lock.__enter__()
        http.recovery_lock = lock
        http.survival_catalog = Mock()
        http.cellular_catalog = Mock()
        http.survival_catalog.close.return_value = False
        http.cellular_catalog.close.return_value = False
        try:
            with self.assertLogs(level='WARNING'):
                self.assertFalse(http.server_close())
            with self.assertRaises(ValueError):
                with exclusive_lock(path):
                    self.fail('recovery lock must remain owned')
            http.survival_catalog.close.return_value = True
            with self.assertLogs(level='WARNING'):
                self.assertFalse(http.server_close())
            with self.assertRaises(ValueError):
                with exclusive_lock(path):
                    self.fail('second catalog is still active')
        finally:
            http.survival_catalog.close.return_value = True
            http.cellular_catalog.close.return_value = True
            self.assertTrue(http.server_close())
        self.assertEqual(http.survival_catalog.close.call_count, 2)
        self.assertEqual(http.cellular_catalog.close.call_count, 3)
        with exclusive_lock(path):
            pass

    def test_connection_configuration_failure_closes_all_six_stores(self):
        # Construct only enough of each store to exercise the connection helper.
        stores = ((Library, 'db_path', 'connect', True),
                  (SurveillanceStore, 'path', '_connect', True),
                  (BreadcrumbStore, 'path', '_connect', True),
                  (EmergencyStore, 'path', '_connect', True),
                  (RecordingManager, 'db_path', '_db', True),
                  (TrailStore, 'path', '_connect', False))
        for cls, attr, method, managed in stores:
            with self.subTest(store=cls.__name__):
                obj = cls.__new__(cls)
                setattr(obj, attr, self.root / 'setup.sqlite3')
                db = Mock()
                type(db).row_factory = PropertyMock(side_effect=sqlite3.OperationalError('setup fault'))
                with patch('sqlite3.connect', return_value=db):
                    with self.assertRaises(sqlite3.OperationalError):
                        if managed:
                            with getattr(obj, method)():
                                self.fail('setup must fail')
                        else:
                            getattr(obj, method)()
                db.close.assert_called_once_with()
