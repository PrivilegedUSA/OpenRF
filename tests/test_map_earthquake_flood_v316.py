"""Regional event/area snapshot validation and authenticated routes."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest

from openrf.map_hazards import replace, snapshot
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


def feature(kind, coordinates, **properties):
    return {'type': 'Feature', 'geometry': {'type': kind, 'coordinates': coordinates},
            'properties': {'name': 'Synthetic fixture only', **properties}}


def quake(**props):
    return feature('Point', [-120, 38], **props)


def flood(**props):
    return feature('Polygon', [[[-120, 38], [-119, 38], [-119, 39], [-120, 38]]], **props)


def body(*features, **overrides):
    return {'geojson': json.dumps({'type': 'FeatureCollection', 'features': list(features)}),
            'source': 'Synthetic fixture only', 'source_timestamp': '2020-01-01T00:00:00Z',
            'rights_confirmed': True, 'replace_confirmed': True, **overrides}


class EarthquakeFloodTests(unittest.TestCase):
    def test_round_trip_and_independent_layers(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for layer in ('earthquakes', 'floods'):
                self.assertEqual(snapshot(folder, layer)['state'], 'empty')
            a = replace(folder, 'earthquakes', body(quake(magnitude=0, depth_km=-1, event_timestamp='2019-12-31T16:00:00-08:00'), quake()))
            props = a['collection']['features'][0]['properties']
            self.assertEqual((props['magnitude'], props['depth_km'], props['event_timestamp']), (0, -1, '2020-01-01T00:00:00+00:00'))
            self.assertIsNone(a['collection']['features'][1]['properties']['event_timestamp'])
            b = replace(folder, 'floods', body(flood(category='hazard_area'), flood(category='inundation_extent'), source_timestamp=''))
            self.assertEqual(b['freshness'], 'unknown')
            self.assertEqual(a['freshness'], 'stale')
            self.assertFalse(b['live'])
            self.assertEqual(snapshot(folder, 'earthquakes')['collection'], a['collection'])
            self.assertEqual([f['properties']['category'] for f in b['collection']['features']], ['hazard_area', 'inundation_extent'])
            self.assertEqual(snapshot(folder, 'wildfires')['state'], 'empty')
            self.assertEqual(snapshot(folder, 'evacuation')['state'], 'empty')

    def test_invalid_replacement_preserves_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            replace(folder, 'earthquakes', body(quake()))
            replace(folder, 'floods', body(flood(category='hazard_area')))
            invalid = {'earthquakes': [flood(), quake(magnitude=True), quake(magnitude='5'), quake(magnitude=float('nan')), quake(depth_km=1001), quake(event_timestamp='2020-01-01'), quake(event_timestamp=False), quake(event_timestamp='2999-01-01T00:00:00Z'), feature('Point',[0,0,3])],
                       'floods': [quake(), flood(), flood(category='unknown'), flood(category=[])]}
            for layer, features in invalid.items():
                path = folder / ('intelligence-' + layer + '.json')
                original = path.read_bytes()
                for f in features:
                    with self.subTest(layer=layer, feature=f), self.assertRaises(RequestValidationError):
                        replace(folder, layer, body(f))
                    self.assertEqual(path.read_bytes(), original)
                with self.assertRaises(RequestValidationError):
                    replace(folder, layer, body(replace_confirmed=False))
                self.assertEqual(path.read_bytes(), original)

    def test_private_http_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = create_server(Repository(Path(tmp) / 'local.sqlite3'), port=0)
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            def req(layer, method='GET', suffix='', payload=None, auth=True):
                conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
                headers = {'Authorization': 'Bearer ' + server.admin_token} if auth else {}
                if payload is not None:
                    headers['Content-Type'] = 'application/json'
                    payload = json.dumps(payload)
                try:
                    conn.request(method, '/api/maps/intelligence/' + layer + suffix, payload, headers)
                    res = conn.getresponse()
                    raw = res.read()
                    return res.status, json.loads(raw) if res.getheader('Content-Type', '').startswith('application/json') else None
                finally:
                    conn.close()
            try:
                for layer, f in [('earthquakes', quake()), ('floods', flood(category='hazard_area'))]:
                    self.assertEqual(req(layer, auth=False)[0], 401)
                    self.assertEqual(req(layer, 'POST', '/import', body(f), False)[0], 401)
                    self.assertEqual(req(layer)[1]['state'], 'empty')
                    self.assertEqual(req(layer, 'POST', '/import', body(f))[0], 200)
                    self.assertEqual(req(layer)[1]['state'], 'cached')
                    self.assertEqual(req(layer, suffix='?bad=1')[0], 400)
                    with server.map_lock:
                        self.assertEqual(req(layer, 'POST', '/import', body(f))[0], 409)
                    (server.map_directory / ('intelligence-' + layer + '.json')).write_text('{}')
                    self.assertEqual(req(layer)[0], 503)
            finally:
                server.shutdown()
                worker.join(5)
                server.server_close()
