"""Synthetic MBTiles only; verify TMS slots, duplicates and bounded failures."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from unittest import TestCase, mock
import http.client
import json
import sqlite3

from openrf.map_areas import save_area
from openrf.offline_area_manager import checked_area_manifest
from openrf.raster_verification import verify_raster_area
from openrf.server import create_server
from openrf.storage import Repository
from test_map_areas import create_source
from test_offline_maps import PNG


class VerificationTests(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.plan = save_area(self.folder, 'Two slots', [-125, 30, -80, 45], 2, 2, Lock())
        self.area = checked_area_manifest(self.folder, self.plan['id'])
        self.path = create_source(self.folder)

    def check(self, map_id='source'):
        return verify_raster_area(self.folder, self.area, map_id)

    def test_complete_and_read_only(self):
        before = {p.name:p.read_bytes() for p in self.folder.iterdir()}
        report = self.check()
        self.assertEqual(report['database_check'], 'quick_check_passed')
        self.assertEqual(report['coverage_status'], 'all_slots_header_checked')
        self.assertEqual(report['usable_tiles'], 2)
        self.assertFalse(report['image_decoding_verified'])
        self.assertEqual(before, {p.name:p.read_bytes() for p in self.folder.iterdir()})

    def test_missing_invalid_duplicates_and_wrong_tms(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('DELETE FROM tiles WHERE tile_column=0')
            db.execute('UPDATE tiles SET tile_data=? WHERE tile_column=1', (b'invalid',))
            db.execute('INSERT INTO tiles VALUES (2,0,1,?)', (PNG,))
        report = self.check()
        self.assertEqual((report['usable_tiles'], report['missing_tiles'],report['invalid_tiles']), (0,1,1))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('INSERT INTO tiles VALUES (2,1,2,?)', (PNG,))
        report = self.check()
        self.assertEqual(report['duplicate_slots'], 1)
        self.assertEqual(report['coverage_status'], 'incomplete')
        self.assertEqual(report['invalid_tiles'], 0)

    def test_zoom_and_unavailable_and_bounds(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE metadata SET value='3' WHERE name IN ('minzoom','maxzoom')")
        self.assertEqual(self.check()['zoom_excluded_tiles'],2)
        self.path.with_name(self.path.name+'-wal').touch()
        self.assertEqual(self.check()['reason'],'active_or_unrecovered_database')
        self.path.with_name(self.path.name+'-wal').unlink()
        with mock.patch('openrf.raster_verification.MAX_DATABASE_BYTES',1):
            self.assertEqual(self.check()['reason'],'database_size_limit')
        with mock.patch('openrf.raster_verification.CHECK_SECONDS',0):
            self.assertEqual(self.check()['coverage_status'],'not_checked')
        self.path.write_bytes(b'not a database')
        self.assertEqual(self.check()['database_check'],'unavailable')
        self.assertEqual(self.check('../source')['coverage_status'],'not_checked')
        (self.folder/'alias.mbtiles').symlink_to(self.path)
        self.assertEqual(self.check('alias')['database_check'],'unavailable')

    def test_authenticated_route_and_busy(self):
        server=create_server(Repository(self.folder/'data.sqlite3'),port=0)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            plan=save_area(server.map_directory,'Region',[-125,30,-80,45],2,2,server.map_lock)
            create_source(server.map_directory)
            def get(suffix,auth=True):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=12)
                try:
                    conn.request('GET','/api/maps/area-manager?area_id='+plan['id']+suffix,headers={'Authorization':'Bearer '+server.admin_token} if auth else {})
                    res=conn.getresponse();return res.status,res.read()
                finally:conn.close()
            self.assertEqual(get('&map_id=source',False)[0],401)
            for suffix in ('&map_id=','&map_id=../x','&map_id=source&map_id=source'):
                self.assertEqual(get(suffix)[0],400)
            with server.map_lock:
                self.assertEqual(get('&map_id=source')[0],409)
            status,body=get('&map_id=source')
            self.assertEqual(status,200)
            self.assertEqual(json.loads(body)['usable_tiles'],2)
        finally:
            server.shutdown();thread.join(timeout=5);server.server_close()
