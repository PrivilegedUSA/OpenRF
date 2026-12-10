"""Offline prediction contract, fail-closed paths, and optional real SGP4 reference."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from openrf.request_errors import RequestValidationError
from openrf.satellite_orbit import available, predict, validate_tle, OrbitUnavailable
from openrf.server import create_server
from openrf.storage import Repository

# Historical reference from https://pypi.org/project/sgp4/ (not live data).
L1 = '1 25544U 98067A   19343.69339541  .00001764  00000-0  38792-4 0  9991'
L2 = '2 25544  51.6439 211.2001 0007417  17.6667  85.6398 15.50103472202482'
BODY = dict(line1=L1,line2=L2,at_utc='2019-12-09T20:42:00Z',source='Historical SGP4 documentation fixture')


def checksum(line):
    return line[:-1] + str(sum(int(c) if c.isdigit() else int(c=='-') for c in line[:-1])%10)


class OrbitTests(unittest.TestCase):
    def test_epoch_and_input(self):
        self.assertEqual(validate_tle(L1,L2).date().isoformat(),'2019-12-09')
        for changes in ({'line1':L1[:-1]+'2'}, {'line2':checksum(L2[:2]+'25545'+L2[7:])},
                        {'line1':checksum(L1[:20]+'999'+L1[23:])}, {'line2':L2+' '},
                        {'line2':None}, {'source':'\n'}, {'source':[]}, {'at_utc':'2019-12-30T00:00:00Z'},
                        {'at_utc':'2019-12-09T20:42:00'}, {'at_utc':'2019-02-30T00:00:00Z'}, {'extra':True}):
            with self.subTest(changes=changes), patch('openrf.satellite_orbit._engine') as engine:
                with self.assertRaises(RequestValidationError): predict({**BODY,**changes})
                engine.assert_not_called()

    def test_missing_engine(self):
        with patch('openrf.satellite_orbit._engine',side_effect=OrbitUnavailable('missing')):
            self.assertFalse(available())
            with self.assertRaises(OrbitUnavailable): predict(BODY)

    def test_adapter_and_model_labels(self):
        satrec,jday,strict = Mock(),Mock(return_value=(2458826.5,.8625)),Mock()
        satrec.twoline2rv.return_value.sgp4.return_value=(0,(-6088.92,-936.13,-2866.44),(1,2,3))
        with patch('openrf.satellite_orbit._engine',return_value=(satrec,jday,strict,'gravity')):
            report=predict(BODY)
            strict.assert_called_once_with(L1,L2,'gravity')
            jday.assert_called_once_with(2019,12,9,20,42,0)
            self.assertEqual(report['frame'],'TEME'); self.assertFalse(report['live']); self.assertFalse(report['accuracy_verified'])
            self.assertEqual(report['catalog_id'],'25544')
            self.assertTrue(-90<=report['approximate_geocentric_latitude_deg']<=90)
            self.assertTrue(-180<=report['approximate_longitude_deg']<180)
            for result in ((6,(1,2,3),(1,2,3)),(0,(float('nan'),2,3),(1,2,3)),(0,(1,2,3),(1,2,3))):
                satrec.twoline2rv.return_value.sgp4.return_value=result
                with self.assertRaises(RequestValidationError): predict(BODY)

    def test_http_auth_and_missing_dependency(self):
        with tempfile.TemporaryDirectory() as root:
            server=create_server(Repository(Path(root)/'db'),port=0,require_auth=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def request(auth=True, path='/api/satellite/predict', body=BODY, cross=False):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Content-Type':'application/json'}
                if auth: headers['Authorization']='Bearer '+server.admin_token
                if cross: headers['Sec-Fetch-Site']='cross-site'
                try:
                    conn.request('POST',path,json.dumps(body),headers)
                    res=conn.getresponse();return res.status,res.getheader('Cache-Control'),res.read()
                finally: conn.close()
            try:
                with patch('openrf.satellite_orbit._engine',side_effect=OrbitUnavailable('optional engine unavailable')) as engine:
                    self.assertEqual(request(False)[0],401)
                    self.assertEqual(request(cross=True)[0],403)
                    self.assertEqual(request(path='/api/satellite/predict?x=1')[0],400)
                    self.assertEqual(request(body=[])[0],400)
                    engine.assert_not_called()
                    self.assertEqual(request()[:2],(503,'no-store'))
            finally: server.shutdown();server.server_close();thread.join(5)

    @unittest.skipUnless(available(),'optional sgp4 package not installed')
    def test_real_historical_reference(self):
        report=predict(BODY)
        for actual, expected in zip(report['position_km'],(-6088.92,-936.13,-2866.44)):
            self.assertAlmostEqual(actual,expected,delta=.03)
