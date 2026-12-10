"""Bounded committed-check history, retention, and atomicity."""
import unittest
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from openrf.automation_scheduler import StorageScheduler
from openrf import automation_notifications as inbox
from openrf.storage import Repository


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.repo = Repository(Path(temp.name) / 'main.sqlite')
        self.now = 100.; self.free = 10
        self.manager = self.new_manager()
        self.change('configure', interval_seconds=60, threshold_percent=20)

    def new_manager(self):
        manager = StorageScheduler(self.repo, read=lambda _: {'storage': {'state': 'OS_REPORTED', 'free_bytes': self.free, 'total_bytes': 100}}, clock=lambda: self.now)
        self.addCleanup(manager.close)
        return manager

    def change(self, action, **kwargs):
        return self.manager.change(dict(action=action, confirmed=True, **kwargs))

    def arm(self, action='arm_notifications'):
        with patch.object(self.manager, '_loop', lambda: None):
            self.change(action)
        self.manager._worker.join(timeout=2)

    def tick(self, seconds=0):
        self.now += seconds
        self.manager._tick()

    def history(self):
        return self.manager.listing()['history']

    def test_history_outcomes_and_restart(self):
        self.arm(); self.tick(); self.tick(60)
        self.free = None; self.tick(60)
        self.free = 30; self.tick(60)
        self.free = 10; self.tick(60)
        rows = self.history()
        self.assertEqual([r['outcome'] for r in rows], ['cooldown_suppressed','recovered','unknown','duplicate_suppressed','delivered'])
        self.assertIsNone(rows[2]['available_percent'])
        self.assertEqual(rows[-1]['threshold_percent'], 20)
        self.assertEqual(rows[-1]['warnings_authorized'], 1)
        self.assertEqual(rows[-1]['interval_seconds'], 60)
        self.change('delete'); self.manager.close()
        self.manager = self.new_manager()
        self.assertEqual(self.history(), rows)
        self.assertFalse(self.manager.listing()['armed'])
        self.change('configure', interval_seconds=300, threshold_percent=5)
        self.arm('arm'); self.tick()
        self.assertEqual(self.history()[0]['outcome'], 'checks_only')
        self.assertEqual(self.history()[0]['warnings_authorized'], 0)
        self.assertEqual(self.history()[0]['threshold_percent'], 5)
        self.assertEqual(self.history()[1:], rows)

    def test_retention_and_full_inbox(self):
        self.arm()
        with patch.object(inbox, 'LIMIT', 0), patch('openrf.automation_scheduler.HISTORY_LIMIT', 3):
            for _ in range(5): self.tick(60)
            self.assertEqual([r['id'] for r in self.history()], [5,4,3])
            self.assertTrue(all(r['outcome']=='inbox_full' for r in self.history()))
            with self.repo._connect() as db:
                self.assertEqual(db.execute('SELECT count(*) FROM automation_storage_history').fetchone()[0],3)
        self.assertEqual(inbox.listing(self.repo)['notifications'], [])

    def test_atomic_history_failure(self):
        self.arm()
        with self.repo._connect() as db:
            db.execute("CREATE TRIGGER reject_history BEFORE INSERT ON automation_storage_history BEGIN SELECT RAISE(ABORT,'test'); END")
        with self.assertRaises(sqlite3.IntegrityError): self.tick()
        self.assertEqual(self.history(), [])
        self.assertEqual(inbox.listing(self.repo)['notifications'], [])
        self.assertIsNone(self.manager.listing()['schedule']['last_checked_utc'])
        self.assertFalse(self.manager.listing()['notification_safety']['episode_notified'])
        with self.repo._connect() as db: db.execute('DROP TRIGGER reject_history')
        self.tick(); self.assertEqual(self.history()[0]['outcome'],'delivered')

    def test_migration_and_cancel(self):
        with self.repo._connect() as db: db.execute('DROP TABLE automation_storage_history')
        self.repo = Repository(self.repo.path)
        self.manager.close(); self.manager = self.new_manager()
        self.assertEqual(self.history(), [])
        self.arm('arm')
        def cancel(_):
            self.change('pause')
            return {'storage': {'state':'OS_REPORTED','free_bytes':1,'total_bytes':100}}
        self.manager._read = cancel
        self.tick(); self.assertEqual(self.history(), [])
