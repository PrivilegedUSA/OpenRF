"""Phase 5A: declared raster compatibility and private read-only report."""
from contextlib import closing
from pathlib import Path
import http.client
import json
import sqlite3
import tempfile
import threading
import unittest

from openrf.map_areas import AreaError, save_area
from openrf.offline_area_manager import area_pack_report
from openrf.server import create_server
from openrf.storage import Repository
from test_map_areas import create_source


class AreaPackTests(unittest.TestCase):
    def test_metadata_comparison_not_coverage_and_no_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            plan = save_area(folder, 'Test region', [-125,30,-115,45], 2, 2, threading.Lock())
            for name, bounds, lo, hi in [('full','-180,-66,0,66','2','2'),
                                        ('partial','-120,30,-110,50','1','2'),
                                        ('outside','0,0,30,40','3','4'),
                                        ('unknown','','2','2'),
                                        ('defaulted','-180,-66,0,66','','')]:
                path = create_source(folder, name)
                with closing(sqlite3.connect(path)) as db, db:
                    for key, val in [('bounds',bounds),('minzoom',lo),('maxzoom',hi)]:
                        db.execute('UPDATE metadata SET value=? WHERE name=?',(val,key))
            (folder/'broken.mbtiles').write_bytes(b'bad file')
            before = {p.name:p.read_bytes() for p in folder.iterdir()}
            report = area_pack_report(folder, plan['id'])
            rows = {r['id']:r for r in report['raster_packages']}
            self.assertEqual(set(rows), {'full','partial','outside','unknown','defaulted'})
            self.assertEqual(report['declared_match_count'], 1)
            self.assertEqual(report['area']['candidate_tile_slots'], 1)
            self.assertEqual(rows['partial']['declared_geography'], 'overlap')
            self.assertEqual(rows['outside']['declared_zoom'], 'outside')
            self.assertEqual(rows['unknown']['declared_geography'], 'unknown')
            self.assertEqual(rows['defaulted']['declared_zoom'], 'unknown')
            self.assertFalse(rows['defaulted']['declared_match'])
            self.assertEqual(rows['full']['attribution'], 'TEST-LICENSE')
            for field in ('tile_coverage_verified','integrity_verified','external_requests','regional_pack_created'):
                self.assertIs(report[field], False)
            self.assertEqual(set(report['other_datasets'].values()), {'not_checked'})
            self.assertEqual(before, {p.name:p.read_bytes() for p in folder.iterdir()})

    def test_empty_deleted_and_corrupt_area(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            plan = save_area(folder,'Empty',[-125,30,-115,45],1,2,threading.Lock())
            self.assertEqual(area_pack_report(folder,plan['id'])['raster_packages'],[])
            with self.assertRaises(AreaError):
                area_pack_report(folder,'../../invalid')
            with self.assertRaises(AreaError):
                area_pack_report(folder,'0'*16)
            catalog = folder/'.openrf-map-areas.json'
            catalog.write_text('[null]')
            with self.assertRaises(AreaError):
                area_pack_report(folder,plan['id'])
            self.assertEqual(catalog.read_text(),'[null]')

    def test_authenticated_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = create_server(Repository(Path(tmp)/'local.sqlite3'),port=0)
            worker = threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            try:
                plan=save_area(server.map_directory,'Local',[-125,30,-115,45],2,2,server.map_lock)
                def request(suffix='',auth=True):
                    conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                    try:
                        conn.request('GET','/api/maps/area-manager'+suffix,headers={'Authorization':'Bearer '+server.admin_token} if auth else {})
                        response=conn.getresponse();return response.status,response.read()
                    finally:conn.close()
                self.assertEqual(request('?area_id='+plan['id'],False)[0],401)
                for query in ('','?area_id=','?area_id=x&other=y','?area_id=x&area_id=y'):
                    self.assertEqual(request(query)[0],400)
                self.assertEqual(request('?area_id='+'0'*16)[0],409)
                status,report=request('?area_id='+plan['id'])
                self.assertEqual(status,200)
                self.assertEqual(json.loads(report)["area"]["area_id"],plan["id"])
            finally:
                server.shutdown();worker.join(timeout=5);server.server_close()
