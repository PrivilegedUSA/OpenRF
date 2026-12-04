"""0H worker ownership, bounded cancellation and atomic publication regression tests."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from openrf import national_alpr as alpr, national_traffic as traffic
from openrf import topographic_download as topo, trip_maps as trip
from openrf.map_areas import save_area
from openrf.storage import Repository
from test_national_alpr_v056 import sample
from test_national_traffic_v217 import fixture
from test_trip_map_v149 import POINTS, PNG


class WorkerLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.maps = self.root / 'maps'
        self.lock = threading.Lock()
        self.area = save_area(self.maps, 'Test only', [-122, 30, -110, 42], 5, 5, self.lock)
        self.plan = trip.trip_tile_plan(POINTS, 1, 9, 11, 'topographic')
        self.body = dict(points=POINTS, corridor_miles=1, minzoom=9, maxzoom=11,
                         source='topographic', preview_id=self.plan['preview_id'],
                         map_id='trip', confirm_network=True)
        self.repo = Repository(self.root / 'data.sqlite3')

    def map_cases(self):
        a = topo.TopographicJobs(self.maps, self.lock)
        b = trip.TripMapJobs(self.maps, self.lock)
        return [(a, lambda: a.start(self.area['id'], 'topo', True), topo, 'download_area', topo.TopoError),
                (b, lambda: b.start(self.body), trip, 'download_trip', trip.TripMapError)]

    def test_map_worker_failed_start_retry_and_snapshot_isolation(self):
        for manager, start, module, name, error in self.map_cases():
            with self.subTest(name=name):
                with patch('threading.Thread.start', side_effect=RuntimeError('secret fixture')):
                    with self.assertRaises(error):
                        start()
                self.assertEqual(manager.status()['state'], 'failed')
                self.assertNotIn('secret fixture', manager.status()['error'])
                self.assertIsNone(manager.thread)
                with patch.object(module, name, return_value={'map': {'name': 'fixture'}}):
                    start()
                    manager.thread.join(2)
                snapshot = manager.status()
                self.assertEqual(snapshot['state'], 'complete')
                snapshot['result']['map']['name'] = 'changed'
                self.assertEqual(manager.status()['result']['map']['name'], 'fixture')
                self.assertTrue(manager.close())
                with self.assertRaises(error):
                    start()

    def test_map_shutdown_reports_active_worker_until_it_exits(self):
        for manager, start, module, name, error in self.map_cases():
            entered, release = threading.Event(), threading.Event()
            def blocked(*args, cancelled, **kwargs):
                entered.set()
                release.wait(3)
                if cancelled():
                    raise error('cancelled')
                return {}
            with self.subTest(name=name), patch.object(module, name, side_effect=blocked):
                start()
                try:
                    self.assertTrue(entered.wait(2))
                    self.assertFalse(manager.close(timeout=.01))
                    self.assertEqual(manager.status()['state'], 'running')
                    with self.assertRaises(error):
                        start()
                finally:
                    release.set()
                    self.assertTrue(manager.close(timeout=2))
                self.assertEqual(manager.status()['state'], 'cancelled')

    def test_cancellation_at_final_tile_preserves_existing_map_and_cleans_stage(self):
        original = self.maps / 'keep.mbtiles'
        original.write_bytes(b'original fixture')
        for download, plan, name, error in [(topo.download_area, self.area, 'topo', topo.TopoError),
                                             (trip.download_trip, self.plan, 'trip', trip.TripMapError)]:
            event = threading.Event()
            def progress(*counts):
                if counts[0] == counts[-1]:
                    event.set()
            with self.subTest(name=name), self.assertRaises(error):
                download(self.maps, plan, name, self.lock, progress=progress,
                         cancelled=event.is_set, fetch=lambda *a: PNG)
            self.assertFalse((self.maps / (name + '.mbtiles')).exists())
            self.assertEqual(original.read_bytes(), b'original fixture')
            self.assertFalse(list(self.maps.glob('*.part')))
            self.assertFalse(self.lock.locked())

    def test_national_start_failure_and_close_timeout(self):
        for manager, worker_name, target, cancel in [(alpr.UpdateManager(self.repo), '_thread', '_run', '_cancel'),
                                                    (traffic.UpdateManager(self.repo), 'thread', 'run', 'cancel')]:
            with self.subTest(target=target):
                with patch('threading.Thread.start', side_effect=RuntimeError('private fixture')):
                    with self.assertRaises(alpr.SnapshotError):
                        manager.start()
                self.assertFalse(manager.status()['running'])
                self.assertIsNone(getattr(manager, worker_name))
                entered, release = threading.Event(), threading.Event()
                def blocked():
                    entered.set()
                    release.wait(3)
                with patch.object(manager, target, side_effect=blocked):
                    manager.start()
                    try:
                        self.assertTrue(entered.wait(2))
                        self.assertFalse(manager.close(timeout=.01))
                        self.assertTrue(getattr(manager, cancel).is_set())
                        with self.assertRaises(alpr.SnapshotError):
                            manager.start()
                    finally:
                        release.set()
                        self.assertTrue(manager.close(timeout=2))

    def test_failed_uploaded_alpr_launch_keeps_callers_file(self):
        manager = alpr.UpdateManager(self.repo)
        upload = self.root / 'upload.json'
        upload.write_bytes(b'fixture')
        with patch('threading.Thread.start', side_effect=RuntimeError('injected')):
            with self.assertRaises(alpr.SnapshotError):
                manager.start_uploaded(upload)
        self.assertEqual(upload.read_bytes(), b'fixture')
        self.assertFalse(manager.status()['running'])

    def test_traffic_cancel_at_transaction_end_rolls_back(self):
        traffic.ingest(self.repo, fixture())
        before = traffic.status(self.repo)
        calls = 0
        def cancelled():
            nonlocal calls
            calls += 1
            return calls >= 3
        with self.assertRaises(alpr.SnapshotError):
            traffic.ingest(self.repo, fixture(150), cancelled=cancelled)
        self.assertEqual(traffic.status(self.repo), before)

    def test_alpr_cancel_at_transaction_end_rolls_back(self):
        archive = self.root / 'national.json'
        archive.write_text(json.dumps(sample(5)))
        alpr._ingest(self.repo, archive, min_features=3)
        before = alpr.status(self.repo)
        archive.write_text(json.dumps(sample(6, start=20)))
        class CancelAtCommit:
            saving = False
            checks = 0
            def phase(self, value):
                self.saving = value == 'saving'
            def is_set(self):
                if self.saving:
                    self.checks += 1
                return self.checks >= 2
        event = CancelAtCommit()
        with self.assertRaises(alpr.SnapshotError):
            alpr._ingest(self.repo, archive, min_features=3, cancelled=event, phase=event.phase)
        self.assertEqual(alpr.status(self.repo), before)
        self.assertFalse(list(self.root.glob('.alpr-*')))
