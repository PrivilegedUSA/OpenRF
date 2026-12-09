"""Synthetic tiles only: persistent bounded USGS checkpoint tests."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from openrf.map_areas import save_area
from openrf.topographic_download import (download_area, TopographicJobs, TopoError,
                                         checkpoint_status, CHECKPOINT_NAME)
from openrf.offline_maps import available_maps, MapExists
from test_offline_maps import PNG


class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name) / 'maps'
        self.lock = threading.Lock()
        self.area = save_area(self.folder, 'Synthetic TEST', [-122,30,-110,42], 5, 5, self.lock)

    def run_download(self, fetch, **kw):
        return download_area(self.folder, self.area, 'resume-test', self.lock, fetch=fetch, resume=True, **kw)

    def test_pause_restart_and_no_refetch(self):
        calls = []
        def fetch(*key):
            calls.append(key)
            return PNG
        with self.assertRaises(TopoError):
            self.run_download(fetch, cancelled=lambda: len(calls) == 1)
        self.assertEqual(available_maps(self.folder), [])
        saved = TopographicJobs(self.folder, self.lock).status()['checkpoint']
        self.assertEqual(saved['downloaded'], 1)
        result = self.run_download(fetch)
        self.assertEqual(len(calls), len(set(calls)))
        self.assertEqual(len(calls), result['candidate_tiles'])
        self.assertTrue(result['complete'])
        self.assertIsNone(checkpoint_status(self.folder))
        with self.assertRaises(MapExists):
            self.run_download(fetch)

    def test_missing_tiles_retried_and_not_published(self):
        calls = []
        def fetch(*key):
            calls.append(key)
            if len(calls) == 1:
                raise OSError('synthetic unavailable')
            return PNG
        with self.assertRaises(TopoError):
            self.run_download(fetch)
        self.assertFalse((self.folder / 'resume-test.mbtiles').exists())
        missing = calls[0]
        retried = []
        result = self.run_download(lambda *key: retried.append(key) or PNG)
        self.assertEqual(retried, [missing])
        self.assertTrue(result['complete'])

    def test_identity_discard_and_corruption(self):
        with self.assertRaises(TopoError):
            self.run_download(lambda *key: PNG, cancelled=lambda: True)
        with self.assertRaises(TopoError):
            download_area(self.folder, self.area, 'different', self.lock,
                          fetch=lambda *key: self.fail('unexpected request'), resume=True)
        jobs = TopographicJobs(self.folder, self.lock)
        keep = self.folder / 'keep.mbtiles'
        keep.write_bytes(b'preserve')
        jobs.discard()
        self.assertIsNone(jobs.status()['checkpoint'])
        self.assertEqual(keep.read_bytes(), b'preserve')
        (self.folder / CHECKPOINT_NAME).write_bytes(b'corrupt')
        self.assertEqual(jobs.status()['checkpoint']['state'], 'unavailable')
        jobs.discard()
        self.assertFalse((self.folder / CHECKPOINT_NAME).exists())

    def test_no_automatic_resume_or_discard_while_running(self):
        jobs = TopographicJobs(self.folder, self.lock)
        event = threading.Event()
        release = threading.Event()
        def blocked(*a, **kw):
            event.set()
            release.wait(3)
            raise TopoError('paused')
        with patch('openrf.topographic_download.download_area', side_effect=blocked) as worker:
            self.assertEqual(jobs.status()['state'], 'idle')
            worker.assert_not_called()
            jobs.start(self.area['id'], 'test', True)
            try:
                self.assertTrue(event.wait(2))
                from openrf.offline_maps import MapBusy
                with self.assertRaises(MapBusy):
                    jobs.discard()
                jobs.cancel()
            finally:
                release.set()
                jobs.thread.join(2)
            self.assertEqual(jobs.status()['state'], 'cancelled')
