from http.client import HTTPConnection
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from openrf.server import create_server
from openrf.storage import Repository


class FieldContextTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.server = create_server(Repository(Path(self.tmp.name) / 'test.sqlite3'), port=0, require_auth=True)
        self.worker = Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.worker.join(timeout=5)

    def request(self, method, path, body=None, *, authenticated=True, headers=None):
        conn = HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        try:
            h = {'Content-Type': 'application/json'}
            if authenticated:
                h['Authorization'] = 'Bearer ' + self.server.admin_token
            h.update(headers or {})
            conn.request(method, path, body=None if body is None else json.dumps(body), headers=h)
            res = conn.getresponse()
            raw = res.read()
            return res.status, json.loads(raw) if res.getheader("Content-Type", "").startswith("application/json") else raw
        finally:
            conn.close()

    def test_gps_requires_authentication_and_explicit_consent(self):
        path = '/api/navigation/gnss'
        consent = {'X-OpenRF-GNSS-Consent': 'field-toolkit'}
        with patch('openrf.gnss.read_local_gpsd', return_value={'status': 'unavailable'}) as probe:
            self.assertEqual(self.request('GET', path, authenticated=False, headers=consent)[0], 401)
            self.assertEqual(self.request('GET', path)[0], 403)
            self.assertEqual(self.request('GET', path, headers={**consent, 'Origin': 'https://evil.example'})[0], 403)
            self.assertEqual(self.request('GET', path + '?foo=bar', headers=consent)[0], 400)
            probe.assert_not_called()
            self.assertEqual(self.request('GET', path, headers=consent), (200, {'status': 'unavailable'}))
            probe.assert_called_once_with()

    def test_local_terrain_sample_and_missing_coverage(self):
        path = '/api/field-toolkit/terrain'
        folder = self.server.terrain_directory
        folder.mkdir(parents=True, exist_ok=True)
        # Synthetic test fixture, not a real terrain observation.
        (folder / 'N38W121.hgt').write_bytes(struct.pack('>h', 234) * (1201 * 1201))
        body = {'latitude': 38.5, 'longitude': -120.5}
        with patch('openrf.route_elevation.fetch_height', side_effect=AssertionError('network not allowed')) as online:
            status, data = self.request('POST', path, body)
            self.assertEqual(status, 200)
            self.assertEqual(data['status'], 'local_terrain')
            self.assertEqual(data['elevation_m'], 234)
            self.assertEqual(data['tile'], 'N38W121')
            self.assertFalse(data['source_verified'])
            self.assertFalse(data['saved'])
            self.assertFalse(data['online'])
            status, data = self.request('POST', path, {'latitude': 40, 'longitude': -120.5})
            self.assertEqual(status, 200)
            self.assertEqual(data['status'], 'unavailable')
            self.assertIsNone(data['elevation_m'])
            online.assert_not_called()

    def test_terrain_validation_auth_and_lock(self):
        path = '/api/field-toolkit/terrain'
        body = {'latitude': 38.5, 'longitude': -120.5}
        self.assertEqual(self.request('POST', path, body, authenticated=False)[0], 401)
        self.assertEqual(self.request('POST', path, body, headers={'Origin': 'https://evil.example'})[0], 403)
        with patch('openrf.terrain_hgt.sample_point') as sample:
            for invalid in ({}, {**body, 'allow_online': True}, {**body, 'latitude': True}, {**body, 'longitude': 181}, {**body, 'latitude': 10**100}, {**body, 'latitude': '38'}):
                self.assertEqual(self.request('POST', path, invalid)[0], 400)
            with self.server.terrain_lock:
                self.assertEqual(self.request('POST', path, body)[0], 409)
            sample.assert_not_called()
