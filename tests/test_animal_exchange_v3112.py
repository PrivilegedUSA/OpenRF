import json
from pathlib import Path
import tempfile
import unittest
import uuid
import http.client
import threading
from openrf.storage import Repository
from openrf.animal_tracking import exchange, profiles
from openrf.request_errors import RequestValidationError
from openrf.server import create_server


class ExchangeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'db';self.repo=Repository(self.path)
        self.a,self.b,self.z=[str(uuid.uuid4()) for _ in range(3)]
        self.root=dict(version=5,profiles=[dict(id=self.a,name='Dog',species='Dog',collar='!aabbccdd',safeZones=[dict(sharedId=self.z)]),dict(id=self.b,name='Goat',species='Goat',collar=None,safeZones=[dict(sharedId=self.z)])],sharedZones=[dict(id=self.z,name='Ranch',lat=38.1,lon=-120.1,radiusMeters=100,vertices=[])],retainedFixes=[dict(id=self.a,lat=38.11,lon=-120.11,fixMillis=123)],autoRetain=True)
    def body(self, action='preview', **kw):
        return dict(action=action,raw=json.dumps(self.root),receiver_scope='meshtastic-aabb0001',**kw)
    def review(self): return exchange.operate(self.repo,self.body())
    def commit(self,p): return exchange.operate(self.repo,self.body('import',digest=p['digest'],confirm=True))
    def test_preview_commit_restart_and_duplicate(self):
        p=self.review();self.assertEqual(p['conflicts'],[]);self.assertEqual(p['retained_fixes_omitted'],1)
        self.assertEqual(profiles.listing(self.repo)['profiles'],[])
        self.assertEqual(self.commit(p)['animals'],2)
        data=profiles.listing(Repository(self.path));self.assertEqual(len(data['profiles']),2);self.assertEqual(len(data['safe_zones'][0]['animal_ids']),2)
        self.assertTrue(all(x['latest_position'] is None for x in data['profiles']))
        self.assertTrue(self.review()['conflicts'])
        with self.assertRaises(RequestValidationError): self.commit(p)
        self.assertEqual(len(profiles.listing(self.repo)['profiles']),2)
    def test_stale_preview_and_conflict_atomic(self):
        p=self.review();profiles.change(self.repo,dict(action='create',confirm=True,name='Other',species='Dog',notes='',receiver_scope='other',collar_id='!aabbccdd'))
        with self.assertRaises(RequestValidationError): self.commit(p)
        data=profiles.listing(self.repo);self.assertEqual(len(data['profiles']),1);self.assertEqual(data['safe_zones'],[])
    def test_invalid_inputs(self):
        for raw in ['{"version":5,"version":5}', '{"x":NaN}', '['*1000, '{}']:
            with self.assertRaises(RequestValidationError): exchange.operate(self.repo,dict(action='preview',raw=raw,receiver_scope=''))
        for scope in ('','invalid','meshtastic-00000000','meshtastic-ffffffff','direct-wifi'):
            with self.assertRaises(RequestValidationError): exchange.operate(self.repo,dict(self.body(),receiver_scope=scope))
        with self.assertRaises(RequestValidationError): self.commit(dict(digest='bad'))
        self.root['profiles'][1]['safeZones']=[dict(sharedId=str(uuid.uuid4()))]
        with self.assertRaises(RequestValidationError): self.review()
        self.assertEqual(profiles.listing(self.repo)['profiles'],[])
    def test_export_roundtrip_and_no_history(self):
        self.commit(self.review());data=exchange.operate(self.repo,dict(action='export',confirm=True))
        self.assertEqual(data['retainedFixes'],[]);self.assertFalse(data['autoRetain']);self.assertEqual(len(data['profiles']),2)
        animals,zone,count=exchange.decode(json.dumps(data),'newscope');self.assertEqual(len(zone[0]['members']),2);self.assertEqual(count,0)
        self.assertEqual({a['name'] for a in animals},{'Dog','Goat'})
    def test_polygon_roundtrip(self):
        z=self.root['sharedZones'][0];z.update(radiusMeters=0,vertices=[dict(lat=38.1,lon=-120.1),dict(lat=38.11,lon=-120.1),dict(lat=38.11,lon=-120.11)])
        self.commit(self.review());data=exchange.operate(self.repo,dict(action='export',confirm=True));self.assertEqual(len(data['sharedZones'][0]['vertices']),3);exchange.decode(json.dumps(data),'other')
    def test_http(self):
        server=create_server(self.repo,port=0,require_auth=True);worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        def req(auth=True,cross=False):
            c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5);h={'Content-Type':'application/json'}
            if auth:h['Authorization']='Bearer '+server.admin_token
            if cross:h['Sec-Fetch-Site']='cross-site'
            try:c.request('POST','/api/animals/exchange',json.dumps(self.body()),h);r=c.getresponse();r.read();return r.status
            finally:c.close()
        try:self.assertEqual(req(False),401);self.assertEqual(req(True,True),403);self.assertEqual(req(),200)
        finally:server.shutdown();server.server_close();worker.join(5)
