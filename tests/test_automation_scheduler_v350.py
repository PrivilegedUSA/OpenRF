"""Explicit authorization, bounded recurrence and shutdown of local checks."""
import json
import threading
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from openrf.automation_scheduler import StorageScheduler
from openrf.automation_notifications import listing as inbox
from openrf.server import create_server
from openrf.storage import Repository


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Repository(Path(temp.name)/'main.sqlite')
        self.now = 100.
        self.reads = 0
        self.free = 20
        def read(path):
            self.assertEqual(path, self.repo.path)
            self.reads += 1
            return {'storage': {'state':'OS_REPORTED','free_bytes':self.free,'total_bytes':100}}
        self.manager = StorageScheduler(self.repo,read=read,clock=lambda:self.now)
        self.addCleanup(self.manager.close)

    def change(self, action, **kwargs):
        return self.manager.change(dict(action=action,confirmed=True,**kwargs))

    def configure(self):
        return self.change('configure',interval_seconds=60,threshold_percent=20)

    def arm_manual(self):
        # Deterministic tick test, independent of wall-clock scheduling.
        with patch.object(self.manager,'_loop',lambda:None):
            self.change('arm')
        self.manager._worker.join(timeout=2)

    def test_recurrence_and_persistence(self):
        self.assertIsNone(self.manager.listing()['schedule'])
        self.configure();self.manager._tick();self.assertEqual(self.reads,0)
        self.arm_manual();self.manager._tick()
        self.assertEqual(self.manager.listing()['schedule']['last_state'],'matched')
        self.assertEqual(self.manager.listing()['next_check_seconds'],60)
        self.now+=59;self.manager._tick();self.assertEqual(self.reads,1)
        self.now+=1000;self.free=21;self.manager._tick()
        self.assertEqual(self.reads,2) # no replay
        self.assertEqual(self.manager.listing()['schedule']['last_state'],'not_matched')
        self.assertEqual(inbox(self.repo)['notifications'],[])
        restarted=StorageScheduler(Repository(self.repo.path),read=lambda p:self.fail('read on restart'))
        self.addCleanup(restarted.close)
        self.assertFalse(restarted.listing()['armed']);restarted._tick()
        self.assertEqual(restarted.listing()['schedule']['last_percent'],21)
        self.change('pause');self.now+=1000;self.manager._tick();self.assertEqual(self.reads,2)
        self.change('delete');self.assertIsNone(self.manager.listing()['schedule'])

    def test_unknown_and_exact_boundary(self):
        self.configure();self.arm_manual();self.free=True;self.manager._tick()
        self.assertEqual(self.manager.listing()['schedule']['last_state'],'unknown')
        self.assertIsNone(self.manager.listing()['schedule']['last_percent'])
        self.change('configure',interval_seconds=60,threshold_percent=19.999)
        self.assertFalse(self.manager.listing()['armed']);self.arm_manual();self.free=20;self.manager._tick()
        self.assertEqual(self.manager.listing()['schedule']['last_state'],'not_matched')

    def test_contract_and_upgrade(self):
        with self.assertRaises(ValueError):self.change('arm')
        for fields in ({'interval_seconds':True},{'interval_seconds':59},{'interval_seconds':3601},{'threshold_percent':True},{'threshold_percent':float('nan')},{'confirmed':1},{'path':'/tmp'}):
            with self.subTest(fields=fields),self.assertRaises(ValueError):
                self.manager.change(dict(action='configure',confirmed=True,interval_seconds=60,threshold_percent=20)|fields)
        with self.repo._connect() as db:db.execute('DROP TABLE automation_storage_schedule')
        self.repo=Repository(self.repo.path);self.assertIsNone(StorageScheduler(self.repo).listing()['schedule'])

    def test_worker_pause_discards_inflight_read(self):
        entered,release=threading.Event(),threading.Event()
        def read(_):
            entered.set();release.wait(3)
            return {'storage': {'state':'OS_REPORTED','free_bytes':1,'total_bytes':100}}
        self.manager._read=read
        self.configure();self.change('arm');self.assertTrue(entered.wait(3))
        try:
            self.change('pause');self.assertFalse(self.manager.listing()['armed'])
            with self.assertRaises(ValueError):self.change('arm')
        finally:release.set()
        self.assertTrue(self.manager.close())
        self.assertIsNone(self.manager.listing()['schedule']['last_checked_utc'])

    def test_real_worker_and_shutdown(self):
        self.configure();self.change('arm')
        deadline=time.monotonic()+3
        while not self.manager.listing()['schedule']['last_checked_utc'] and time.monotonic()<deadline:time.sleep(.02)
        self.assertEqual(self.manager.listing()['schedule']['last_state'],'matched')
        self.assertTrue(self.manager.close());self.assertFalse(self.manager._worker.is_alive())
        with self.assertRaises(ValueError):self.change('arm')

    def test_private_http(self):
        server=create_server(self.repo,port=0)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def call(method,body=None,auth=False,extra=None,suffix=''):
            conn=HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                conn.request(method,'/api/automation/schedule'+suffix,None if body is None else json.dumps(body),{'Content-Type':'application/json',**({'Authorization':'Bearer '+server.admin_token} if auth else {}),**(extra or {})})
                r=conn.getresponse();return r.status,r.read()
            finally:conn.close()
        body=dict(action='configure',confirmed=True,interval_seconds=60,threshold_percent=10)
        try:
            self.assertEqual(call('GET')[0],401)
            self.assertEqual(call('POST',body)[0],401)
            self.assertEqual(call('POST',body,True,{'Origin':'https://example.org'})[0],403)
            self.assertEqual(call('GET',auth=True,suffix='?x=1')[0],400)
            self.assertEqual(call('POST',body,True)[0],200)
            self.assertFalse(json.loads(call('GET',auth=True)[1])['armed'])
            self.assertEqual(call('POST',dict(action='arm',confirmed=True),True)[0],200)
            self.assertEqual(call('POST',dict(action='pause',confirmed=True),True)[0],200)
            # The new mode requires separate authorization and the same origin checks.
            body=dict(action='arm_notifications',confirmed=True)
            self.assertEqual(call('POST',body)[0],401)
            self.assertEqual(call('POST',body,True,{'Origin':'https://example.org'})[0],403)
            deadline=time.monotonic()+3
            while server.automation_scheduler.listing()['checking'] and time.monotonic()<deadline:time.sleep(.02)
            status,payload=call('POST',body,True)
            self.assertEqual(status,200);self.assertTrue(json.loads(payload)['automatic_notifications'])
            self.assertEqual(call('POST',dict(action='pause',confirmed=True),True)[0],200)
        finally:
            server.shutdown();server.server_close();thread.join(timeout=5)
        self.assertFalse(server.automation_scheduler._worker.is_alive())
