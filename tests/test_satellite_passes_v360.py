"""Geometry, sampled windows, access boundary and optional engine integration."""
import http.client
import json
import math
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from openrf.satellite_passes import look_angles, predict_passes, _SLOT
from openrf.satellite_orbit import available, OrbitUnavailable
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository
from test_satellite_orbit_v359 import BODY

PASS = {**BODY,'latitude_deg':0,'longitude_deg':0,'altitude_m':0,'hours':1,'minimum_elevation_deg':10}


class PassTests(unittest.TestCase):
    def test_geometry_cardinal_and_rotation(self):
        for pos,gmst,lat,lon,el,az in [((6878.137,0,0),0,0,0,90,None),((6378.137,500,0),0,0,0,0,90),((6378.137,0,500),0,0,0,0,0),((0,6878.137,0),math.pi/2,0,0,90,None),((0,6878.137,0),0,0,90,90,None),((6378.137,-500,0),0,0,0,0,270)]:
            e,a,r=look_angles(pos,gmst,lat,lon,0)
            self.assertAlmostEqual(e,el); self.assertAlmostEqual(r,500)
            if az is None: self.assertIsNone(a)
            else: self.assertAlmostEqual(a,az)
        e,a,r=look_angles((0,0,6856.752314245),0,90,0,0)
        self.assertAlmostEqual(e,90); self.assertIsNone(a); self.assertAlmostEqual(r,500)
        self.assertAlmostEqual(look_angles((6878.137,0,0),0,0,0,1000)[2],499)

    def test_validation_and_slot(self):
        for change in ({'hours':True},{'hours':25},{'latitude_deg':91},{'longitude_deg':float('nan')},{'altitude_m':[]},{'minimum_elevation_deg':-1},{'extra':0}):
            with self.subTest(change=change), patch('openrf.satellite_passes._prepare') as engine:
                with self.assertRaises(RequestValidationError): predict_passes({**PASS,**change})
                engine.assert_not_called()
        with patch('openrf.satellite_orbit._engine',side_effect=OrbitUnavailable('missing')):
            with self.assertRaises(OrbitUnavailable): predict_passes(PASS)
        self.assertTrue(_SLOT.acquire(False))
        try:
            with self.assertRaises(OrbitUnavailable): predict_passes(PASS)
        finally: _SLOT.release()

    def test_windows_and_failure(self):
        engine,jday,strict=Mock(),Mock(return_value=(2458826.5,.8625)),Mock()
        engine.twoline2rv.return_value.sgp4.return_value=(0,(7000,0,0),(0,1,0))
        vals=[12,20,10]+[0]*115+[11,10,30]
        with patch('openrf.satellite_orbit._engine',return_value=(engine,jday,strict,None)), patch('openrf.satellite_passes.look_angles',side_effect=[(v,90,500) for v in vals]):
            report=predict_passes(PASS)
            self.assertEqual(report['sample_count'],121); self.assertEqual(len(report['passes']),2)
            first,last=report['passes']; self.assertTrue(first['starts_at_window_boundary']); self.assertFalse(first['ends_at_window_boundary']); self.assertTrue(last['ends_at_window_boundary'])
            self.assertEqual(first['peak_sample']['at_utc'],'2019-12-09T20:42:30Z'); self.assertEqual(first['last_sample']['elevation_deg'],10)
            self.assertFalse(report['live']); self.assertFalse(report['alerts_armed']); self.assertFalse(report['accuracy_verified'])
            strict.assert_called_once(); self.assertEqual(jday.call_count,121)
            with self.assertRaises(RequestValidationError): predict_passes({**PASS,'at_utc':'2019-12-16T15:00:00Z','hours':24})
        with patch('openrf.satellite_orbit._engine',return_value=(engine,jday,strict,None)), patch('openrf.satellite_passes.look_angles',return_value=(0,90,500)):
            self.assertEqual(predict_passes(PASS)['passes'],[])
            engine.twoline2rv.return_value.sgp4.return_value=(6,(0,0,0),(0,0,0))
            with self.assertRaises(RequestValidationError): predict_passes(PASS)
        self.assertTrue(_SLOT.acquire(False)); _SLOT.release()

    def test_http_boundary(self):
        with tempfile.TemporaryDirectory() as root:
            server=create_server(Repository(Path(root)/'db'),port=0,require_auth=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def req(auth=True,path='/api/satellite/passes',cross=False):
                c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Content-Type':'application/json'}
                if auth: headers['Authorization']='Bearer '+server.admin_token
                if cross: headers['Sec-Fetch-Site']='cross-site'
                try:
                    c.request('POST',path,json.dumps(PASS),headers); r=c.getresponse();r.read();return r.status,r.getheader('Cache-Control')
                finally: c.close()
            try:
                with patch('openrf.satellite_passes._prepare',side_effect=OrbitUnavailable('missing')) as prepare:
                    self.assertEqual(req(False)[0],401);self.assertEqual(req(cross=True)[0],403);self.assertEqual(req(path='/api/satellite/passes?q=x')[0],400);prepare.assert_not_called()
                    self.assertEqual(req(),(503,'no-store'))
            finally: server.shutdown();server.server_close();thread.join(5)

    @unittest.skipUnless(available(),'optional sgp4 package not installed')
    def test_real_historical_schedule(self):
        # Historical integration check, not an independent pass timing reference.
        report=predict_passes({**PASS,'hours':24,'minimum_elevation_deg':0})
        self.assertGreater(len(report['passes']),0)
        for p in report['passes']:
            self.assertLessEqual(p['first_sample']['at_utc'],p['peak_sample']['at_utc']);self.assertLessEqual(p['peak_sample']['at_utc'],p['last_sample']['at_utc'])
            self.assertTrue(0<=p['peak_sample']['elevation_deg']<=90)
