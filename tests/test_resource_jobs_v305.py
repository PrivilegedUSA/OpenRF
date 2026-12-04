"""Phase 0H: failure-safe connection setup and regional worker ownership."""
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from openrf import camera_catalog, mesh_history
from openrf.camera_jobs import ImportManager
from openrf.storage import Repository


class ResourceJobTests(unittest.TestCase):
    def test_mesh_history_setup_failure_closes(self):
        db = Mock()
        failure = sqlite3.OperationalError('injected PRAGMA failure')
        db.execute.side_effect = failure
        with patch('sqlite3.connect', return_value=db):
            with self.assertRaises(sqlite3.OperationalError) as caught:
                mesh_history._connect('unused.sqlite3')
        self.assertIs(caught.exception, failure)
        db.close.assert_called_once_with()

    def test_failed_worker_launch_releases_slot_and_retry_succeeds(self):
        with tempfile.TemporaryDirectory() as folder:
            manager = ImportManager(Repository(Path(folder)/'db.sqlite3'))
            bounds = [-121,38,-120,39]
            with patch('threading.Thread.start', side_effect=RuntimeError('private diagnostic')):
                with self.assertRaisesRegex(RuntimeError, 'Unable to start camera import worker'):
                    manager.start(bounds)
            status = manager.status()
            self.assertFalse(status['running'])
            self.assertEqual(status['phase'], 'failed')
            self.assertNotIn('private diagnostic', status['error'])
            self.assertIsNone(manager.thread)
            with patch.object(camera_catalog, 'import_feed', return_value={'source':'fixture','counts':{}}):
                manager.start(bounds)
                manager.thread.join(3)
                self.assertFalse(manager.thread.is_alive())
            self.assertEqual(manager.status()['phase'], 'complete')

    def test_snapshot_mutation_does_not_change_live_job(self):
        manager = ImportManager(None)
        manager.update(errors=['original'], result={'counts':{'SPEED':2}}, bounds=[1,2,3,4])
        snapshot = manager.status()
        snapshot['errors'].append('external')
        snapshot['result']['counts']['SPEED'] = 0
        snapshot['bounds'][0] = 9
        self.assertEqual(manager.status()['errors'], ['original'])
        self.assertEqual(manager.status()['result']['counts']['SPEED'], 2)
        self.assertEqual(manager.status()['bounds'], [1,2,3,4])
