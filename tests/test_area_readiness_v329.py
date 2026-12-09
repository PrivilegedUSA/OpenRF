from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from unittest import TestCase
from unittest.mock import patch
import http.client
import json

from openrf.area_readiness import area_readiness, terrain_inventory, _routing_status
from openrf.map_areas import save_area
from openrf.server import create_server
from openrf.storage import Repository


class AreaReadinessTests(TestCase):
    def test_terrain_counts_interior_and_deduplicates(self):
        area = {'bounds_wgs84': [-121.2, 38, -120, 39.1]}
        report = terrain_inventory(area, [{'name': n} for n in ('N38W122', 'N38W121', 'N38W121', 'N38W120')])
        self.assertEqual((report['expected_cells'], report['present_cells'], report['missing_cells']), (4, 2, 2))
        self.assertFalse(report['samples_verified'])
        self.assertEqual(report['state'], 'partial')
        self.assertEqual(terrain_inventory({'bounds_wgs84': [-121,38,-120,39]}, [{'name':'N38W121'}])['state'], 'nominal_cells_present')

    def test_empty_and_independent_failure(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            plan = save_area(folder, 'Region', [-121,38,-120,39], 2, 2, Lock())
            before = {p.name:p.read_bytes() for p in folder.iterdir()}
            with patch('openrf.area_readiness.vector_maps.status', side_effect=OSError('private path')), patch('openrf.area_readiness._routing_status', return_value={'reachable':True}), patch('openrf.area_readiness.terrain_hgt.list_tiles', return_value=[{'name':'N38W121'}]):
                r = area_readiness(folder, folder/'terrain', plan['id'])
            self.assertEqual(r['vector']['state'], 'unavailable')
            self.assertEqual(r['routing']['state'], 'reachable')
            self.assertFalse(r['routing']['coverage_verified'])
            self.assertEqual(r['terrain']['present_cells'], 1)
            self.assertEqual(len(r['reference_layers']), 13)
            self.assertTrue(all(x['state']=='missing' for x in r['reference_layers']))
            for key in ('overall_readiness_verified','gps_fix_checked','reference_coverage_verified','external_requests'):
                self.assertFalse(r[key])
            self.assertFalse(r['raster']['coverage_verified'])
            self.assertNotIn('private path', str(r))
            self.assertEqual(before, {p.name:p.read_bytes() for p in folder.iterdir()})

    def test_route_probe_disables_redirect_and_proxy(self):
        with patch('openrf.area_readiness.routing.local_status') as mocked:
            _routing_status()
            opener = mocked.call_args.kwargs['open_connection'].__self__
            from openrf.area_readiness import _NoRedirect
            self.assertTrue(any(isinstance(h,_NoRedirect) for h in opener.handlers))
            self.assertFalse(any(getattr(h,'proxies',{}) for h in opener.handlers))

    def test_authenticated_route_and_query_validation(self):
        with TemporaryDirectory() as tmp:
            server = create_server(Repository(Path(tmp)/'local.sqlite3'),port=0)
            worker = Thread(target=server.serve_forever,daemon=True);worker.start()
            try:
                plan=save_area(server.map_directory,'Local',[-121,38,-120,39],2,2,server.map_lock)
                def req(suffix,auth=True):
                    conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                    try:
                        conn.request('GET','/api/maps/area-manager?area_id='+plan['id']+suffix,headers={'Authorization':'Bearer '+server.admin_token} if auth else {})
                        response=conn.getresponse();return response.status,response.read()
                    finally:conn.close()
                self.assertEqual(req('&readiness=1',False)[0],401)
                for suffix in ('&readiness=0','&readiness=1&map_id=x','&readiness=1&readiness=1','&readiness='):
                    self.assertEqual(req(suffix)[0],400)
                with patch('openrf.area_readiness._routing_status',return_value={'reachable':False}):
                    status, data=req('&readiness=1')
                self.assertEqual(status,200)
                self.assertEqual(json.loads(data)['area_id'],plan['id'])
            finally:
                server.shutdown();worker.join(timeout=5);server.server_close()
