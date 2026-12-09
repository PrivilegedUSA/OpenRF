"""Offline named region catalog and source-preserving saved drafts."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest

from openrf.area_region_presets import region_catalog
from openrf.map_areas import (AreaError, area_geojson, area_tile_manifest,
                             estimate, MAX_DERIVED_TILES, save_area, list_areas)
from openrf.server import create_server
from openrf.storage import Repository


class RegionPresetTests(unittest.TestCase):
    def test_catalog_bounds_and_safe_zooms(self):
        catalog = region_catalog()
        self.assertEqual(len(catalog['states']), 51)
        rows = [row for state in catalog['states'] for row in state['regions']]
        self.assertEqual(len(rows), 3196)
        self.assertEqual(len({row['id'] for row in rows}), len(rows))
        for row in rows:
            w,s,e,n = row['bounds']
            self.assertLess(e-w, 180)
            self.assertLessEqual(estimate(row['bounds'],row['minzoom'],row['maxzoom']),MAX_DERIVED_TILES)
        by_id = {r['id']:r for r in rows}
        for identifier in ('02-W','02016-W'):
            self.assertLess(by_id[identifier]['bounds'][2],0)
        for identifier in ('02-E','02016-E'):
            self.assertGreater(by_id[identifier]['bounds'][0],0)
        self.assertEqual(by_id['06005']['name'],'Amador County')
        self.assertLess(by_id['06005']['bounds'][0],-120.8)
        self.assertGreater(by_id['06005']['bounds'][2],-120.1)

    def test_saved_provenance_and_edited_custom_area(self):
        row = next(r for s in region_catalog()['states'] for r in s['regions'] if r['id']=='06005')
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp); lock=threading.Lock()
            plan=save_area(folder,'County field plan',row['bounds'],6,8,lock,preset_id=row['id'])
            self.assertEqual(plan['region_preset']['name'],'Amador County')
            self.assertEqual(area_tile_manifest(plan)['region_preset'],plan['region_preset'])
            self.assertEqual(area_geojson(plan)['features'][0]['properties']['region_preset'],plan['region_preset'])
            modified=[*row['bounds']];modified[0]+=0.01
            for preset in ('06005','missing',True):
                with self.assertRaises(AreaError):
                    save_area(folder,'Rejected',modified,6,8,lock,preset_id=preset)
            self.assertEqual(list_areas(folder),[plan])
            custom=save_area(folder,'Custom',modified,6,8,lock)
            self.assertNotIn('region_preset',custom)
            self.assertNotIn('region_preset',area_tile_manifest(custom))

    def test_private_catalog_and_save_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'local.sqlite3'),port=0)
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            try:
                def request(path,auth=True,body=None):
                    conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                    headers={'Authorization':'Bearer '+server.admin_token} if auth else {}
                    if body is not None: headers['Content-Type']='application/json'
                    try:
                        conn.request('POST' if body is not None else 'GET',path,body=json.dumps(body) if body is not None else None,headers=headers)
                        response=conn.getresponse();return response.status,response.read()
                    finally:conn.close()
                self.assertEqual(request('/api/maps/region-presets',False)[0],401)
                self.assertEqual(request('/api/maps/region-presets?state=06')[0],400)
                status,body=request('/api/maps/region-presets');self.assertEqual(status,200)
                row=next(r for s in json.loads(body)['states'] for r in s['regions'] if r['id']=='06005')
                self.assertEqual(list_areas(server.map_directory),[])
                status,body=request('/api/maps/areas',body={'name':'County','bounds':row['bounds'],'minzoom':6,'maxzoom':8,'preset_id':row['id']})
                self.assertEqual(status,201,body);self.assertEqual(json.loads(body)['area']['region_preset']['id'],'06005')
            finally:
                server.shutdown();worker.join(timeout=5);server.server_close()
