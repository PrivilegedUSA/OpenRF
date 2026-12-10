"""Explicit warning authorization, persistent episode safety and atomic delivery."""
import unittest
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from openrf.automation_scheduler import StorageScheduler, COOLDOWN_SECONDS
from openrf import automation_notifications as inbox
from openrf.storage import Repository


class SafetyTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.repo = Repository(Path(temp.name)/'main.sqlite')
        self.now = 100.; self.free = 10
        self.manager = self.new_manager()
        self.change('configure', interval_seconds=60, threshold_percent=20)

    def new_manager(self):
        m = StorageScheduler(self.repo, read=lambda _: {'storage': {'state':'OS_REPORTED','free_bytes':self.free,'total_bytes':100}}, clock=lambda:self.now)
        self.addCleanup(m.close)
        return m

    def change(self, action, **kw):
        return self.manager.change(dict(action=action,confirmed=True,**kw))

    def arm(self, action='arm_notifications'):
        with patch.object(self.manager,'_loop',lambda:None):self.change(action)
        self.manager._worker.join(timeout=2)

    def tick(self, seconds=0):
        self.now += seconds; self.manager._tick()
        return self.manager.listing()['notification_safety']['last_outcome']

    def rows(self):return inbox.listing(self.repo)['notifications']

    def test_opt_in_and_duplicate(self):
        self.arm('arm');self.assertEqual(self.tick(),'checks_only');self.assertEqual(self.rows(),[])
        with self.assertRaises(ValueError): self.change('arm_notifications')
        self.change('pause'); self.arm(); self.assertEqual(self.tick(),'delivered')
        self.assertEqual(self.rows()[0]['source'],'scheduled_storage');self.assertIsNone(self.rows()[0]['rule_id'])
        self.assertEqual(self.tick(3600),'duplicate_suppressed')
        self.free=None;self.assertEqual(self.tick(60),'unknown');self.free=10
        self.assertEqual(self.tick(60),'duplicate_suppressed');self.assertEqual(len(self.rows()),1)

    def test_recovery_and_cooldown(self):
        self.arm();self.assertEqual(self.tick(),'delivered')
        self.free=21;self.assertEqual(self.tick(60),'recovered')
        self.free=20;self.assertEqual(self.tick(60),'cooldown_suppressed')
        self.assertEqual(self.tick(COOLDOWN_SECONDS-120),'delivered');self.assertEqual(len(self.rows()),2)

    def test_restart_delete_and_ack_do_not_reset(self):
        self.arm();self.tick();row=self.rows()[0]
        inbox.change(self.repo,dict(action='acknowledge',confirmed=True,id=row['id']))
        inbox.change(self.repo,dict(action='delete',confirmed=True,id=row['id']))
        self.change('delete');self.manager.close();self.manager=self.new_manager()
        self.assertFalse(self.manager.listing()['automatic_notifications'])
        self.change('configure',interval_seconds=60,threshold_percent=25);self.arm()
        self.assertEqual(self.tick(),'duplicate_suppressed');self.assertEqual(self.rows(),[])
        self.free=30;self.assertEqual(self.tick(60),'recovered');self.free=10
        self.assertEqual(self.tick(60),'cooldown_suppressed')

    def test_full_inbox_and_atomic_rollback(self):
        self.arm()
        with patch.object(inbox,'LIMIT',0):self.assertEqual(self.tick(),'inbox_full')
        self.assertFalse(self.manager.listing()['notification_safety']['episode_notified'])
        original = inbox.insert_storage_warning
        def insert_then_fail(*args):
            original(*args)
            raise RuntimeError('failure after insert')
        with patch.object(inbox,'insert_storage_warning',side_effect=insert_then_fail):
            with self.assertRaises(RuntimeError):self.tick(60)
        self.assertEqual(self.rows(),[]);self.assertEqual(self.tick(),'delivered')

    def test_legacy_migration_and_sequence(self):
        with self.repo._connect() as db:
            db.execute('DROP TABLE automation_notifications')
            db.execute("""CREATE TABLE automation_notifications(id INTEGER PRIMARY KEY AUTOINCREMENT,source TEXT NOT NULL CHECK(source IN ('operator','rule_test')),severity TEXT NOT NULL CHECK(severity IN ('info','warning','critical')),title TEXT NOT NULL,message TEXT NOT NULL,rule_id INTEGER,created_at_utc TEXT NOT NULL,acknowledged_at_utc TEXT)""")
            db.execute("INSERT INTO automation_notifications VALUES(5,'rule_test','warning','A','B',1,'utc','ack')")
            db.execute("UPDATE sqlite_sequence SET seq=9 WHERE name='automation_notifications'")
        self.repo=Repository(self.repo.path);self.assertEqual(self.rows()[0]['acknowledged_at_utc'],'ack')
        self.arm();self.tick();self.assertEqual(self.rows()[0]['id'],10)
        self.assertEqual(len(inbox.listing(Repository(self.repo.path))['notifications']),2)

    def test_pause_cancels_warning(self):
        entered, release = threading.Event(), threading.Event()
        def read(_):
            entered.set();release.wait(3)
            return {'storage': {'state':'OS_REPORTED','free_bytes':1,'total_bytes':100}}
        self.manager._read=read
        self.change('arm_notifications')
        try:
            self.assertTrue(entered.wait(3));self.change('pause')
        finally:release.set()
        self.assertTrue(self.manager.close());self.assertEqual(self.rows(),[])
        self.assertIsNone(self.manager.listing()['schedule']['last_checked_utc'])
