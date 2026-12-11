import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch
from openrf import device_profile, device_peers
from openrf.animal_tracking import gateway, positions, profiles
from openrf.request_errors import RequestValidationError
from openrf.storage import Repository
from test_animal_positions_v3102 import BODY, SCOPE, STAMP, packet


class GatewayTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.a, self.b = [Repository(Path(tmp.name)/f'{n}.db') for n in ('a','b')]
        for repo in (self.a,self.b):
            device_profile.change(repo, dict(action='create',confirmed=True,name='Test unit',role='field'))
        ac,bc = [device_peers.listing(r)['local_card'] for r in (self.a,self.b)]
        self.aid,self.bid = [json.loads(c)['installation_id'] for c in (ac,bc)]
        for repo,card in ((self.a,bc),(self.b,ac)):
            device_peers.change(repo,dict(action='enroll',confirmed=True,card=card))
        self.scope = gateway._scope(self.aid,SCOPE)
        with patch('openrf.animal_tracking.profiles.now_iso',return_value=datetime.fromtimestamp(STAMP,timezone.utc).isoformat()):
            self.animal = profiles.change(self.a,BODY)['profiles'][0]
            self.target = profiles.change(self.b,dict(BODY,receiver_scope=self.scope))['profiles'][0]
        self.now = (STAMP+10)*1000
        self.key = 'ab'*32
        self.assertEqual(positions.ingest(self.a,SCOPE,packet(),received_ms=self.now-1000),'ACCEPTED')

    def prepare(self, **kw):
        return gateway.operate(self.a,dict(action='prepare',confirm=True,peer_id=self.bid,key=self.key,animal_id=self.animal['id'])|kw,now_ms=self.now)

    def receive(self, raw, action='import', now=None, **kw):
        return gateway.operate(self.b,dict(action=action,confirm=True,peer_id=self.aid,key=self.key,envelope=raw)|kw,now_ms=self.now if now is None else now)

    def test_preview_import_replay_and_original_time(self):
        prepared=self.prepare(); raw=prepared['envelope']; self.assertEqual(prepared['target_scope'],self.scope); self.assertNotIn(self.key,raw)
        self.assertEqual(self.receive(raw,'preview')['status'],'preview')
        with self.b._connect() as db:
            self.assertIsNone(positions.snapshot(db,self.target['assignment_id']))
        self.assertEqual(self.receive(raw)['status'],'ACCEPTED')
        self.b=Repository(self.b.path)
        self.assertEqual(self.receive(raw,now=self.now+1000)['status'],'DUPLICATE')
        with self.b._connect() as db:
            snap=positions.snapshot(db,self.target['assignment_id'],now_ms=self.now+181000)
            self.assertEqual(snap['freshness'],'STALE'); self.assertEqual(snap['received_utc_ms'],self.now-1000)
        with self.assertRaises(RequestValidationError):
            gateway.operate(self.b,dict(action='prepare',confirm=True,peer_id=self.aid,key=self.key,animal_id=self.target['id']),now_ms=self.now)

    def test_invalid_auth_and_expiry(self):
        raw=self.prepare()['envelope']; modified=json.loads(raw);modified['latitude']=39
        for text,kw in [(json.dumps(modified),{}),(raw,{'key':'cd'*32}),(raw,{'now':self.now+900001}),(raw,{'now':self.now-1}),(raw,{'confirm':False}),(raw.replace('"kind":','"kind":"duplicate","kind":'),{})]:
            with self.assertRaises(RequestValidationError): self.receive(text,**kw)
        with self.b._connect() as db: self.assertIsNone(positions.snapshot(db,self.target['assignment_id']))

    def test_assignment_scope_and_retirement(self):
        raw=self.prepare()['envelope']
        profiles.change(self.b,dict(BODY,action='update',id=self.target['id'],revision=1,receiver_scope=SCOPE))
        with self.assertRaises(RequestValidationError): self.receive(raw)
        with patch('openrf.animal_tracking.profiles.now_iso',return_value=datetime.fromtimestamp(STAMP+5,timezone.utc).isoformat()):
            profiles.change(self.b,dict(BODY,action='update',id=self.target['id'],revision=2,receiver_scope=self.scope))
        self.assertEqual(self.receive(raw)['status'],'BEFORE_ASSIGNMENT')

    def test_conflict_and_old_fix_rejected(self):
        original=self.prepare()['envelope']; self.assertEqual(self.receive(original)['status'],'ACCEPTED')
        conflict=json.loads(original);conflict.pop('tag');conflict['latitude']=39;conflict['tag']=gateway._tag(bytes.fromhex(self.key),conflict)
        self.assertEqual(self.receive(json.dumps(conflict))['status'],'CONFLICT')
        with self.b._connect() as db: self.assertIsNone(positions.snapshot(db,self.target['assignment_id'],now_ms=self.now)['latitude'])
        p=packet();p['decoded']['position']['latitudeI']+=1000;positions.ingest(self.a,SCOPE,p,received_ms=self.now)
        with self.assertRaises(RequestValidationError): self.prepare()

    def test_peer_required(self):
        raw=self.prepare()['envelope']
        with self.b._connect() as db: db.execute('DELETE FROM ecosystem_peers')
        with self.assertRaises(RequestValidationError): self.receive(raw)

    def test_authenticated_endpoint(self):
        import http.client
        import threading
        from openrf.server import create_server
        server=create_server(self.b,port=0,require_auth=True)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        body=dict(action='preview',confirm=True,peer_id=self.aid,key=self.key,envelope=self.prepare()['envelope'])
        def req(auth=True,cross=False,query='',payload=body):
            headers={'Content-Type':'application/json'}
            if auth: headers['Authorization']='Bearer '+server.admin_token
            if cross: headers['Sec-Fetch-Site']='cross-site'
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                conn.request('POST','/api/animals/gateway'+query,json.dumps(payload),headers)
                r=conn.getresponse();r.read();return r.status
            finally: conn.close()
        try:
            with patch('openrf.animal_tracking.gateway.time.time_ns',return_value=self.now*1_000_000):
                self.assertEqual(req(auth=False),401)
                self.assertEqual(req(cross=True),403)
                self.assertEqual(req(query='?x=1'),400)
                self.assertEqual(req(payload=[]),400)
                self.assertEqual(req(),200)
        finally: server.shutdown();server.server_close();worker.join(5)
