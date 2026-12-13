import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from openrf import trip_planning as trip, automation_notifications as inbox
from openrf.storage import Repository
from openrf.server import create_server


class TripTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'data.sqlite3'
        self.repo = Repository(self.path)
        self.now = datetime(2026, 12, 13, 16, tzinfo=timezone.utc)
        self.body = dict(action='create', confirmed=True, name='Fixture trip', destination='Test camp', route='Test route',
                         contact='Test contact', departure='2026-12-13T08:00-08:00', expected_return='2026-12-13T12:00-08:00',
                         interval_minutes=60, grace_minutes=15)

    def change(self, body, minutes=0):
        return trip.change(self.repo, body, now=self.now + timedelta(minutes=minutes))['plans']

    def action(self, p, action, minutes=0, **extra):
        return self.change(dict(action=action, confirmed=True, id=p['id'], revision=p['revision'], **extra), minutes)

    def armed(self):
        return self.action(self.change(self.body)[0], 'arm')[0]

    def check(self, minutes):
        return trip.check(self.repo, now=self.now+timedelta(minutes=minutes))

    def test_draft_and_stale_revision(self):
        p = self.change(self.body)[0]
        self.assertEqual(p['departure'], '2026-12-13T16:00:00+00:00')
        self.assertFalse(p['checkin_overdue'])
        self.assertEqual(self.check(999)['delivered'], 0)
        p2 = self.action(p, 'update', **{k: self.body[k] for k in trip.FIELDS})[0]
        with self.assertRaises(ValueError): self.action(p, 'arm')
        self.assertEqual(self.action(p2, 'delete'), [])

    def test_validation(self):
        for patch_fields in ({'confirmed': 1}, {'interval_minutes': True}, {'interval_minutes': 0}, {'grace_minutes': -1},
                             {'departure': '2026-12-13T08:00'}, {'departure':'2026-02-30T00:00Z'},
                             {'expected_return': '2026-12-13T16:00Z'}, {'extra': 1}, {'name': ' '}):
            with self.subTest(fields=patch_fields), self.assertRaises(ValueError): self.change(dict(self.body, **patch_fields))
        p = self.change(self.body)[0]
        with self.assertRaises(ValueError): self.action(p, 'arm', 240)
        with patch.object(trip, 'LIMIT', 1), self.assertRaises(ValueError): self.change(self.body)

    def test_overdue_dedup_restart_and_return(self):
        p = self.armed()
        self.assertEqual(p['next_checkin'], '2026-12-13T17:00:00+00:00')
        self.assertEqual(self.check(74)['delivered'], 0)
        self.assertEqual(self.check(75)['delivered'], 1)
        self.repo = Repository(self.path)
        self.assertEqual(self.check(100)['delivered'], 0)
        self.assertEqual(self.check(255)['delivered'], 1)
        self.assertEqual(self.check(256)['delivered'], 0)
        notices = inbox.listing(self.repo)['notifications']
        self.assertEqual({n['title'] for n in notices}, {'Trip check-in overdue','Trip return overdue'})
        self.assertTrue(all(n['source']=='trip_plan' and 'no external contact notified' in n['message'] for n in notices))
        self.assertEqual(self.action(p,'complete',256)[0]['state'], 'completed')
        self.assertEqual(self.check(999)['delivered'], 0)

    def test_checkin_and_cancellation(self):
        p = self.armed()
        with self.assertRaises(ValueError): self.action(p,'delete')
        with self.assertRaises(ValueError): self.action(p,'checkin',-1,location='Early')
        self.assertEqual(self.check(75)['delivered'],1)
        p = self.action(p,'checkin',80,location='Manual location')[0]
        self.assertEqual(p['last_location'],'Manual location')
        self.assertEqual(p['next_checkin'],'2026-12-13T18:20:00+00:00')
        self.assertEqual(self.check(154)['delivered'],0)
        self.assertEqual(self.check(155)['delivered'],1)
        p = self.action(p,'checkin',210,location='')[0]
        self.assertIsNone(p['next_checkin'])
        self.assertEqual(p['last_location'],'Manual location')
        self.assertEqual(p['last_location_utc'],'2026-12-13T17:20:00+00:00')
        self.assertEqual(self.action(p,'cancel',220)[0]['state'],'cancelled')
        self.assertEqual(self.check(999)['delivered'],0)

    def test_full_inbox_retries(self):
        self.armed()
        with patch.object(inbox,'LIMIT',1):
            self.assertEqual(self.check(255), {'delivered':1,'pending':1})
            self.assertEqual(self.check(256), {'delivered':0,'pending':1})
        self.assertEqual(self.check(257), {'delivered':1,'pending':0})

    def test_migration_preserves_inventory_notices(self):
        with self.repo._connect() as db:
            db.execute('DROP TABLE automation_notifications')
            db.execute('''CREATE TABLE automation_notifications(id INTEGER PRIMARY KEY AUTOINCREMENT,source TEXT CHECK(source IN ('operator','rule_test','scheduled_storage','animal_monitor','supply_inventory')),severity TEXT,title TEXT,message TEXT,rule_id INTEGER,created_at_utc TEXT,acknowledged_at_utc TEXT)''')
            for ident in (2,9):
                db.execute("INSERT INTO automation_notifications VALUES(?,'supply_inventory','warning','old','old',NULL,'date',NULL)",(ident,))
            db.execute('DELETE FROM automation_notifications WHERE id=9')
        self.repo=Repository(self.path)
        self.armed();self.check(75)
        self.assertEqual([n['id'] for n in inbox.listing(self.repo)['notifications']],[10,2])

    def test_backup_and_recovery(self):
        from openrf.local_backup import create
        from openrf.local_recovery import recover, verify, CONFIRMATION
        p = self.armed()
        self.check(75)
        self.action(p, 'checkin', 80, location='Manual camp')
        before = trip.listing(self.repo, now=self.now+timedelta(minutes=80))
        output = tempfile.TemporaryDirectory()
        self.addCleanup(output.cleanup)
        archive = Path(output.name) / 'backup.zip'
        create(self.path, archive, confirmation='CREATE PRIVATE BACKUP')
        report = verify(archive)
        dest = Path(output.name) / 'recovered'
        receipt = recover(archive, dest, confirmation=CONFIRMATION, expected_review=report['review_id'])
        self.assertGreaterEqual(receipt['sqlite_files_checked'], 1)
        restored = Repository(dest/'data'/self.path.name)
        self.assertEqual(trip.listing(restored, now=self.now+timedelta(minutes=80)), before)
        self.assertEqual(inbox.listing(restored), inbox.listing(self.repo))

    def test_monitor_start_and_stop(self):
        self.armed()
        with patch.object(trip,'check',wraps=trip.check) as checked:
            monitor=trip.TripMonitor(self.repo)
            try:
                # Closing after the initial iteration is also safe if the worker has not run yet.
                import time
                deadline=time.monotonic()+2
                while monitor.last_checked is None and time.monotonic()<deadline:
                    time.sleep(.01)
                self.assertTrue(monitor.status()['running'])
                self.assertFalse(monitor.status()['error'])
                checked.assert_called()
            finally: self.assertTrue(monitor.close())
            self.assertFalse(monitor.status()['running'])

    def test_authenticated_http(self):
        server=create_server(self.repo,port=0)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        def call(method,body=None,auth=False,extra=None,suffix=''):
            c=HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                c.request(method,'/api/field/trip-plans'+suffix,None if body is None else json.dumps(body),{'Content-Type':'application/json',**({'Authorization':'Bearer '+server.admin_token} if auth else {}),**(extra or {})})
                r=c.getresponse();return r.status,r.read()
            finally:c.close()
        try:
            self.assertEqual(call('GET')[0],401)
            self.assertEqual(call('POST',self.body)[0],401)
            self.assertEqual(call('POST',self.body,True,{'Origin':'https://example.org'})[0],403)
            self.assertEqual(call('GET',auth=True,suffix='?x=1')[0],400)
            self.assertEqual(call('POST',self.body,True)[0],200)
            status,raw=call('GET',auth=True)
            self.assertEqual(status,200)
            self.assertEqual(json.loads(raw)['plans'][0]['name'],'Fixture trip')
            self.assertTrue(json.loads(raw)['monitor']['running'])
        finally:
            server.shutdown();server.server_close();thread.join(timeout=5)
