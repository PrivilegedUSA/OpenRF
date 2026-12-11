import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timezone
from openrf.storage import Repository
from openrf.animal_tracking import alerts, profiles, positions, zones
from openrf import automation_notifications as inbox
from openrf.request_errors import RequestValidationError
from test_animal_positions_v3102 import BODY, STAMP, SCOPE, packet


class AlertTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'db'; self.repo = Repository(self.path)
        with patch('openrf.animal_tracking.profiles.now_iso', return_value=datetime.fromtimestamp(STAMP, timezone.utc).isoformat()):
            self.animal = profiles.change(self.repo, BODY)['profiles'][0]
        self.zone_body = dict(action='create',confirm=True,name='Ranch',shape=dict(type='circle',center=[-120,38],radius_m=100),animal_ids=[1])
        self.zone = zones.change(self.repo,self.zone_body)['zones'][0]
        self.now = STAMP+1; self.mono = 0
        self.monitor = alerts.AnimalMonitor(self.repo,clock=lambda:self.mono,wall=lambda:self.now*1000)
        self.addCleanup(self.monitor.close)

    def arm(self, **kw):
        # Keep deterministic manual ticks; no real background thread needed.
        with patch('openrf.animal_tracking.alerts.threading.Thread') as thread:
            thread.return_value.is_alive.return_value=False
            self.monitor.change(dict(action='arm',confirm=True,zone_enabled=True,gap_enabled=True,gap_seconds=180,**kw))
            self.monitor.worker = None

    def fix(self, outside=False):
        self.now+=1; self.mono+=1
        p=packet(self.now)
        if outside: p['decoded']['position']['latitudeI']+=100000
        self.assertEqual(positions.ingest(self.repo,SCOPE,p,received_ms=self.now*1000),'ACCEPTED')
        self.monitor.tick()

    def notices(self):
        return inbox.listing(self.repo)['notifications']

    def test_transitions_and_duplicate(self):
        self.fix(); self.assertEqual(self.notices(),[])
        self.arm(); self.monitor.tick()
        self.fix(True); self.monitor.tick(); self.assertEqual(self.notices(),[])
        self.fix(True); self.assertEqual(self.notices()[0]['title'],'Possible safe-zone escape')
        self.fix(True); self.monitor.tick(); self.assertEqual(len(self.notices()),1)
        self.fix(); self.fix(); self.assertEqual([n['title'] for n in self.notices()],['Reported safe-zone reentry','Possible safe-zone escape'])
        self.assertTrue(all(n['source']=='animal_monitor' for n in self.notices()))
        self.monitor.change(dict(action='pause',confirm=True)); self.fix(True); self.fix(True)
        self.assertEqual(len(self.notices()),2)
        self.assertFalse(alerts.AnimalMonitor(Repository(self.path)).listing()['armed'])
        self.assertEqual(len(inbox.listing(Repository(self.path))['notifications']),2)

    def test_gap_and_recovery(self):
        self.arm(); self.monitor.tick()
        self.now+=180; self.mono+=180; self.monitor.tick(); self.monitor.tick()
        self.assertEqual([n['title'] for n in self.notices()],['Animal report gap'])
        self.fix(); self.now+=180; self.mono+=180; self.monitor.tick()
        self.assertEqual(len(self.notices()),2)
        # Wall clock rollback discards grace/zone baselines, not inbox history.
        self.now-=100; self.monitor.tick(); self.assertTrue(self.monitor.listing()['error'])
        self.monitor.tick(); self.assertEqual(len(self.notices()),2)

    def test_zone_revision_and_conflict_reset(self):
        self.arm(); self.fix(); self.fix(True)
        zones.change(self.repo,dict(self.zone_body,action='update',id=self.zone['id'],revision=self.zone['revision']))
        self.fix(True); self.assertEqual(self.notices(),[])
        self.fix(); p=packet(self.now); p['decoded']['position']['latitudeI']+=2000
        self.assertEqual(positions.ingest(self.repo,SCOPE,p,received_ms=self.now*1000),'CONFLICT')
        self.monitor.tick(); self.fix(); self.assertEqual(self.notices(),[])
        self.fix(True); self.fix(True); self.assertEqual(len(self.notices()),1)

    def test_geometry_capacity_and_validation(self):
        polygon=dict(type='polygon',vertices=[[0,0],[1,0],[1,1],[0,1]])
        self.assertEqual(alerts.side(polygon,.5,.5),'inside')
        self.assertEqual(alerts.side(polygon,2,.5),'outside')
        self.assertIsNone(alerts.side(polygon,1,.5))
        for body in [dict(action='arm',confirm=1),dict(action='arm',confirm=True,zone_enabled=True,gap_enabled=False,gap_seconds=True),dict(action='arm',confirm=True,zone_enabled=False,gap_enabled=False,gap_seconds=180)]:
            with self.assertRaises(RequestValidationError): self.monitor.change(body)
        self.arm(); self.fix(); self.fix(True)
        with self.repo._connect() as db:
            for _ in range(inbox.LIMIT): self.assertTrue(inbox.insert_animal_notice(db,'test','test','info','utc'))
        self.fix(True); self.fix(True)
        self.assertEqual(self.monitor.listing()['dropped'],1)
        self.assertEqual(len(self.notices()),inbox.LIMIT)

    def test_inbox_upgrade_from_storage_source(self):
        with self.repo._connect() as db:
            db.execute('DROP TABLE automation_notifications')
            db.execute("CREATE TABLE automation_notifications(id INTEGER PRIMARY KEY AUTOINCREMENT,source TEXT NOT NULL CHECK(source IN ('operator','rule_test','scheduled_storage')),severity TEXT NOT NULL,title TEXT NOT NULL,message TEXT NOT NULL,rule_id INTEGER,created_at_utc TEXT NOT NULL,acknowledged_at_utc TEXT)")
            db.execute("INSERT INTO automation_notifications VALUES(7,'scheduled_storage','warning','old','message',NULL,'utc','ack')")
            db.execute("UPDATE sqlite_sequence SET seq=11 WHERE name='automation_notifications'")
        self.repo = Repository(self.path)
        with self.repo._connect() as db:
            self.assertTrue(inbox.insert_animal_notice(db,'new','message','warning','utc'))
        self.assertEqual([(n['id'],n['source'],n['acknowledged_at_utc']) for n in self.notices()],[(12,'animal_monitor',None),(7,'scheduled_storage','ack')])

    def test_http_authorization_and_shutdown(self):
        import http.client
        import json
        import threading
        from openrf.server import create_server
        server=create_server(self.repo,port=0,require_auth=True)
        worker=threading.Thread(target=server.serve_forever,daemon=True); worker.start()
        def req(auth=True,cross=False,query=''):
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            headers={'Content-Type':'application/json'}
            if auth: headers['Authorization']='Bearer '+server.admin_token
            if cross: headers['Sec-Fetch-Site']='cross-site'
            try:
                conn.request('POST','/api/animals/alerts'+query,json.dumps(dict(action='arm',confirm=True,zone_enabled=True,gap_enabled=True,gap_seconds=180)),headers)
                response=conn.getresponse(); response.read(); return response.status
            finally: conn.close()
        try:
            self.assertEqual(req(auth=False),401); self.assertEqual(req(cross=True),403); self.assertEqual(req(query='?x=1'),400); self.assertEqual(req(),200)
            self.assertTrue(server.animal_monitor.listing()['armed'])
        finally:
            server.shutdown(); server.server_close(); worker.join(5)
        self.assertFalse(server.animal_monitor.worker.is_alive())

    def test_delayed_telemetry_and_stale_fixes(self):
        from openrf.animal_tracking import telemetry
        self.arm(); self.fix(); self.fix(True)
        self.now+=181; self.mono+=181; self.monitor.tick()
        self.assertEqual([n['title'] for n in self.notices()],['Animal report gap'])
        # A stale sampled fix cannot complete the pending escape. New fresh fix
        # after the gap establishes a new silent baseline, not a crossing.
        self.fix(True)
        self.assertEqual(len(self.notices()),1)
        self.now+=100; self.mono+=100
        report={'from':0xabcdef12,'decoded':{'portnum':'TELEMETRY_APP','telemetry':{'time':self.now,'deviceMetrics':{'batteryLevel':80}}}}
        self.assertEqual(telemetry.ingest(self.repo,SCOPE,report,received_ms=self.now*1000),'ACCEPTED')
        self.monitor.tick(); self.now+=100; self.mono+=100; self.monitor.tick()
        self.assertEqual(len(self.notices()),1)
        self.now+=80; self.mono+=80; self.monitor.tick()
        self.assertEqual(len(self.notices()),2)
        self.assertEqual(telemetry.ingest(self.repo,SCOPE,report,received_ms=self.now*1000),'DUPLICATE')
        self.now+=180; self.mono+=180; self.monitor.tick()
        self.assertEqual(len(self.notices()),2)
