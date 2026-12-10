from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from threading import Thread
import http.client
import json
import struct

from openrf.radio_propagation import coverage_request, coverage_report
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository
from test_radio_propagation_v334 import MODEL, BUDGET

BODY = {'start': [-120.5, 38.5], 'end': [-120.4, 38.5], 'sample_count': 21,
        'line_of_sight': {**MODEL, 'start_height_m': 2, 'end_height_m': 2}, 'coverage': True}


class CoverageTests(TestCase):
    def test_geometry_and_bound(self):
        center, radius, model, paths = coverage_request(BODY)
        self.assertEqual(center, (-120.5, 38.5))
        self.assertEqual(model, BODY['line_of_sight'])
        self.assertEqual(len(paths), 36)
        self.assertEqual(len({p[-1][-1][1:] for p in paths}), 36)
        for ring, bearing, d, pts in paths:
            self.assertAlmostEqual(d, radius*ring/3, places=5)
            self.assertEqual(len(pts), 21)
            self.assertEqual(pts[0][1:], center)
            if bearing == 0:
                self.assertGreater(pts[-1][2], center[1])
            if bearing == 180:
                self.assertLess(pts[-1][2], center[1])
        self.assertEqual(sum(len(p[-1]) for p in coverage_request({**BODY,'sample_count':101})[-1]), 3636)

    def test_invalid_request(self):
        for changes in ({'coverage':False}, {'coverage':1}, {'coverage':None}, {'sample_count':102},
                        {'sample_count':2}, {'end':[-120.4999,38.5]}, {'end':[-119,38.5]},
                        {'line_of_sight':None}, {'online':True}, {'line_of_sight':{k:v for k,v in MODEL.items() if k!='link_budget'}}):
            with self.subTest(changes=changes), self.assertRaises(RequestValidationError):
                coverage_request({**BODY, **changes})

    def test_real_hgt_and_classification(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'N38W121.hgt').write_bytes(struct.pack('>h',100)*(1201*1201))
            r=coverage_report(folder,*coverage_request(BODY))
            self.assertEqual(r['counts']['at_or_above_sensitivity'],36)
            self.assertEqual(r['counts']['unknown'],0)
            self.assertEqual(r['kind'],'modeled_coverage_samples')
            for key in ('rf_measured','online','saved','source_verified'):
                self.assertFalse(r[key])
            low={**BODY,'line_of_sight':{**BODY['line_of_sight'],'link_budget':{**BUDGET,'tx_power_dbm':-100}}}
            r=coverage_report(folder,*coverage_request(low))
            self.assertEqual(r['counts']['below_sensitivity'],36)
            self.assertTrue(all(p['margin_db']<0 for p in r['points']))
            self.assertEqual(len(list(folder.iterdir())),1)

    def test_missing_and_screened_never_pass(self):
        with patch('openrf.radio_propagation.sample_point',return_value=None):
            r=coverage_report(Path('/unused'),*coverage_request(BODY))
        self.assertEqual(r['counts']['unknown'],36)
        self.assertTrue(all(p['margin_db'] is None and p['received_dbm'] is None and p['edge_status']=='unknown_terrain' for p in r['points']))
        with patch('openrf.radio_propagation.sample_point',return_value=100):
            r=coverage_report(Path('/unused'),*coverage_request({**BODY,'line_of_sight':{**MODEL,'fresnel':{'frequency_mhz':0.1}}}))
        self.assertEqual(r['counts']['unknown'],36)
        self.assertTrue(all(p['edge_status']=='outside_approximation' for p in r['points']))

    def test_http_authentication_and_lock(self):
        with TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'local.sqlite3'),port=0,require_auth=True)
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            def req(payload=BODY,auth=True,origin=None):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                try:
                    headers={'Content-Type':'application/json'}
                    if auth:headers['Authorization']='Bearer '+server.admin_token
                    if origin:headers['Origin']=origin
                    conn.request('POST','/api/field-toolkit/radio-terrain-profile',json.dumps(payload),headers)
                    r=conn.getresponse();raw=r.read()
                    return r.status,json.loads(raw) if r.getheader('Content-Type','').startswith('application/json') else raw
                finally:conn.close()
            try:
                with patch('openrf.radio_propagation.sample_point',return_value=100) as sample:
                    self.assertEqual(req(auth=False)[0],401)
                    self.assertEqual(req(origin='https://evil.example')[0],403)
                    self.assertEqual(req({**BODY,'sample_count':102})[0],400)
                    with server.terrain_lock:self.assertEqual(req()[0],409)
                    sample.assert_not_called()
                    status,r=req();self.assertEqual(status,200)
                    self.assertEqual(len(r['points']),36)
                    self.assertEqual(sample.call_count,756)
            finally:server.shutdown();server.server_close();thread.join(5)
