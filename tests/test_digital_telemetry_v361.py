"""Historical decoder normalization, privacy boundary and private HTTP preview."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from openrf.digital_telemetry import preview
from openrf.request_errors import RequestValidationError
from openrf.satellite import readiness_report
from openrf.server import create_server
from openrf.storage import Repository


def body(text):
    return {'text': text, 'authorized': True}


class DigitalTelemetryTests(unittest.TestCase):
    def test_units_and_minimization(self):
        report = preview(body('\n'.join([
            '{"model":"Test-TH","temperature_C":20.5,"humidity":83,"id":42,"time":"unknown","lat":1,"raw":"secret"}',
            '{"model":"Test-TH","temperature_F":32}', '',
            '{"model":"Test-H","humidity":0}'])))
        self.assertEqual(report['readings'], [
            {'line':1,'model':'Test-TH','temperature_c':20.5,'relative_humidity_pct':83.0},
            {'line':2,'model':'Test-TH','temperature_c':0.0,'relative_humidity_pct':None},
            {'line':4,'model':'Test-H','temperature_c':None,'relative_humidity_pct':0.0}])
        self.assertEqual(report['rejected'], [])
        for key in ('live','rf_verified','persisted','performs_transmission'):
            self.assertIs(report[key], False)
        self.assertNotIn('secret', json.dumps(report))

    def test_bad_records_and_boundaries(self):
        invalid = ['[]','{}','{"model":"X","temperature_C":true}',
                   '{"model":"X","humidity":101}', '{"model":"X","humidity":-1}',
                   '{"model":"X","temperature_C":NaN}', '{"model":"X","temperature_C":1e999}',
                   '{"model":"X","temperature_C":0,"temperature_C":1}',
                   '{"model":"X","temperature_C":0,"temperature_F":32}',
                   '{"model":"<script>","humidity":0}', '{"model":"X","temperature_F":303}',
                   '{"model":"X","humidity":"20"}', '{"model":"X","temperature_C":-101}',
                   '['*500+']'*500, '{"model":"X","humidity":5,"raw":"'+'x'*1024+'"}']
        for line in invalid:
            with self.subTest(line=line[:100]):
                result=preview(body(line+'\n{"model":"X","humidity":100,"temperature_F":302}'))
                self.assertEqual(result['rejected'][0]['line'],1)
                self.assertEqual(result['readings'][0]['temperature_c'],150)
                self.assertEqual(result['readings'][0]['relative_humidity_pct'],100)

    def test_request_limits(self):
        for request in (None, {}, {'text':'{}','authorized':1}, {'text':'{}','authorized':False},
                        {**body('{}'),'path':'/tmp/data'}, body(' '), body('x'*4097),
                        body('{}\n'*21), body('é'), body('\x00')):
            with self.subTest(request=str(request)[:80]), self.assertRaises(RequestValidationError):
                preview(request)

    def test_readiness_lookup_only(self):
        with tempfile.TemporaryDirectory() as root, patch('openrf.satellite.which',return_value='/usr/bin/rtl_433') as lookup:
            report=readiness_report(Path(root))
        lookup.assert_called_once_with('rtl_433')
        self.assertTrue(report['rtl_433_on_path'])
        self.assertFalse(report['performs_transmission'])
        self.assertNotIn('/usr/bin',json.dumps(report))

    def test_http_preview_boundary(self):
        with tempfile.TemporaryDirectory() as root:
            server=create_server(Repository(Path(root)/'db'),port=0,require_auth=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def req(auth=True,cross=False,query='',payload=None):
                c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Content-Type':'application/json'}
                if auth: headers['Authorization']='Bearer '+server.admin_token
                if cross: headers['Sec-Fetch-Site']='cross-site'
                try:
                    c.request('POST','/api/satellite/digital-preview'+query,json.dumps(payload if payload is not None else body('{"model":"Test","humidity":25}')),headers)
                    r=c.getresponse();raw=r.read();return r.status,r.getheader('Cache-Control'),json.loads(raw) if r.status==200 else None
                finally:c.close()
            try:
                with patch('openrf.digital_telemetry.preview',wraps=preview) as adapter:
                    self.assertEqual(req(False)[0],401);self.assertEqual(req(cross=True)[0],403);self.assertEqual(req(query='?x=1')[0],400)
                    adapter.assert_not_called()
                    self.assertEqual(req(payload={'text':'{}','authorized':False})[0],400)
                    status,cache,result=req();self.assertEqual((status,cache),(200,'no-store'));self.assertEqual(result['readings'][0]['relative_humidity_pct'],25)
                    self.assertFalse(result['persisted'])
            finally:server.shutdown();server.server_close();thread.join(5)
