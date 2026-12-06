"""Authenticated HTTP exception boundaries, including raw upload dispatch."""
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from openrf.request_errors import RequestValidationError
from openrf.router import Route, Router
from openrf.server import ROUTER, create_server
from openrf.storage import Repository


class RequestBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.server = create_server(Repository(Path(cls.temp.name) / 'local.sqlite3'), port=0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(5)
        cls.server.server_close()
        cls.temp.cleanup()

    def request(self, method, path, body='{}', authenticated=True, headers=None):
        h = {'Content-Type': 'application/json'}
        if authenticated:
            h['Authorization'] = 'Bearer ' + self.server.admin_token
        h.update(headers or {})
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        try:
            conn.request(method, path, body=body if method == 'POST' else None, headers=h)
            response = conn.getresponse()
            return response.status, response.read()
        finally:
            conn.close()

    def test_unexpected_errors_all_dispatch_stages(self):
        for method, stage in [('GET', 'normal'), ('DELETE', 'normal'), ('POST', 'normal'), ('POST', 'early')]:
            for error in (ValueError, TypeError, RuntimeError, KeyError):
                with self.subTest(method=method, stage=stage, error=error):
                    def broken(handler, body):
                        raise error('secret-path-and-token')
                    router = Router([Route(method, '/api/test/private', broken, stage=stage)])
                    with patch('openrf.server.ROUTER', router), self.assertLogs(level='WARNING') as logs:
                        status, raw = self.request(method, '/api/test/private')
                    self.assertEqual(status, 500)
                    self.assertEqual(json.loads(raw), {'error': 'Internal server error'})
                    self.assertNotIn('secret-path-and-token', '\n'.join(logs.output))
                    self.assertIn(error.__name__, '\n'.join(logs.output))

    def test_validation_before_dispatch(self):
        for body in ('[]', '{', 'null', '1', '[1]'):
            status, raw = self.request('POST', '/api/observations', body)
            self.assertEqual(status, 400)
        status, raw = self.request('POST', '/api/observations', '{"category":"unknown"}')
        self.assertEqual(status, 400)
        status, raw = self.request('POST', '/api/observations', '{}', headers={'Content-Length': 'bad-private-value'})
        self.assertEqual(status, 400)
        self.assertNotIn(b'bad-private-value', raw)

    def test_explicit_rejection_and_auth_order(self):
        calls = []
        def invalid(handler, body):
            calls.append(True)
            raise RequestValidationError('Choose a supported value')
        with patch('openrf.server.ROUTER', Router([Route('POST', '/api/test/private', invalid, stage='early')])):
            self.assertEqual(self.request('POST', '/api/test/private', authenticated=False)[0], 401)
            self.assertFalse(calls)
            status, raw = self.request('POST', '/api/test/private')
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(raw)['error'], 'Choose a supported value')

    def test_partial_response_never_gets_second_status_line(self):
        def broken(handler, body):
            handler.send_response(200)
            handler.send_header('Content-Type', 'text/plain')
            handler.end_headers()
            handler.wfile.write(b'partial-data')
            raise TypeError('private-stream-details')
        with patch('openrf.server.ROUTER', Router([Route('GET', '/api/test/private', broken)])), self.assertLogs(level='WARNING'):
            status, raw = self.request('GET', '/api/test/private')
        self.assertEqual(status, 200)
        self.assertEqual(raw, b'partial-data')

    def test_sharing_handlers_independent_and_unexpected_fault(self):
        prefix = '/api/emergency/survival-library/'
        paths = ('sharing/start', 'sharing/stop', 'portable/export', 'portable/restore')
        self.assertEqual(len({ROUTER.match('POST', prefix + p, 'early').handler for p in paths}), 4)
        with patch.object(self.server.survival_sharing, 'start', side_effect=TypeError('private-sharing-details')), self.assertLogs(level='WARNING'):
            status, raw = self.request('POST', prefix + paths[0], json.dumps({'confirm':True,'address':'127.0.0.1','files':[], 'minutes':15}))
        self.assertEqual(status, 500)
        self.assertNotIn(b'private-sharing-details', raw)
        for path in paths:
            self.assertEqual(self.request('POST', prefix + path, '{}')[0], 400)

    def test_early_body_length_rejection(self):
        path = '/api/emergency/survival-library/sharing/start'
        status, raw = self.request('POST', path, '{}', headers={'Content-Length':'bad-length-secret'})
        self.assertEqual(status, 400)
        self.assertNotIn(b'bad-length-secret', raw)

    def test_binary_upload_storage_and_programming_errors(self):
        path = '/api/maps/import'
        headers = {'Content-Type':'application/octet-stream', 'X-OpenRF-Map-Id':'fixture.mbtiles'}
        for error, expected in ((OSError,503),(TypeError,500),(ValueError,500)):
            with self.subTest(error=error), patch('openrf.offline_maps.import_map', side_effect=error('private-upload-path')):
                status, raw = self.request('POST', path, b'x'*100, headers=headers)
                self.assertEqual(status, expected)
                self.assertNotIn(b'private-upload-path', raw)

    def test_legacy_library_and_weather_errors_reach_boundary(self):
        prefix = '/api/emergency/survival-library'
        cases = [
            ('GET', prefix + '/catalog', '{}', self.server.survival_catalog, 'browse'),
            ('GET', prefix, '{}', self.server.survival_library, 'resources'),
            ('POST', prefix + '/reader/search', '{"confirm":true,"query":"water","offset":0}', self.server.survival_reader, 'search'),
            ('POST', prefix + '/downloads/start', '{"confirm":true,"id":"fixture"}', self.server.survival_downloads, 'start'),
            ('GET', '/api/weather/alerts?station_id=1', '{}', self.server.weather_store, 'alert_settings'),
            ('GET', '/api/navigation/trails/1', '{}', self.server.trail_store, 'get'),
        ]
        for method, path, body, service, operation in cases:
            for error in (ValueError, TypeError):
                with self.subTest(path=path, error=error), patch.object(service, operation, side_effect=error('private-path-secret')), self.assertLogs(level='WARNING') as logs:
                    status, raw = self.request(method, path, body)
                    self.assertEqual(status, 500)
                    self.assertEqual(json.loads(raw), {'error': 'Internal server error'})
                    self.assertNotIn('private-path-secret', '\n'.join(logs.output))

    def test_numeric_inputs_and_explicit_domain_rejections(self):
        prefix = '/api/emergency/survival-library'
        for path in (prefix + '?offset=private-input', prefix + '/catalog?max_bytes=private-input', '/api/weather/alerts?station_id=private-input'):
            with self.subTest(path=path):
                status, raw = self.request('GET', path)
                self.assertEqual(status, 400)
                self.assertNotIn(b'private-input', raw)
        status, raw = self.request('POST', prefix + '/downloads/start', '{"confirm":true,"id":null}')
        self.assertEqual(status, 400)
        self.assertIn(b'Catalog ID required', raw)
        self.assertEqual(self.request('GET', '/api/navigation/trails/999999')[0], 404)

    def test_other_legacy_route_failures_are_not_client_errors(self):
        from urllib.parse import urlencode
        cases = [
            ('GET', '/api/cellular/reference/view?bbox=-121,37,-119,39', '{}', self.server.cellular_catalog, 'view'),
            ('GET', '/api/cameras?' + urlencode({'bounds':'[-121,37,-119,39]'}), '{}', 'openrf.camera_catalog', 'list_sites'),
            ('POST', '/api/surveillance/cameras', '{"name":"test"}', self.server.surveillance_store, 'save'),
        ]
        for method, path, body, service, operation in cases:
            for error in (ValueError, TypeError):
                injected = error('private-route-error')
                context = patch(service + '.' + operation, side_effect=injected) if isinstance(service, str) else patch.object(service, operation, side_effect=injected)
                with self.subTest(path=path, error=error), context, self.assertLogs(level='WARNING'):
                    status, raw = self.request(method, path, body)
                    self.assertEqual(status, 500)
                    self.assertEqual(json.loads(raw), {'error': 'Internal server error'})
        self.assertEqual(self.request('GET', '/api/cellular/reference/view?bbox=-121,37,invalid,39')[0], 400)
        self.assertEqual(self.request('GET', '/api/cameras?bounds=invalid')[0], 400)
