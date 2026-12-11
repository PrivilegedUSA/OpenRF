import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from openrf.storage import Repository
from openrf.vehicle_diagnostics import garage
from openrf.request_errors import RequestValidationError
from openrf.server import create_server


class VehicleGarageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'db'
        self.repo = Repository(self.path)
        self.body = dict(action='create',confirm=True,name='Truck',year=2004,make='Example',model='Test',notes='Local only')

    def test_lifecycle(self):
        self.assertEqual(garage.listing(self.repo)['profiles'], [])
        r = garage.change(self.repo,self.body)['profiles'][0]
        self.assertEqual(garage.listing(Repository(self.path))['profiles'][0],r)
        body = dict(self.body,action='update',id=r['id'],revision=r['revision'],name='Updated')
        updated = garage.change(self.repo,body)['profiles'][0]
        self.assertEqual(updated['revision'],2)
        with self.assertRaises(RequestValidationError): garage.change(self.repo,body)
        self.assertEqual(garage.change(self.repo,dict(action='delete',confirm=True,id=r['id'],revision=2))['profiles'],[])
        with self.assertRaises(RequestValidationError): garage.change(self.repo,body)

    def test_validation(self):
        for bad in [dict(confirm=1),dict(year=True),dict(year=1800),dict(name=' '),dict(notes='\x00'),dict(vin='not allowed'),dict(action='scan'),dict(make=[]),dict(model='x'*61)]:
            with self.subTest(bad=bad),self.assertRaises(RequestValidationError): garage.change(self.repo,dict(self.body,**bad))
        self.assertFalse(garage.listing(self.repo)['vehicle_identity_verified'])
        for _ in range(64): garage.change(self.repo,dict(self.body,year=None))
        with self.assertRaises(RequestValidationError): garage.change(self.repo,self.body)

    def test_http(self):
        server=create_server(self.repo,port=0,require_auth=True)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        def req(method,body=None,auth=True,cross=False,query=''):
            c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            h={'Content-Type':'application/json'}
            if auth:h['Authorization']='Bearer '+server.admin_token
            if cross:h['Sec-Fetch-Site']='cross-site'
            try:
                c.request(method,'/api/hardware/vehicle-garage'+query,json.dumps(body) if body is not None else None,h)
                r=c.getresponse();r.read();return r.status
            finally:c.close()
        try:
            self.assertEqual(req('GET',auth=False),401)
            self.assertEqual(req('POST',self.body,cross=True),403)
            self.assertEqual(req('GET',query='?x=1'),400)
            self.assertEqual(req('POST',self.body),200)
            self.assertEqual(req('GET'),200)
        finally:server.shutdown();server.server_close();worker.join(5)
