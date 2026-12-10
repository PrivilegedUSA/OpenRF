"""Local identity is opt-in, stable and not proof of trust."""
import http.client
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import threading
import unittest
from uuid import UUID

from openrf.device_profile import change, listing
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


def body(**overrides):
    return dict(action='create', confirmed=True, name='Field unit 1', role='field') | overrides


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'db'
        self.repo = Repository(self.path)

    def test_opt_in_persistence_and_edit(self):
        self.assertIsNone(listing(self.repo)['profile'])
        with self.assertRaises(RequestValidationError): change(self.repo, body(action='edit'))
        report = change(self.repo, body())
        profile = report['profile']
        self.assertEqual(UUID(profile['installation_id']).version, 4)
        for key in ('identity_verified','hardware_verified','discovery_enabled','sharing_enabled','paired'):
            self.assertIs(report[key],False)
        self.assertTrue(report['local_only'])
        self.assertEqual(listing(Repository(self.path)),report)
        with self.assertRaises(RequestValidationError): change(self.repo,body())
        updated=change(self.repo,body(action='edit',name='Base unit',role='base'))['profile']
        self.assertEqual(updated['installation_id'],profile['installation_id'])
        self.assertEqual(updated['created_utc'],profile['created_utc'])
        self.assertEqual(updated['name'],'Base unit')
        self.assertEqual(updated['role'],'base')
        second=change(Repository(self.path.with_name('other')),body())['profile']
        self.assertNotEqual(second['installation_id'],profile['installation_id'])

    def test_invalid_and_forged_fields(self):
        for bad in (None,{},body(confirmed=1),body(confirmed=False),body(name='x'*49),body(name=' x'),body(name='---'),body(name='x\n'),body(name='a\u202eb'),body(name='<b>'),body(role=[]),body(role='pocket'),body(paired=True),body(installation_id='fake'),body(action='delete')):
            with self.subTest(bad=bad), self.assertRaises(RequestValidationError): change(self.repo,bad)
        self.assertIsNone(listing(self.repo)['profile'])

    def test_concurrent_creation_and_additive_migration(self):
        with self.repo._connect() as db:
            db.execute('DROP TABLE ecosystem_profile')
            db.execute("INSERT INTO sessions(name,started_at,status) VALUES('keep','2026-01-01','COMPLETED')")
        other=Repository(self.path)
        with other._connect() as db:
            self.assertEqual(db.execute('SELECT name FROM sessions').fetchone()[0],'keep')
        def create(repo):
            try: return change(repo,body())['profile']['installation_id']
            except RequestValidationError: return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(create,[self.repo,other]))
        self.assertEqual(sum(r is not None for r in results),1)
        self.assertIn(listing(self.repo)['profile']['installation_id'],results)

    def test_private_http(self):
        server=create_server(self.repo,port=0,require_auth=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def req(method, payload=None, auth=True, cross=False, query=''):
            headers={'Content-Type':'application/json'}
            if auth: headers['Authorization']='Bearer '+server.admin_token
            if cross: headers['Sec-Fetch-Site']='cross-site'
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                conn.request(method,'/api/device/profile'+query,json.dumps(payload) if payload is not None else None,headers)
                resp=conn.getresponse();raw=resp.read()
                return resp.status,resp.getheader('Cache-Control'),json.loads(raw) if resp.status==200 else None
            finally: conn.close()
        try:
            self.assertEqual(req('GET',auth=False)[0],401)
            self.assertEqual(req('POST',body(),auth=False)[0],401)
            self.assertEqual(req('POST',body(),cross=True)[0],403)
            self.assertEqual(req('POST',body(),query='?pair=1')[0],400)
            self.assertIsNone(req('GET')[2]['profile'])
            code,cache,result=req('POST',body())
            self.assertEqual(code,200);self.assertIn('no-store',cache)
            self.assertEqual(req('GET')[2],result)
            self.assertEqual(req('POST',body(action='edit',paired=True))[0],400)
            self.assertEqual(req('GET')[2],result)
        finally: server.shutdown();thread.join(5);server.server_close()
