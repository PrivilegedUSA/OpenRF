import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest

from openrf.map_intelligence import replace, snapshot
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository

CSV = 'callsign,latitude,longitude,output_mhz,input_mhz,tone,mode,name\nTEST,38,-120,146.94,146.34,100 Hz,FM,Test fixture\n'


def body(**changes):
    return dict(csv=CSV, source='Test fixture only', source_date='2020-01-01', rights_confirmed=True, replace_confirmed=True) | changes


class ReferenceTests(unittest.TestCase):
    def test_snapshot_and_atomic_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertEqual(snapshot(folder)['state'], 'empty')
            result = replace(folder, body())
            self.assertEqual(result['freshness'], 'stale')
            self.assertTrue(result['offline_available'])
            self.assertFalse(result['live'])
            self.assertEqual(result['records'][0]['input_mhz'], 146.34)
            for change in ({'rights_confirmed': False}, {'replace_confirmed': 1}, {'source_date': '2999-01-01'},
                           {'csv': CSV.replace('38,', 'NaN,')}, {'csv': CSV.replace('-120,', '181,')},
                           {'csv': CSV+CSV.splitlines()[1]+'\n'}, {'csv': 'wrong\n1'}, {'csv': 'x'*262145}):
                with self.subTest(change=list(change)), self.assertRaises(RequestValidationError):
                    replace(folder, body(**change))
                self.assertEqual(snapshot(folder), result)
            self.assertEqual(replace(folder, body(source_date=''))['freshness'], 'unknown')
            self.assertEqual(snapshot(folder)['records'][0]['callsign'], 'TEST')

    def test_authenticated_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = create_server(Repository(Path(tmp)/'local.sqlite3'), port=0)
            worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
            def req(method, suffix='', payload=None, auth=True):
                conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
                headers = {'Authorization': 'Bearer '+server.admin_token} if auth else {}
                if payload is not None:
                    headers['Content-Type'] = 'application/json'; payload = json.dumps(payload)
                try:
                    conn.request(method, '/api/maps/intelligence/repeaters'+suffix, payload, headers)
                    response = conn.getresponse()
                    raw = response.read()
                    return response.status, json.loads(raw) if raw and response.getheader("Content-Type", "").startswith("application/json") else None
                finally:
                    conn.close()
            try:
                self.assertEqual(req('GET', auth=False)[0], 401)
                self.assertEqual(req('GET')[1]['state'], 'empty')
                self.assertEqual(req('POST', '/import', body(), False)[0], 401)
                self.assertEqual(req('POST', '/import', body(rights_confirmed=False))[0], 400)
                self.assertEqual(req('POST', '/import', body())[0], 200)
                self.assertEqual(req('GET')[1]['records'][0]['output_mhz'], 146.94)
                self.assertEqual(req('GET', '?unexpected=1')[0], 400)
                with server.map_lock:
                    self.assertEqual(req('POST', '/import', body())[0], 409)
                path = server.map_directory / 'intelligence-repeaters.json'
                path.write_text('{}')
                self.assertEqual(req('GET')[0], 503)
                self.assertEqual(path.read_text(), '{}')
            finally:
                server.shutdown(); worker.join(5); server.server_close()
