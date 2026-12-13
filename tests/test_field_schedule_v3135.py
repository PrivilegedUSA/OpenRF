from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from openrf import field_schedule as s, automation_notifications as inbox, supply_inventory
from openrf.storage import Repository

class ScheduleTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'test.sqlite3'; self.repo=Repository(self.path)
        self.now=datetime(2026,12,13,16,tzinfo=timezone.utc)
    def change(self, action, **fields):
        return s.change(self.repo, dict(action=action,confirmed=True,**fields), now=self.now)
    def create(self, **fields):
        return self.change('create', **(dict(title='Test event',kind='event',start='2026-12-13T17:00:00Z',repeat='none',notify=True)|fields))['items'][0]
    def check(self, minutes):
        return s.check(self.repo,now=self.now+timedelta(minutes=minutes))
    def test_once_and_restart(self):
        self.create(); self.assertEqual(self.check(59)['delivered'],0)
        self.assertEqual(self.check(60)['delivered'],1)
        self.repo=Repository(self.path); self.assertEqual(self.check(120)['delivered'],0)
        self.assertEqual(inbox.listing(self.repo)['notifications'][0]['source'],'field_schedule')
        self.assertIsNone(s.listing(self.repo)['items'][0]['next_due'])
    def test_recurring_catchup(self):
        self.create(repeat='daily'); self.assertEqual(self.check(60+3*1440)['delivered'],1)
        self.assertEqual(s.listing(self.repo)['items'][0]['next_due'],'2026-12-17T17:00:00+00:00')
        self.assertEqual(self.check(60+3*1440)['delivered'],0)
        self.assertEqual(self.check(60+4*1440)['delivered'],1)
    def test_yearly_leap_and_weekly(self):
        start=s.parse('2024-02-29T12:00Z'); now=s.parse('2026-01-01T00:00Z')
        self.assertEqual(s.stamp(s.next_after(start,'yearly',now)),'2028-02-29T12:00:00+00:00')
        self.assertEqual(s.next_after(start,'weekly',start),start+timedelta(days=7))
    def test_timer_and_disarm(self):
        timer=self.change('timer',title='Camp stove',seconds=60)['items'][0]
        self.assertEqual(self.check(0)['delivered'],0)
        self.change('disarm',id=timer['id'],revision=timer['revision']);self.assertEqual(self.check(1)['delivered'],0)
        with self.assertRaises(ValueError): self.change('delete',id=timer['id'],revision=timer['revision'])
    def test_full_inbox_retry(self):
        self.create()
        with patch.object(inbox,'LIMIT',0): self.assertEqual(self.check(60),{'delivered':0,'pending':1})
        self.assertEqual(self.check(61)['delivered'],1)
    def test_tasks_and_unarmed(self):
        item=self.create(kind='task'); self.change('complete',id=item['id'],revision=item['revision'])
        self.create(title='Private draft',notify=False)
        self.assertEqual(self.check(100)['delivered'],0)
    def test_input_validation(self):
        for fields in ({'repeat':'monthly'},{'notify':1},{'start':'2026-12-13T12:00'},{'kind':'timer'},{'kind':'task','repeat':'daily'},{'title':'bad\nline'},{'start':'2026-12-12T00:00Z'}):
            with self.subTest(fields=fields), self.assertRaises(ValueError): self.create(**fields)
        for seconds in (True,0,604801,1.5):
            with self.assertRaises(ValueError): self.change('timer',title='Test',seconds=seconds)
    def test_import_atomic_unarmed(self):
        event=dict(title='Imported',start='2024-01-01T00:00Z',repeat='yearly')
        with self.assertRaises(ValueError): self.change('import',items=[event,{**event,'repeat':'monthly'}])
        self.assertEqual(s.listing(self.repo)['items'],[])
        rows=self.change('import',items=[event])['items'];self.assertEqual(rows[0]['notify'],0)
    def test_inventory_optin(self):
        today=date(2026,12,13)
        supply_inventory.change(self.repo,dict(action='create',confirmed=True,name='Water',category='Water',quantity=1,unit='L',expiration='2026-12-13',maintenance='',notes=''),today=today)
        self.assertIsNone(s.check_inventory(self.repo,today=today));self.change('inventory',enabled=True)
        self.assertEqual(s.check_inventory(self.repo,today=today)['delivered'],1)
        self.repo=Repository(self.path);self.assertIsNone(s.check_inventory(self.repo,today=today))
        self.change('inventory',enabled=False);self.assertIsNone(s.check_inventory(self.repo,today=today+timedelta(days=1)))
    def test_update_and_limit(self):
        p=self.create();self.change('update',id=p['id'],revision=p['revision'],title='Changed',kind='event',start='2026-12-13T18:00Z',repeat='none',notify=True)
        with self.assertRaises(ValueError): self.change('delete',id=p['id'],revision=p['revision'])
        with patch.object(s,'LIMIT',1), self.assertRaises(ValueError): self.create()
    def test_monitor_and_authenticated_http(self):
        import json
        from http.client import HTTPConnection
        from threading import Thread
        from openrf.server import create_server
        self.create()
        server=create_server(self.repo,port=0)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        def call(method,body=None,auth=False,extra=None,suffix=''):
            c=HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                c.request(method,'/api/field/schedule'+suffix,None if body is None else json.dumps(body),{'Content-Type':'application/json',**({'Authorization':'Bearer '+server.admin_token} if auth else {}),**(extra or {})})
                r=c.getresponse();return r.status,r.read()
            finally:c.close()
        body={'action':'timer','confirmed':True,'title':'HTTP timer','seconds':300}
        try:
            self.assertEqual(call('GET')[0],401)
            self.assertEqual(call('POST',body)[0],401)
            self.assertEqual(call('POST',body,True,{'Origin':'https://example.org'})[0],403)
            self.assertEqual(call('GET',auth=True,suffix='?x=1')[0],400)
            self.assertEqual(call('POST',body,True)[0],200)
            status,raw=call('GET',auth=True);self.assertEqual(status,200)
            self.assertTrue(json.loads(raw)['monitor']['running'])
            self.assertEqual(len(json.loads(raw)['items']),2)
        finally:
            server.shutdown();server.server_close();thread.join(timeout=5)
        self.assertFalse(server.field_schedule_monitor.status()['running'])
    def test_backup_recovery(self):
        from openrf.local_backup import create
        from openrf.local_recovery import verify,recover,CONFIRMATION
        self.create(repeat='daily');self.check(60);self.change('inventory',enabled=True)
        before=s.listing(self.repo,now=self.now)
        output=TemporaryDirectory();self.addCleanup(output.cleanup)
        archive=Path(output.name)/'backup.zip';create(self.path,archive,confirmation='CREATE PRIVATE BACKUP')
        report=verify(archive);dest=Path(output.name)/'recovered'
        recover(archive,dest,confirmation=CONFIRMATION,expected_review=report['review_id'])
        restored=Repository(dest/'data'/self.path.name)
        self.assertEqual(s.listing(restored,now=self.now),before)
        self.assertEqual(inbox.listing(restored),inbox.listing(self.repo))
