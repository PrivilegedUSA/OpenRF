"""Synthetic local side-by-side updates; never contact a provider."""
from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from unittest import TestCase, mock
import http.client
import json
import sqlite3

from openrf.map_areas import save_area, AreaError
from openrf.offline_maps import MapBusy, MapExists, MapNotFound
from openrf.regional_raster_update import import_regional_update
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository
from test_map_areas import create_source


class RegionalUpdateTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name); self.folder = self.root / 'maps'
        self.lock = Lock(); self.old = create_source(self.folder)
        self.before = self.old.read_bytes()
        self.area = save_area(self.folder, 'Region', [-125, 30, -80, 45], 2, 2, self.lock)
        self.candidate = create_source(self.root, 'candidate')

    def update(self, name='new', previous='source', area=None, data=None):
        raw = self.candidate.read_bytes() if data is None else data
        return import_regional_update(self.folder, area or self.area['id'], previous,
                                      name, BytesIO(raw), len(raw), self.lock)

    def preserved(self):
        self.assertEqual(self.old.read_bytes(), self.before)
        self.assertFalse(list(self.folder.glob('.openrf-upload-*')))

    def test_success_original_unchanged_and_no_overwrite(self):
        result = self.update()
        self.assertTrue(result['original_preserved'])
        self.assertFalse(result['selection_changed'])
        self.assertFalse(result['provider_freshness_verified'])
        self.assertEqual(result['verification']['usable_tiles'], 2)
        self.assertEqual((self.folder/'new.mbtiles').read_bytes(), self.candidate.read_bytes())
        for name in ('new', 'source', 'SOURCE'):
            with self.assertRaises(MapExists): self.update(name=name)
        self.preserved()

    def test_reject_incomplete_corrupt_duplicate(self):
        raw = self.candidate.read_bytes()
        for command in ('DELETE FROM tiles WHERE tile_column=1',
                        'INSERT INTO tiles SELECT * FROM tiles LIMIT 1',
                        "UPDATE tiles SET tile_data=X'0001' WHERE tile_column=1"):
            self.candidate.write_bytes(raw)
            with closing(sqlite3.connect(self.candidate)) as db, db: db.execute(command)
            with self.assertRaises(RequestValidationError): self.update()
            self.assertFalse((self.folder/'new.mbtiles').exists()); self.preserved()
        with self.assertRaises(RequestValidationError): self.update(data=b'x'*1000)
        self.preserved()

    def test_missing_area_previous_busy_and_time_limit(self):
        with self.assertRaises(AreaError): self.update(area='a'*16)
        with self.assertRaises(MapNotFound): self.update(previous='missing')
        with self.lock, self.assertRaises(MapBusy): self.update()
        with mock.patch('openrf.raster_verification.CHECK_SECONDS',0), self.assertRaises(RequestValidationError): self.update()
        self.assertFalse((self.folder/'new.mbtiles').exists()); self.preserved()

    def test_authenticated_upload_and_header_validation(self):
        server = create_server(Repository(self.root/'server'/'data.sqlite3'),port=0)
        thread = Thread(target=server.serve_forever,daemon=True); thread.start()
        try:
            create_source(server.map_directory)
            plan = save_area(server.map_directory,'Region',[-125,30,-80,45],2,2,server.map_lock)
            raw = self.candidate.read_bytes()
            headers = {'Content-Type':'application/octet-stream','X-OpenRF-Map-Id':'new',
                       'X-OpenRF-Update-Area':plan['id'],'X-OpenRF-Previous-Map':'source'}
            def post(extra,auth=True):
                conn = http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=15)
                try:
                    conn.request('POST','/api/maps/import',raw,headers={**extra,**({'Authorization':'Bearer '+server.admin_token} if auth else {})})
                    res=conn.getresponse(); return res.status,res.read()
                finally: conn.close()
            self.assertEqual(post(headers,False)[0],401)
            self.assertEqual(post({k:v for k,v in headers.items() if k!='X-OpenRF-Previous-Map'})[0],400)
            code,body=post(headers); self.assertEqual(code,201)
            self.assertTrue(json.loads(body)['original_preserved'])
            self.assertTrue((server.map_directory/'source.mbtiles').exists())
            self.assertEqual(post(headers)[0],409)
        finally:
            server.shutdown(); thread.join(timeout=5); server.server_close()
