import json
import tempfile
import unittest
from datetime import date
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from openrf import supply_inventory as inv, automation_notifications as inbox
from openrf.storage import Repository
from openrf.server import create_server


class SupplyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'data.sqlite3'
        self.repo = Repository(self.path)
        self.today = date(2026, 12, 13)
        self.body = dict(action='create', confirmed=True, name='Water', category='Water', quantity=3.5,
                         unit='galUS', expiration='2026-12-20', maintenance='2026-12-12', notes='Fixture only')

    def change(self, body):
        return inv.change(self.repo, body, today=self.today)

    def test_crud_restart_and_stale_edit(self):
        item = self.change(self.body)['items'][0]
        self.assertEqual(item['expiration_state'], 'upcoming')
        self.assertEqual(item['maintenance_state'], 'overdue')
        self.repo = Repository(self.path)
        self.assertEqual(inv.listing(self.repo, today=self.today)['items'], [item])
        update = dict(self.body, action='update', id=item['id'], revision=item['revision'], quantity=0, category='Custom')
        saved = self.change(update)
        self.assertIn('Custom', saved['categories'])
        self.assertEqual(saved['items'][0]['quantity'], 0)
        with self.assertRaises(ValueError):
            self.change(update)
        self.assertEqual(self.change(dict(action='delete', confirmed=True, id=item['id'], revision=2))['items'], [])

    def test_validation_and_capacity(self):
        for bad in ({'confirmed':1}, {'quantity':True}, {'quantity':-1}, {'quantity':float('nan')}, {'quantity':10**1000},
                    {'expiration':'2026-02-30'}, {'maintenance':'20261213'}, {'name':' '}, {'unit':'x'*25}, {'extra':1}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.change(dict(self.body, **bad))
        with patch.object(inv,'LIMIT',1):
            self.change(self.body)
            with self.assertRaises(ValueError):
                self.change(self.body)

    def test_reminder_dedup_date_changes_and_restart(self):
        item = self.change(self.body)['items'][0]
        check = dict(action='check_reminders',confirmed=True)
        self.assertEqual(inbox.listing(self.repo)['notifications'], [])
        self.assertEqual(self.change(check)['reminders']['delivered'], 2)
        self.repo = Repository(self.path)
        self.assertEqual(self.change(check)['reminders']['delivered'], 0)
        self.change(dict(self.body,action='update',id=item['id'],revision=1,name='New name'))
        self.assertEqual(self.change(check)['reminders']['delivered'], 0)
        self.change(dict(self.body,action='update',id=item['id'],revision=2,expiration='2026-12-13'))
        self.assertEqual(self.change(check)['reminders']['delivered'], 1)
        self.assertTrue(all(n['source']=='supply_inventory' for n in inbox.listing(self.repo)['notifications']))

    def test_full_inbox_retries_no_silent_eviction(self):
        self.change(self.body)
        check = dict(action='check_reminders',confirmed=True)
        with patch.object(inbox,'LIMIT',1):
            self.assertEqual(self.change(check)['reminders'], {'delivered':1,'pending_inbox_full':1})
            self.assertEqual(self.change(check)['reminders'], {'delivered':0,'pending_inbox_full':1})
        self.assertEqual(self.change(check)['reminders']['delivered'],1)

    def test_notification_migration_preserves_prior_highwater(self):
        with self.repo._connect() as db:
            db.execute('DROP TABLE automation_notifications')
            db.execute("""CREATE TABLE automation_notifications(id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL CHECK(source IN ('operator','rule_test','scheduled_storage','animal_monitor')),
                severity TEXT NOT NULL CHECK(severity IN ('info','warning','critical')), title TEXT NOT NULL,
                message TEXT NOT NULL, rule_id INTEGER, created_at_utc TEXT NOT NULL, acknowledged_at_utc TEXT)""")
            for ident in (7, 15):
                db.execute("INSERT INTO automation_notifications VALUES(?, 'animal_monitor','warning','old','old',NULL,'date','ack')",(ident,))
            db.execute('DELETE FROM automation_notifications WHERE id=15')
        self.repo=Repository(self.path)
        self.assertEqual(inbox.listing(self.repo)['notifications'][0]['id'],7)
        self.change(self.body)
        self.change(dict(action='check_reminders',confirmed=True))
        self.assertEqual([n['id'] for n in inbox.listing(self.repo)['notifications']],[17,16,7])

    def test_private_http(self):
        server=create_server(self.repo,port=0)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        def call(method,body=None,auth=False,extra=None,suffix=''):
            c=HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                c.request(method,'/api/field/supplies'+suffix,None if body is None else json.dumps(body),{'Content-Type':'application/json',**({'Authorization':'Bearer '+server.admin_token} if auth else {}),**(extra or {})})
                r=c.getresponse();return r.status,r.read()
            finally:c.close()
        try:
            self.assertEqual(call('GET')[0],401)
            self.assertEqual(call('POST',self.body)[0],401)
            self.assertEqual(call('POST',self.body,True,{'Origin':'https://example.org'})[0],403)
            self.assertEqual(call('GET',auth=True,suffix='?x=1')[0],400)
            self.assertEqual(call('POST',[],True)[0],400)
            self.assertEqual(call('POST',self.body,True)[0],200)
            status,raw=call('GET',auth=True)
            self.assertEqual(status,200)
            self.assertEqual(json.loads(raw)['items'][0]['name'],'Water')
        finally:
            server.shutdown();server.server_close();thread.join(timeout=5)
