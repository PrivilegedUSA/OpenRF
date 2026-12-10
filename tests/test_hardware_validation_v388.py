import http.client
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from openrf.hardware_validation import change, listing
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


class HardwareValidationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'db'; self.repo = Repository(self.path)

    def body(self, **kwargs):
        return dict(dict(confirm=True, check_key='power_output', revision=0,
                         outcome='operator_reported_pass', hardware='fixture model',
                         reference='fixture report', notes='synthetic test evidence'), **kwargs)

    def test_defaults_persistence_reset(self):
        base = listing(self.repo)
        self.assertEqual(len(base['checks']), 14)
        self.assertTrue(all(r['outcome']=='pending' and r['revision']==0 for r in base['checks']))
        change(self.repo, self.body())
        saved = listing(Repository(self.path))
        row = next(r for r in saved['checks'] if r['check_key']=='power_output')
        self.assertEqual(row['outcome'], 'operator_reported_pass')
        self.assertEqual(row['revision'], 1)
        self.assertTrue(row['updated_at_utc'])
        for k in ('hardware_verified','control_authorized','performs_transmission'):
            self.assertIs(saved[k], False)
        change(self.repo, self.body(revision=1,outcome='pending',hardware='',reference='',notes=''))
        with self.assertRaises(RequestValidationError): change(self.repo,self.body(revision=1))

    def test_strict(self):
        for fields in ({'confirm':1},{'revision':True},{'check_key':'unknown'}, {'outcome':'verified'}, {'hardware':''}, {'reference':''}, {'notes':''}, {'notes':'x'*501}, {'notes':'\x00'}, {'command':'on'}, {'outcome':'blocked','notes':''}):
            with self.subTest(fields=fields), self.assertRaises(RequestValidationError): change(self.repo,self.body(**fields))
        self.assertTrue(all(r['revision']==0 for r in listing(self.repo)['checks']))

    def test_concurrent(self):
        other=Repository(self.path)
        def attempt(repo):
            try: change(repo,self.body()); return True
            except RequestValidationError: return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(attempt,(self.repo,other))),[False,True])

    def test_http(self):
        server=create_server(self.repo,port=0,require_auth=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        def req(method='GET',body=None,auth=True,cross=False,query=''):
            c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5); h={'Content-Type':'application/json'}
            if auth:h['Authorization']='Bearer '+server.admin_token
            if cross:h['Sec-Fetch-Site']='cross-site'
            try:
                c.request(method,'/api/hardware/validation'+query,json.dumps(body) if body is not None else None,h)
                r=c.getresponse(); data=r.read();return r.status,r.getheader('Cache-Control'),json.loads(data) if r.status==200 else None
            finally:c.close()
        try:
            self.assertEqual(req(auth=False)[0],401)
            self.assertEqual(req('POST',self.body(),auth=False)[0],401)
            self.assertEqual(req('POST',self.body(),cross=True)[0],403)
            self.assertEqual(req(query='?x=1')[0],400)
            self.assertEqual(req('POST',self.body(notes='x'*9000))[0],400)
            status,cache,data=req('POST',self.body());self.assertEqual((status,cache),(200,'no-store'));self.assertFalse(data['hardware_verified'])
            self.assertEqual(req('POST',self.body())[0],400)
        finally:server.shutdown();server.server_close();thread.join(5)
