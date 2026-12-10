"""Historical peer weather reports, separate from local weather archive."""
import http.client
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from openrf.device_peers import change, listing
from openrf.device_profile import change as profile
from openrf.device_sensors import operate
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository
from openrf.weather import WeatherStore


class SensorExchangeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.a = Repository(Path(temp.name) / 'a.db')
        self.b = Repository(Path(temp.name) / 'b.db')
        self.wa, self.wb = (WeatherStore(r.path) for r in (self.a, self.b))
        for r in (self.a, self.b):
            profile(r, dict(action='create', confirmed=True, name='Test unit', role='field'))
        ac, bc = (listing(r)['local_card'] for r in (self.a, self.b))
        self.aid, self.bid = (json.loads(c)['installation_id'] for c in (ac, bc))
        for r, card in ((self.a, bc), (self.b, ac)):
            change(r, dict(action='enroll', confirmed=True, card=card))
        self.key = 'ab' * 32
        self.station = self.wa.create_station({'name':'Private station'})['id']
        self.wa.add_manual(dict(station_id=self.station, measurements={'temperature_c':10}))
        self.wa.save_rtl433_sample(self.station, dict(model='Private model',device_id='Private ID',measurements={'temperature_c':20.5,'humidity_pct':55}), '2025-01-01T12:00:00Z', 433.92)
        self.sample = operate(self.a,dict(action='list',confirmed=True))['readings'][0]

    def prepare(self, **kw):
        return operate(self.a,dict(action='prepare',confirmed=True,peer_id=self.bid,key=self.key,source_id=self.sample['source_id'],digest=self.sample['digest'])|kw)['envelope']

    def receive(self, envelope, action='preview', **kw):
        return operate(self.b,dict(action=action,confirmed=True,peer_id=self.aid,key=self.key,envelope=envelope)|kw)

    def archive(self):
        return operate(self.b,dict(action='archive',confirmed=True))['reports']

    def test_persistence_and_separation(self):
        self.assertEqual(len(operate(self.a,dict(action='list',confirmed=True))['readings']),1)
        raw=self.prepare()
        for forbidden in ('Private','433.92','source_device','station_id',self.key):
            self.assertNotIn(forbidden,raw)
        preview=self.receive(raw)
        self.assertTrue(preview['historical']);self.assertFalse(preview['live']);self.assertFalse(preview['hardware_verified'])
        self.assertEqual(preview['record']['measurements']['temperature_c'],20.5)
        self.assertEqual(preview['record']['observed_at_utc'],'2025-01-01T12:00:00Z')
        self.assertEqual(self.archive(),[])
        self.receive(raw,'import')
        self.b=Repository(self.b.path)
        self.assertEqual(len(self.archive()),1)
        self.assertEqual(self.wb.stations(),[])
        self.assertTrue(self.receive(raw)['already_imported'])
        with self.assertRaises(RequestValidationError):self.receive(raw,'import')
        change(self.b,dict(action='remove',confirmed=True,installation_id=self.aid))
        self.assertEqual(len(self.archive()),1)
        with self.assertRaises(RequestValidationError):self.receive(raw)

    def test_validation(self):
        raw=self.prepare();parsed=json.loads(raw)
        for bad in (raw.replace('20.5','21.5'),raw.replace('"kind":','"kind":"duplicate","kind":'),json.dumps(parsed|{'hardware_verified':True}),raw.replace('20.5','NaN'),raw.replace('20.5','true'),raw.replace('2025-01-01T12:00:00Z','9999-01-01T12:00:00Z')):
            with self.assertRaises(RequestValidationError):self.receive(bad,'import')
        for kw in ({'key':'cd'*32},{'confirmed':False},{'peer_id':self.bid},{'extra':True}):
            with self.assertRaises(RequestValidationError):self.receive(raw,'import',**kw)
        with self.assertRaises(RequestValidationError):self.prepare(digest='a'*64)
        with self.assertRaises(RequestValidationError):self.prepare(source_id=1)
        self.assertEqual(self.archive(),[])

    def test_concurrent_duplicate_and_capacity(self):
        raw=self.prepare()
        def attempt(_):
            try:return self.receive(raw,'import')['status']
            except RequestValidationError:return 'rejected'
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sorted(pool.map(attempt,range(4))),['imported','rejected','rejected','rejected'])
        with self.b._connect() as db:
            db.executemany('INSERT INTO ecosystem_sensor_reports VALUES(?,?,?,?)', [(self.aid,i,'{}','2025-01-01T00:00:00Z') for i in range(100,227)])
        self.wa.save_rtl433_sample(self.station,dict(model='Test',measurements={'humidity_pct':40}),'2025-01-02T12:00:00Z',433.92)
        self.sample=operate(self.a,dict(action='list',confirmed=True))['readings'][0]
        with self.assertRaisesRegex(RequestValidationError,'archive full'):self.receive(self.prepare(),'import')
        self.assertEqual(len(self.archive()),128)

    def test_private_http(self):
        server=create_server(self.b,port=0,require_auth=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        body=dict(action='import',confirmed=True,peer_id=self.aid,key=self.key,envelope=self.prepare())
        def req(auth=True,cross=False,query=''):
            headers={'Content-Type':'application/json'}
            if auth:headers['Authorization']='Bearer '+server.admin_token
            if cross:headers['Sec-Fetch-Site']='cross-site'
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                conn.request('POST','/api/device/peer-sensor'+query,json.dumps(body),headers)
                r=conn.getresponse();return r.status,r.getheader('Cache-Control'),r.read()
            finally:conn.close()
        try:
            self.assertEqual(req(auth=False)[0],401);self.assertEqual(req(cross=True)[0],403);self.assertEqual(req(query='?send=1')[0],400)
            status,cache,raw=req();self.assertEqual(status,200);self.assertIn('no-store',cache);self.assertNotIn(self.key.encode(),raw)
            self.assertEqual(json.loads(raw)['status'],'imported');self.assertEqual(req()[0],400)
        finally:server.shutdown();thread.join(5);server.server_close()
