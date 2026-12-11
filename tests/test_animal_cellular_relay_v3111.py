"""Private relay pull: stored fixes, never a verified collar contact."""
import http.client
import json
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from openrf.animal_tracking import direct_wifi as wifi, profiles, positions
from openrf.request_errors import RequestValidationError
from openrf.storage import Repository
from test_animal_direct_wifi_v3110 import DEVICE, KEY, NONCE, STAMP, NOW, frame


class RelayTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.repo = Repository(Path(tmp.name)/'db')
        self.profile = dict(action='create', confirm=True, name='Dog', species='Dog', notes='', receiver_scope=wifi.RELAY_SCOPE, collar_id=str(DEVICE))
        with patch('openrf.animal_tracking.profiles.now_iso', return_value=datetime.fromtimestamp(STAMP,timezone.utc).isoformat()):
            self.animal = profiles.change(self.repo,self.profile)['profiles'][0]
        self.body = dict(action='poll',confirm=True,animal_id=self.animal['id'],assignment_id=self.animal['assignment_id'],revision=1,address='100.64.0.1',port=8443,key=KEY.hex(),certificate='fixture',fingerprint='a'*64)

    def poll(self, raw=None, receipt=NOW, scope=wifi.RELAY_SCOPE, **kw):
        report=wifi.verify_frame(frame() if raw is None else raw,DEVICE,NONCE,KEY,receipt)
        with patch.object(wifi,'_tls_context',return_value=(None,b'')),patch.object(wifi,'_poll',return_value=(report,receipt)):
            return wifi.operate(self.repo,self.body|kw,scope=scope)

    def snapshot(self, now=NOW):
        with self.repo._connect() as db:
            return positions.snapshot(db,self.animal['assignment_id'],now_ms=now)

    def test_stored_fix_and_delayed_poll(self):
        late=NOW+600000
        result=self.poll(receipt=late)
        self.assertEqual(result['kind'],'OPENRF_CELLULAR_RELAY_RESULT')
        self.assertEqual(result['transport'],wifi.RELAY_SCOPE)
        self.assertFalse(result['direct_contact_verified']); self.assertIsNone(result['upload_utc_ms'])
        self.assertEqual(result['status'],'ACCEPTED')
        snap=self.snapshot(late)
        self.assertEqual(snap['freshness'],'STALE'); self.assertEqual(snap['fix_utc_ms'],(STAMP+1)*1000)
        self.assertIsNone(snap['contact_utc_ms']); self.assertEqual(snap['received_utc_ms'],late)
        self.repo=Repository(self.repo.path)
        self.assertEqual(self.poll(receipt=late+1000)['status'],'DUPLICATE')
        self.assertEqual(self.snapshot(late),snap)
        self.assertEqual(self.poll(frame(event=4,fix=STAMP*1000),receipt=late)['status'],'BEFORE_ASSIGNMENT')
        self.assertEqual(self.poll(frame(event=5,fix=(STAMP+3)*1000),receipt=late)['status'],'ACCEPTED')
        self.assertEqual(self.poll(frame(event=6,fix=(STAMP+2)*1000),receipt=late)['status'],'OLDER')
        self.assertEqual(self.snapshot(late)['fix_utc_ms'],(STAMP+3)*1000)
        with self.repo._connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM animal_latest_telemetry').fetchone()[0],0)

    def test_scope_and_addresses(self):
        for scope,addr in [(wifi.SCOPE,'192.168.1.1'),(wifi.SCOPE,'100.64.0.1'),(wifi.RELAY_SCOPE,'8.8.8.8'),(wifi.RELAY_SCOPE,'127.0.0.1'),(wifi.RELAY_SCOPE,'relay.example'),(wifi.RELAY_SCOPE,'100.128.0.1')]:
            with self.assertRaises(RequestValidationError): self.poll(scope=scope,address=addr)
        with self.assertRaises(RequestValidationError): self.poll(confirm=False)
        self.assertIsNone(self.snapshot())
        with self.assertRaises(RequestValidationError): profiles.change(self.repo,self.profile|{'receiver_scope':wifi.SCOPE,'name':'Other'})
        with self.assertRaises(RequestValidationError): profiles.change(self.repo,self.profile|{'collar_id':'!12345678'})
        self.assertEqual(self.poll(address='10.0.0.2')['status'],'ACCEPTED')

    def test_conflict_and_assignment_change(self):
        self.poll()
        self.assertEqual(self.poll(frame(lat=384000001))['status'],'EVENT_CONFLICT')
        self.assertIsNone(self.snapshot()['latitude'])
        def changed(*args):
            profiles.change(self.repo,self.profile|dict(action='update',id=self.animal['id'],revision=1,receiver_scope=wifi.SCOPE))
            return wifi.verify_frame(frame(event=4),DEVICE,NONCE,KEY,NOW),NOW
        with patch.object(wifi,'_tls_context',return_value=(None,b'')),patch.object(wifi,'_poll',side_effect=changed):
            with self.assertRaises(RequestValidationError): wifi.operate(self.repo,self.body,scope=wifi.RELAY_SCOPE)
        self.assertIsNone(self.snapshot())

    def test_authenticated_route(self):
        from openrf.server import create_server
        server=create_server(self.repo,port=0,require_auth=True)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        def req(auth=True,cross=False,path='/api/animals/cellular-relay'):
            headers={'Content-Type':'application/json'}
            if auth: headers['Authorization']='Bearer '+server.admin_token
            if cross: headers['Sec-Fetch-Site']='cross-site'
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                conn.request('POST',path,json.dumps(self.body),headers)
                r=conn.getresponse();r.read();return r.status
            finally: conn.close()
        try:
            with patch.object(wifi,'_tls_context',return_value=(None,b'')),patch.object(wifi,'_poll',return_value=(wifi.verify_frame(frame(),DEVICE,NONCE,KEY,NOW),NOW)) as poll:
                self.assertEqual(req(auth=False),401);self.assertEqual(req(cross=True),403)
                self.assertEqual(req(path='/api/animals/cellular-relay?x=1'),400)
                self.assertEqual(req(path='/api/animals/direct-wifi'),400)
                self.assertEqual(poll.call_count,0);self.assertEqual(req(),200);self.assertEqual(poll.call_count,1)
        finally: server.shutdown();server.server_close();worker.join(5)
