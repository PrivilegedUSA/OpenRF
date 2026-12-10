import http.client
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from openrf.remote_profiles import LIMIT, change, listing, TEMPLATES
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


def create(name='TV', key='ir_remote'):
    return dict(action='create', confirm=True, name=name, driver_key=key, notes='Living room')


def identity(row):
    return {k: row[k] for k in ('id', 'revision')}


class RemoteProfilesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'db'; self.repo = Repository(self.path)

    def test_persistence_and_revision(self):
        row = change(self.repo, create())['profiles'][0]
        self.assertEqual(row['state'], 'unpaired_plan'); self.assertFalse(row['control_authorized'])
        other = Repository(self.path)
        self.assertEqual(listing(other)['profiles'], [row])
        update = {**create('Radio'), **identity(row), 'action': 'update'}
        revised = change(other, update)['profiles'][0]
        self.assertEqual(revised['revision'], 2); self.assertEqual(revised['name'], 'Radio')
        with self.assertRaises(RequestValidationError): change(self.repo, update)
        with self.assertRaises(RequestValidationError): change(self.repo, dict(action='delete', confirm=True, **identity(row)))
        self.assertEqual(change(self.repo, dict(action='delete', confirm=True, **identity(revised)))['profiles'], [])
        self.assertGreater(change(other, create())['profiles'][0]['id'], row['id'])

    def test_strict_fields_no_execution(self):
        for bad in (None, {}, {**create(), 'confirm':1}, create(' '), create('a'*81), create('a\x00'), create('x','os'), create('x',[]), {**create(), 'notes':'x'*241}, {**create(),'address':'127.0.0.1'}, {**create(),'code':'123'}, {**create(),'state':'paired'}, {**create(),'action':'send'}, {**create(),'action':[]}, dict(action='delete',confirm=True,id=True,revision=1)):
            with self.subTest(bad=bad), self.assertRaises(RequestValidationError): change(self.repo,bad)
        self.assertEqual(listing(self.repo)['profiles'], [])
        for key in TEMPLATES:
            row=change(self.repo,create(key,key))['profiles'][0]
            self.assertEqual(row['planned_actions'],list(TEMPLATES[key]))
            self.assertFalse(row['hardware_verified'])
        self.assertFalse(listing(self.repo)['performs_transmission'])

    def test_capacity_and_migration(self):
        with self.repo._connect() as db:
            db.execute('DROP TABLE remote_profiles')
            db.execute('CREATE TABLE legacy_marker(value TEXT)');db.execute("INSERT INTO legacy_marker VALUES ('keep')")
        other=Repository(self.path)
        with other._connect() as db:self.assertEqual(db.execute('SELECT value FROM legacy_marker').fetchone()[0],'keep')
        for n in range(LIMIT-1):change(other,create(str(n)))
        def attempt(repo):
            try:change(repo,create('last'));return True
            except RequestValidationError:return False
        with ThreadPoolExecutor(max_workers=2) as pool:self.assertEqual(sorted(pool.map(attempt,(self.repo,other))),[False,True])
        rows=listing(other)['profiles'];self.assertEqual(len(rows),LIMIT);self.assertEqual(rows[-1]['name'],'0')

    def test_private_http(self):
        server=create_server(self.repo,port=0,require_auth=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def req(method='GET',body=None,auth=True,cross=False,query=''):
            c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5); h={'Content-Type':'application/json'}
            if auth:h['Authorization']='Bearer '+server.admin_token
            if cross:h['Sec-Fetch-Site']='cross-site'
            try:
                c.request(method,'/api/hardware/remote-profiles'+query,json.dumps(body) if body is not None else None,h)
                r=c.getresponse();raw=r.read();return r.status,r.getheader('Cache-Control'),json.loads(raw) if r.status==200 else None
            finally:c.close()
        try:
            self.assertEqual(req(auth=False)[0],401)
            self.assertEqual(req('POST',create(),auth=False)[0],401)
            self.assertEqual(req('POST',create(),cross=True)[0],403)
            self.assertEqual(req(query='?send=1')[0],400)
            self.assertEqual(req('POST',{'action':'send','confirm':True})[0],400)
            self.assertEqual(req('POST',{**create(),'notes':'x'*5000})[0],400)
            status,cache,report=req('POST',create());self.assertEqual((status,cache),(200,'no-store'));self.assertFalse(report['control_authorized'])
            self.assertEqual(req()[2]['profiles'][0]['name'],'TV')
        finally:server.shutdown();server.server_close();thread.join(5)
