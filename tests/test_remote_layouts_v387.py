import http.client
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from openrf.remote_layouts import change, listing
from openrf.remote_profiles import change as profile_change
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


class RemoteLayoutsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'db'; self.repo = Repository(self.path)
        self.profile = profile_change(self.repo, dict(action='create', confirm=True, name='TV', driver_key='ir_remote', notes=''))['profiles'][0]

    def body(self, row=None):
        row = row or listing(self.repo)['profiles'][0]
        return dict(action='save', confirm=True, id=row['id'], revision=row['revision'], layout_revision=row['layout_revision'], buttons=row['buttons'])

    def test_persistence_reset_and_profile_independence(self):
        with self.repo._connect() as db:
            db.execute('INSERT INTO ir_bindings VALUES(?,?,?,?,?,?,?,?)', (self.profile['id'],'power',1,'token','bridge',1,2,'2026-12-10T00:00:00Z'))
        old = self.body(); old['buttons'].reverse(); old['buttons'][0].update(label='Source', visible=False)
        saved = change(self.repo, old)['profiles'][0]
        self.assertEqual(saved['layout_revision'], 1)
        self.assertEqual(saved['revision'], self.profile['revision'])
        with self.repo._connect() as db:
            self.assertEqual(db.execute('SELECT token FROM ir_bindings').fetchone()[0], 'token')
        self.assertEqual(saved['buttons'], old['buttons'])
        self.assertEqual(listing(Repository(self.path))['profiles'], [saved])
        with self.assertRaises(RequestValidationError): change(self.repo, old)
        reset = self.body(saved); reset.pop('buttons'); reset['action']='reset'
        restored = change(self.repo, reset)['profiles'][0]
        self.assertEqual(restored['layout_revision'], 2); self.assertEqual(restored['buttons'][0]['action'], 'power')
        with self.assertRaises(RequestValidationError): change(self.repo, reset)
        profile_change(self.repo, dict(action='update', confirm=True, id=self.profile['id'], revision=1, name='Other', driver_key='garage_gate', notes=''))
        new = listing(self.repo)['profiles'][0]; self.assertEqual(new['layout_revision'], 0); self.assertEqual(new['buttons'][0]['action'], 'open')
        with self.assertRaises(RequestValidationError): change(self.repo, self.body(restored))
        change(self.repo, self.body(new))
        profile_change(self.repo, dict(action='delete', confirm=True, id=new['id'], revision=new['revision']))
        self.assertEqual(listing(self.repo)['profiles'], [])
        with self.repo._connect() as db:self.assertEqual(db.execute('SELECT count(*) FROM remote_layouts').fetchone()[0], 0)

    def test_strict_input(self):
        for bad in ({'action':'send','confirm':True}, {**self.body(),'confirm':1}, {**self.body(),'layout_revision':True}, {**self.body(),'port':'ttyUSB0'}, {**self.body(),'buttons':[]}, {**self.body(),'buttons':[{}]*5}):
            with self.subTest(bad=bad), self.assertRaises(RequestValidationError):change(self.repo,bad)
        for fields in ({'action':'open'}, {'label':'x'*33}, {'label':'\x00'}, {'visible':1}, {'command':'send'}):
            body=self.body();body['buttons'][0].update(fields)
            with self.subTest(fields=fields), self.assertRaises(RequestValidationError):change(self.repo,body)
        body=self.body();body['buttons'][0]['action']=body['buttons'][1]['action']
        with self.assertRaises(RequestValidationError):change(self.repo,body)
        self.assertEqual(listing(self.repo)['profiles'][0]['layout_revision'],0)

    def test_concurrent_layout_saves(self):
        body=self.body(); other=Repository(self.path)
        def attempt(repo):
            try:change(repo,body);return True
            except RequestValidationError:return False
        with ThreadPoolExecutor(max_workers=2) as pool:self.assertEqual(sorted(pool.map(attempt,(self.repo,other))),[False,True])

    def test_http_private_and_bounded(self):
        server=create_server(self.repo,port=0,require_auth=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def req(method='GET',body=None,auth=True,cross=False,query=''):
            c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5);h={'Content-Type':'application/json'}
            if auth:h['Authorization']='Bearer '+server.admin_token
            if cross:h['Sec-Fetch-Site']='cross-site'
            try:
                c.request(method,'/api/hardware/remote-layouts'+query,json.dumps(body) if body is not None else None,h)
                r=c.getresponse();data=r.read();return r.status,r.getheader('Cache-Control'),json.loads(data) if r.status==200 else None
            finally:c.close()
        try:
            self.assertEqual(req(auth=False)[0],401)
            self.assertEqual(req('POST',self.body(),auth=False)[0],401)
            self.assertEqual(req('POST',self.body(),cross=True)[0],403)
            self.assertEqual(req(query='?x=1')[0],400)
            self.assertEqual(req('POST',{**self.body(),'extra':'x'*5000})[0],400)
            status,cache,data=req('POST',self.body());self.assertEqual((status,cache),(200,'no-store'));self.assertFalse(data['performs_transmission'])
        finally:server.shutdown();server.server_close();thread.join(5)
