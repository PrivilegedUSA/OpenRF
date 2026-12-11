import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from openrf.storage import Repository
from openrf.animal_tracking import profiles, zones
from openrf.request_errors import RequestValidationError
from openrf.server import create_server


class ZoneTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'db'; self.repo = Repository(self.path)
        for name in ('Dog','Goat'):
            profiles.change(self.repo,dict(action='create',confirm=True,name=name,species='',notes='',receiver_scope='',collar_id=''))
        self.body = dict(action='create',confirm=True,name='Ranch',shape=dict(type='circle',center=[-120,38],radius_m=100),animal_ids=[1,2])

    def test_lifecycle(self):
        z = zones.change(self.repo,self.body)['zones'][0]
        self.assertEqual(z['animal_ids'],[1,2]); self.assertEqual(len(z['ring']),97)
        self.assertEqual(z['ring'][0],z['ring'][-1])
        self.assertEqual(profiles.listing(Repository(self.path))['safe_zones'],[z])
        body = dict(self.body,action='update',id=z['id'],revision=z['revision'],shape=dict(type='polygon',vertices=[[-120,38],[-119.99,38],[-119.99,38.01]]))
        updated = zones.change(self.repo,body)['zones'][0]
        self.assertEqual(len(updated['ring']),4)
        with self.assertRaises(RequestValidationError): zones.change(self.repo,body)
        with self.assertRaises(RequestValidationError): zones.change(self.repo,dict(body,revision=updated['revision'],animal_ids=[999]))
        self.assertEqual(profiles.listing(self.repo)['safe_zones'],[updated])
        profiles.change(self.repo,dict(action='delete',confirm=True,id=1,revision=1))
        self.assertEqual(profiles.listing(self.repo)['safe_zones'][0]['animal_ids'],[2])
        self.assertEqual(zones.change(self.repo,dict(action='delete',confirm=True,id=z['id'],revision=updated['revision']))['zones'],[])

    def test_invalid_geometry(self):
        for shape in [dict(type='circle',center=[0,0],radius_m=True),dict(type='circle',center=[179.99,0],radius_m=100000),dict(type='circle',center=[0,85],radius_m=100000),dict(type='circle',center=[0,float('nan')],radius_m=100),dict(type='polygon',vertices=[[0,0],[1,1],[0,1],[1,0]]),dict(type='polygon',vertices=[[0,0],[1,0],[2,0]]),dict(type='polygon',vertices=[[0,0],[1,0],[1,1],[0,0]]),dict(type='polygon',vertices=[[179,0],[-179,0],[-179,1]]),dict(type='polygon',vertices=[[0,0],[1,0],[1,1],[0.5,0],[0,1]])]:
            with self.subTest(shape=shape),self.assertRaises(RequestValidationError): zones.change(self.repo,dict(self.body,shape=shape))
        for bad in [dict(animal_ids=[1,1]),dict(animal_ids=[True]),dict(confirm=1),dict(name='\x00'),dict(animal_ids=[3])]:
            with self.subTest(bad=bad),self.assertRaises(RequestValidationError): zones.change(self.repo,dict(self.body,**bad))
        self.assertEqual(profiles.listing(self.repo)['safe_zones'],[])

    def test_http(self):
        server=create_server(self.repo,port=0,require_auth=True); worker=threading.Thread(target=server.serve_forever,daemon=True); worker.start()
        def req(auth=True,cross=False,path='/api/animals/zones'):
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5); headers={'Content-Type':'application/json'}
            if auth: headers['Authorization']='Bearer '+server.admin_token
            if cross: headers['Sec-Fetch-Site']='cross-site'
            try:
                conn.request('POST',path,json.dumps(self.body),headers); response=conn.getresponse(); response.read(); return response.status
            finally: conn.close()
        try:
            self.assertEqual(req(auth=False),401); self.assertEqual(req(cross=True),403); self.assertEqual(req(path='/api/animals/zones?x=1'),400); self.assertEqual(req(),200)
        finally: server.shutdown(); server.server_close(); worker.join(5)
