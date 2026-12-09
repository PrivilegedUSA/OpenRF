from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import http.client
import json
import struct
from threading import Thread

from openrf.radio_propagation import path_points, terrain_profile
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


class RadioPropagationTests(TestCase):
    def test_geometry(self):
        d, pts = path_points({'start':[179,0], 'end':[-179,0], 'sample_count':5})
        self.assertAlmostEqual(d, 222390.16, places=1)
        self.assertEqual(pts[0][1:], (179,0))
        self.assertEqual(pts[-1][1:], (-179,0))
        self.assertAlmostEqual(abs(pts[2][1]),180)
        self.assertAlmostEqual(pts[1][0],d/4)
        d, pts = path_points({'start':[-120,60], 'end':[-116,60], 'sample_count':3})
        self.assertGreater(pts[1][2],60)
        self.assertLess(d,500000)

    def test_bounds(self):
        valid={'start':[0,0],'end':[1,0],'sample_count':3}
        for changes in ({'start':[True,0]}, {'start':[0,float('nan')]}, {'start':[10**400,0]}, {'end':[0,0]}, {'end':[10,0]}, {'start':[0,90]}, {'start':[180,0]}, {'sample_count':True}, {'sample_count':501.0}, {'sample_count':502}, {'sample_count':1}, {'online':True}):
            with self.subTest(changes=changes), self.assertRaises(RequestValidationError):
                path_points({**valid,**changes})

    def test_real_hgt_and_missing(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'N38W121.hgt').write_bytes(struct.pack('>h',234)*(1201*1201))
            d,p=path_points({'start':[-120.8,38.5],'end':[-120.2,38.5],'sample_count':5})
            r=terrain_profile(folder,d,p)
            self.assertEqual(r['status'],'complete_samples')
            self.assertEqual(r['available_points'],5)
            self.assertEqual(r['min_elevation_m'],234)
            self.assertEqual(r['max_elevation_m'],234)
            for key in ('source_verified','online','saved','rf_measured','line_of_sight_evaluated'):
                self.assertFalse(r[key])
            d,p=path_points({'start':[-120.8,38.5],'end':[-119.8,38.5],'sample_count':5})
            r=terrain_profile(folder,d,p)
            self.assertEqual(r['status'],'partial')
            self.assertIsNone(r['samples'][-1]['elevation_m'])
            self.assertEqual(terrain_profile(folder/'missing',d,p)['status'],'unavailable')
            self.assertEqual(len(list(folder.iterdir())),1)

    def test_authenticated_route(self):
        with TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'local.sqlite3'),port=0,require_auth=True)
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            body={'start':[0.1,0.1],'end':[0.2,0.2],'sample_count':3}
            def req(payload=body,auth=True,origin=None):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                try:
                    headers={'Content-Type':'application/json'}
                    if auth:headers['Authorization']='Bearer '+server.admin_token
                    if origin:headers['Origin']=origin
                    conn.request('POST','/api/field-toolkit/radio-terrain-profile',json.dumps(payload),headers)
                    r=conn.getresponse(); raw=r.read()
                    return r.status, json.loads(raw) if r.getheader('Content-Type','').startswith('application/json') else raw
                finally:conn.close()
            try:
                with patch('openrf.radio_propagation.sample_point',return_value=321) as sample:
                    self.assertEqual(req(auth=False)[0],401)
                    self.assertEqual(req(origin='https://evil.example')[0],403)
                    self.assertEqual(req({'start':[0,0]})[0],400)
                    with server.terrain_lock:self.assertEqual(req()[0],409)
                    sample.assert_not_called()
                    status,r=req();self.assertEqual(status,200);self.assertEqual(r['available_points'],3)
                    self.assertEqual(sample.call_count,3)
            finally:server.shutdown();server.server_close();thread.join(5)
