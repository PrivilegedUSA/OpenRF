"""Routing contract and private API boundary regression tests."""
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from openrf.router import Route, Router, DEFAULT_JSON_LIMIT
from openrf.server import ROUTER, create_server
from openrf.storage import Repository
from openrf.surveillance import SurveillanceError

class RouteRegistryTests(unittest.TestCase):
    def test_exact_method_path_and_none_response(self):
        get, post = Mock(return_value=None), Mock(return_value=None)
        router = Router([Route('GET','/api/example',get), Route('POST','/api/example',post)])
        self.assertTrue(router.dispatch('GET','/api/example','handler'))
        get.assert_called_once_with('handler',None)
        self.assertTrue(router.dispatch('POST','/api/example','handler',{}))
        post.assert_called_once_with('handler',{})
        for method,path in [('DELETE','/api/example'),('GET','/api/example/'),('GET','/api/%65xample'),('GET','/api/example?x=1')]:
            self.assertFalse(router.dispatch(method,path,'handler'))
        self.assertEqual(get.call_count,1)
        self.assertEqual(post.call_count,1)

    def test_required_object_guard_preserves_legacy_weather_contract(self):
        early, late = Mock(), Mock()
        router = Router([Route('POST','/api/early',early),
                         Route('POST','/api/late',late,requires_object=True)])
        self.assertTrue(router.dispatch('POST','/api/early','handler',[]))
        early.assert_called_once_with('handler',[])
        for invalid in (None, [], 'value', 1, True):
            with self.assertRaisesRegex(ValueError,'Expected a JSON object'):
                router.dispatch('POST','/api/late','handler',invalid)
        late.assert_not_called()
        self.assertTrue(router.dispatch('POST','/api/late','handler',{}))
        late.assert_called_once_with('handler',{})

    def test_duplicate_and_invalid_registration(self):
        route = Route('GET','/api/example',Mock())
        with self.assertRaises(ValueError): Router([route,route])
        for method,path in [('PATCH','/api/example'),('GET','/static/file'),('GET','/api/x?y')]:
            with self.assertRaises(ValueError): Router([Route(method,path,Mock())])
        with self.assertRaises(TypeError): ROUTER.routes[('GET','/api/x')] = route

    def test_legacy_json_ceilings(self):
        expected = {'/api/emergency/backup/inspect':26214400,'/api/radio/profiles/import':300000,
            '/api/emergency/packs/install':200000,'/api/emergency/library':24576,'/api/radio/aprs/import':200000,
            '/api/reticulum/send':180000,'/api/reticulum/files/send':2850000,'/api/weather/import/csv':190000,
            '/api/weather/import/weewx':190000,'/api/bluetooth/send':2850000,
            '/api/cellular/coverage/downloads/trip-plan':1500000,'/api/navigation/trails/import':750000}
        for path, limit in expected.items(): self.assertEqual(ROUTER.json_limit(path),limit,path)
        self.assertEqual(ROUTER.json_limit('/api/weather/stations'),DEFAULT_JSON_LIMIT)
        self.assertEqual(ROUTER.json_limit('/api/hardware/thermal/preview'),65536)
        self.assertEqual(ROUTER.json_limit('/api/hardware/hazard/preview'),16384)
        self.assertEqual(ROUTER.json_limit('/api/hardware/power/preview'),16384)
        self.assertEqual(ROUTER.json_limit('/api/hardware/power/read'),4096)
        self.assertEqual(len(ROUTER.routes),411)  # v0.3.126 adds the private field-readiness snapshot.
        self.assertEqual(ROUTER.json_limit('/api/animals/profiles'),8192)
        self.assertEqual(ROUTER.json_limit('/api/hardware/remote-profiles'),4096)
        self.assertEqual(ROUTER.json_limit('/api/hardware/remote-layouts'),4096)
        self.assertEqual(ROUTER.json_limit('/api/hardware/vehicle-usb/probe'),4096)
        self.assertEqual(ROUTER.json_limit('/api/hardware/vehicle-wireless/probe'),4096)
        self.assertEqual(ROUTER.json_limit('/api/hardware/vehicle-usb/scan'),4096)
        self.assertEqual(ROUTER.json_limit('/api/hardware/vehicle-history'),4096)
        self.assertEqual(ROUTER.json_limit('/api/hardware/smart-home'),4096)
        self.assertEqual(ROUTER.json_limit('/api/hardware/external-controller'),4096)

class RouteHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.server = create_server(Repository(Path(self.temp.name)/'local.sqlite3'),port=0, require_auth=False)
        self.thread = threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join,5)
        self.addCleanup(self.server.shutdown)

    def request(self,method,path,body=None,headers=None):
        conn=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        try:
            conn.request(method,path,body=body,headers=headers or {})
            res=conn.getresponse()
            return res.status, res.read()
        finally: conn.close()

    def test_gate_before_migrated_handlers(self):
        for headers in ({'Host':'evil.example'}, {'Origin':'https://evil.example'}, {'Sec-Fetch-Site':'cross-site'}):
            with patch.object(self.server.weather_store,'stations') as read, patch.object(self.server.weather_store,'create_station') as write:
                self.assertEqual(self.request('GET','/api/weather/stations',headers=headers)[0],403)
                self.assertEqual(self.request('POST','/api/weather/stations',body='{}',headers={'Content-Type':'application/json',**headers})[0],403)
                read.assert_not_called(); write.assert_not_called()

    def test_json_gate_before_migrated_handlers(self):
        with patch.object(self.server.weather_store,'create_station') as write:
            for body,headers in [('{}',{'Content-Type':'text/plain'}),('!',{'Content-Type':'application/json'}),(' '*16385,{'Content-Type':'application/json'})]:
                self.assertEqual(self.request('POST','/api/weather/stations',body,headers)[0],400)
            write.assert_not_called()
        with patch.object(self.server.weather_store,'import_csv',return_value={'test':True}) as importer:
            body=json.dumps({'data':'x'*17000})
            self.assertEqual(self.request('POST','/api/weather/import/csv',body,{'Content-Type':'application/json'})[0],201)
            importer.assert_called_once()

    def test_query_and_fallback_contract(self):
        self.assertEqual(self.request('GET','/api/health')[0],200)
        self.assertEqual(self.request('GET','/api/device/storage?x=1')[0],400)
        self.assertEqual(self.request('GET','/api/weather/alerts?station_id=1&station_id=2')[0],400)
        self.assertEqual(self.request('GET','/api/weather/stations/')[0],404)
        self.assertEqual(self.request('GET','/api/weather/import/csv')[0],404)
        self.assertEqual(self.request('POST','/api/weather/status','{}',{'Content-Type':'application/json'})[0],404)
        self.assertEqual(self.request('GET','/')[0],200)

    def test_all_registered_routes_reject_cross_site_before_handler(self):
        for method,path in ROUTER.routes:
            with self.subTest(method=method,path=path):
                headers={'Sec-Fetch-Site':'cross-site', 'Content-Type':'application/json'}
                self.assertEqual(self.request(method,path,'{}' if method=='POST' else None,headers)[0],403)

    def test_new_post_routes_reject_non_object_json(self):
        for (method,path),route in ROUTER.routes.items():
            if not route.requires_object:
                continue
            with self.subTest(path=path):
                self.assertEqual(method,'POST')
                status,raw=self.request(method,path,'[]',{'Content-Type':'application/json'})
                self.assertEqual(status,400)
                self.assertIn('Expected a JSON object',raw.decode())

    def test_migrated_read_and_write_contracts(self):
        headers={'Content-Type':'application/json'}
        for path in ('/api/emergency/preflight','/api/mesh/status','/api/sdr/capture',
                     '/api/navigation/destinations','/api/maps/areas','/api/stats'):
            with self.subTest(path=path):
                self.assertEqual(self.request('GET',path)[0],200)
        with patch.object(self.server.hotspot_manager,'start') as start:
            self.assertEqual(self.request('POST','/api/network/hotspot/start?x=1','{}',headers)[0],400)
            start.assert_not_called()
        with patch.object(self.server.mesh_manager,'send',return_value={'test':True}) as send:
            self.assertEqual(self.request('POST','/api/mesh/send','{}',headers)[0],202)
            send.assert_called_once_with({})
        self.assertEqual(self.request('GET','/api/mesh/status/')[0],404)

class ParameterizedRouteTests(unittest.TestCase):
    def test_exact_precedence_and_pattern_order(self):
        exact, specific, generic = Mock(), Mock(), Mock()
        router = Router([Route('GET','/api/items/.*',generic,pattern=True),
                         Route('GET','/api/items/([0-9]+)',specific,pattern=True),
                         Route('GET','/api/items/1',exact)])
        self.assertTrue(router.dispatch('GET','/api/items/1','handler'))
        exact.assert_called_once_with('handler',None)
        self.assertTrue(router.dispatch('GET','/api/items/2','handler'))
        self.assertEqual(generic.call_args.args[2].string,'/api/items/2')
        specific.assert_not_called()
        self.assertFalse(router.dispatch('DELETE','/api/items/2','handler'))
        self.assertFalse(router.dispatch('GET','/api/itemss/2','handler'))

    def test_early_and_decoded_post_stages(self):
        early, normal = Mock(), Mock()
        router = Router([Route('POST','/api/cameras/([1-9][0-9]{0,9})/stop',early,pattern=True,stage='early'),
                         Route('POST','/api/cameras',normal,requires_object=True)])
        self.assertFalse(router.dispatch('POST','/api/cameras/7/stop','handler',{}))
        self.assertTrue(router.dispatch('POST','/api/cameras/7/stop','handler',stage='early'))
        self.assertEqual(early.call_args.args[2].group(1),'7')
        self.assertFalse(router.dispatch('POST','/api/cameras','handler',stage='early'))
        for path in ('/api/cameras/0/stop','/api/cameras/01/stop','/api/cameras/12345678901/stop','/api/cameras/7/stop/','/api/cameras/%37/stop'):
            self.assertFalse(router.dispatch('POST',path,'handler',stage='early'))
        self.assertEqual(early.call_count,1)
        with self.assertRaises(ValueError):
            Router([Route('GET','/api/x',early,stage='early')])
        with self.assertRaises(ValueError):
            Router([Route('POST','/api/x',early,stage='early',requires_object=True)])
        with self.assertRaises(ValueError):
            r=Route('GET','/api/x/.*',early,pattern=True); Router([r,r])

    def test_all_delete_legacy_patterns(self):
        # Representative valid and invalid paths: old validation/status handling
        # remains in the extracted handlers, rather than silently normalizing IDs.
        paths = ['terrain/tiles/a','emergency/outbox/1','emergency/teams/1','emergency/checkins/1','emergency/library/1','emergency/records/1','cameras/1','radio/operating/memories/1','radio/profiles/1','sdr/captures/a','maps/areas/a','maps/a','navigation/destinations/1','navigation/trails/1','navigation/breadcrumbs/1','survey/waypoints/1','observations/1','surveillance/schedules/1','surveillance/motion-scans/1','surveillance/recordings/1','surveillance/cameras/1']
        self.assertEqual(len(ROUTER.patterns),58)
        for path in paths:
            self.assertIsNotNone(ROUTER.match('DELETE','/api/'+path),path)
        for path in ('/api/radio/operating/memories/1/2','/api/surveillance/cameras/0','/api/navigation/trails/1/','/api/unknown'):
            self.assertIsNone(ROUTER.match('DELETE',path),path)

class ParameterizedHTTPTests(unittest.TestCase):
    setUp = RouteHTTPTests.setUp
    request = RouteHTTPTests.request
    def test_dynamic_security_and_legacy_camera_no_body(self):
        for method,path in [('GET','/api/surveillance/cameras/1/ptz'),('POST','/api/surveillance/cameras/1/probe'),('DELETE','/api/surveillance/cameras/1'),('DELETE','/api/observations/1')]:
            for headers in ({'Host':'evil.example'},{'Origin':'https://evil.example'},{'Sec-Fetch-Site':'cross-site'}):
                self.assertEqual(self.request(method,path,headers=headers)[0],403)
        with patch.object(self.server.surveillance_store,'get_source',side_effect=SurveillanceError('missing')) as source:
            self.assertEqual(self.request('POST','/api/surveillance/cameras/1/probe')[0],404)
            source.assert_called_once_with(1)
            self.assertEqual(self.request('POST','/api/surveillance/cameras/1/probe?x=1')[0],400)
            self.assertEqual(source.call_count,1)
        with patch.object(self.server.repository,'delete_observation',return_value=True) as delete:
            self.assertEqual(self.request('DELETE','/api/observations/1')[0],200)
            delete.assert_called_once_with(1)
            self.assertEqual(self.request('DELETE','/api/observations/nope')[0],400)
            self.assertEqual(delete.call_count,1)


class RemainingRoutesTests(unittest.TestCase):
    setUp = RouteHTTPTests.setUp
    request = RouteHTTPTests.request

    def test_upload_routes_preserve_special_body_mode(self):
        paths = ['/api/maps/import', '/api/maps/areas/region/import-xyz',
                 '/api/terrain/import', '/api/cellular/reference/coverage/import',
                 '/api/cameras/snapshot/upload']
        for path in paths:
            with self.subTest(path=path):
                self.assertIsNotNone(ROUTER.match('POST', path, 'early'))
                self.assertIsNone(ROUTER.match('POST', path))
                for extra in ({'Host':'evil.example'}, {'Origin':'https://evil.example'}, {'Sec-Fetch-Site':'cross-site'}):
                    self.assertEqual(self.request('POST', path, b'x', {'Content-Type':'application/octet-stream', **extra})[0],403)
                self.assertEqual(self.request('POST',path,'{}',{'Content-Type':'application/json'})[0],415)
                self.assertEqual(self.request('POST',path,b'',{'Content-Type':'application/octet-stream'})[0],413)

    def test_legacy_invalid_paths_and_unknown_actions(self):
        for path,status in [('/api/vector/tiles/invalid',404),('/api/vector/fonts/invalid',404),
                            ('/api/navigation/trails/not-an-id',400),('/api/navigation/breadcrumbs/not-an-id',400),
                            ('/api/emergency/attempts/not-an-id',400),('/api/maps/tiles/invalid',404),
                            ('/api/reports/sessions/not-a-report',404),('/api/navigation/gnss',403)]:
            self.assertEqual(self.request('GET',path)[0],status,path)
        for path,status in [('/api/meshcore/nonexistent',404),('/api/reticulum/nonexistent',404),
                            ('/api/bluetooth/nonexistent',404),('/api/radio/aprs/nonexistent',400),
                            ('/api/emergency/inbox/nope',400),('/api/sessions/nope/plan',400)]:
            self.assertEqual(self.request('POST',path,'{}',{'Content-Type':'application/json'})[0],status,path)
            self.assertEqual(self.request('POST',path,'[]',{'Content-Type':'application/json'})[0],400,path)

    def test_exact_routes_override_legacy_prefixes(self):
        for method,path in [('GET','/api/navigation/breadcrumbs'),('POST','/api/reticulum/start'),
                            ('GET','/api/vector/status'),('GET','/api/maps/catalog')]:
            route = ROUTER.match(method,path)
            self.assertIsNotNone(route,path)
        self.assertEqual(self.request('GET','/api/vector/status')[0],200)
        self.assertEqual(self.request('GET','/api/maps/catalog')[0],200)
        self.assertEqual(self.request('GET','/api/meta')[0],200)

    def test_binary_downloads_preserve_media_and_consent(self):
        with patch.object(self.server.radio_receiver,'audio',return_value=b'RIFFtest') as audio:
            status,body=self.request('GET','/api/radio/audio/test.wav')
            self.assertEqual((status,body),(200,b'RIFFtest'))
            audio.assert_called_once_with('test')
            self.assertEqual(self.request('GET','/api/radio/audio/test.wav',headers={'Sec-Fetch-Site':'cross-site'})[0],403)
            self.assertEqual(audio.call_count,1)
        with patch('openrf.gnss.read_local_gpsd',return_value={'state':'TEST'}) as gnss:
            self.assertEqual(self.request('GET','/api/navigation/gnss')[0],403)
            gnss.assert_not_called()
            self.assertEqual(self.request('GET','/api/navigation/gnss',headers={'X-OpenRF-GNSS-Consent':'map-recenter'})[0],200)
            gnss.assert_called_once_with()
