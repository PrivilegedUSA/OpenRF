import base64
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import http.client
import threading
from openrf.storage import Repository
from openrf.server import create_server
from openrf.vehicle_diagnostics import backup, garage
from openrf.request_errors import RequestValidationError


def fixture(vehicles=None, extra=(), **fields):
    if vehicles is None:
        vehicles = [dict(id='source-1',year=2004,make='Acura',model='TSX',vin='PRIVATE',notes='PRIVATE')]
    manifest = dict(format='openautodiag-backup',version=1,vehicles=vehicles,scans=[{'origin':'simulated'}],**fields)
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('manifest.json',json.dumps(manifest))
        for name,data in extra:z.writestr(name,data)
    return base64.b64encode(output.getvalue()).decode()


class BackupTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'db';self.repo=Repository(self.path)
        self.data=fixture(extra=[('recordings/old.csv','simulated data')])

    def op(self, action='preview', **kwargs):
        return backup.operate(self.repo,dict(action=action,confirm=True,backup=self.data,**kwargs))

    def test_preview_merge_and_tombstone(self):
        p=self.op();self.assertEqual(p['ignored_scans'],1);self.assertEqual(p['ignored_entries'],1)
        self.assertFalse(p['vehicle_identity_verified']);self.assertTrue(p['historical'])
        self.assertNotIn('PRIVATE',json.dumps(p));self.assertEqual(garage.listing(self.repo)['profiles'],[])
        with self.assertRaises(RequestValidationError):self.op('import',sha256='wrong')
        self.assertEqual(self.op('import',sha256=p['sha256'])['imported'],1)
        self.repo=Repository(self.path)
        row=garage.listing(self.repo)['profiles'][0];self.assertEqual(row['notes'],'')
        self.assertEqual(self.op('import',sha256=p['sha256'])['imported'],0)
        garage.change(self.repo,dict(action='delete',confirm=True,id=row['id'],revision=row['revision']))
        self.assertEqual(self.op()['new_profiles'],0)

    def test_reject_bad_archives(self):
        for data in ['bad!',fixture(extra=[('../bad.json','x')]),fixture(extra=[('MANIFEST.JSON','x')]),
                     fixture(vehicles=[dict(id='x',year=True,make='A',model='B')]),
                     fixture(vehicles=[dict(id='x',year=2000,make='A',model='B')]*2),
                     fixture(extra=[('repair_library/invalid.exe','x')])]:
            with self.subTest(data=data[:20]), self.assertRaises(RequestValidationError):
                backup.operate(self.repo,dict(action='preview',confirm=True,backup=data))
        self.assertEqual(garage.listing(self.repo)['profiles'],[])

    def test_atomic_capacity(self):
        for _ in range(63):garage.change(self.repo,dict(action='create',confirm=True,name='Existing',year=None,make='',model='',notes=''))
        self.data=fixture(vehicles=[dict(id=f'x{i}',year=2000,make='A',model='B') for i in range(2)])
        p=self.op();self.assertEqual(p['available_slots'],1)
        with self.assertRaises(RequestValidationError):self.op('import',sha256=p['sha256'])
        self.assertEqual(len(garage.listing(self.repo)['profiles']),63)
        self.assertEqual(self.op()['new_profiles'],2)

    def test_auth_and_boundary(self):
        server=create_server(self.repo,port=0);worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        def req(auth=True,cross=False,query='',confirm=True):
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            headers={'Content-Type':'application/json'}
            if auth:headers['Authorization']='Bearer '+server.admin_token
            if cross:headers['Sec-Fetch-Site']='cross-site'
            try:
                conn.request('POST','/api/hardware/vehicle-backup'+query,json.dumps(dict(action='preview',confirm=confirm,backup=self.data)),headers)
                r=conn.getresponse();r.read();return r.status
            finally:conn.close()
        try:
            self.assertEqual(req(auth=False),401);self.assertEqual(req(cross=True),403)
            self.assertEqual(req(query='?x=1'),400);self.assertEqual(req(confirm=False),400);self.assertEqual(req(),200)
        finally:server.shutdown();server.server_close();worker.join(5)
