"""Phase 4H: independent trail and source-reported elevation references."""
from datetime import datetime, timedelta, timezone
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
from test_map_roads_v319 import point, body, line


class TrailTerrainTests(unittest.TestCase):
    def test_independent_snapshots_and_units(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            trail = replace(folder, 'hiking-trails', body(line(distance_km=2.5, difficulty='Reported easy', surface='Dirt', manager='Fixture', access='Reported restricted'), line('MultiLineString', [[[0,0],[1,1]],[[2,2],[3,3]]])))
            heights = replace(folder, 'elevation-points', body(point(elevation_m=0, vertical_datum='Fixture datum', method='Reported survey'), point(elevation_m=-20)))
            props = trail['collection']['features'][0]['properties']
            self.assertEqual(props['distance_km'], 2.5)
            self.assertEqual(props['access'], 'Reported restricted')
            self.assertIsNone(trail['collection']['features'][1]['properties']['distance_km'])
            self.assertEqual(heights['collection']['features'][0]['properties']['elevation_m'], 0)
            self.assertEqual(heights['collection']['features'][1]['properties']['elevation_m'], -20)
            self.assertEqual(snapshot(folder,'hiking-trails')['collection'], trail['collection'])
            self.assertEqual(snapshot(folder,'elevation-points')['collection'], heights['collection'])
            self.assertTrue(heights['offline_available']); self.assertFalse(heights['live'])

    def test_freshness(self):
        with tempfile.TemporaryDirectory() as tmp:
            for layer, feature in [('hiking-trails',line()),('elevation-points',point(elevation_m=1))]:
                for hours, expected in [(2159,'dated'),(2160,'stale'),(None,'unknown')]:
                    stamp = '' if hours is None else (datetime.now(timezone.utc)-timedelta(hours=hours)).isoformat()
                    self.assertEqual(replace(Path(tmp),layer,body(feature,source_timestamp=stamp))['freshness'],expected)

    def test_invalid_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for layer, valid, bad in [('hiking-trails',line(),[point(),line(coords=[[0,0],[0,0]]),line(coords=[[179,0],[-179,0]]),line(distance_km=True),line(distance_km=-1),line(distance_km='2'),line(surface='x'*161)]),('elevation-points',point(elevation_m=0),[line(),point(),point(elevation_m=None),point(elevation_m=True),point(elevation_m='100'),point(elevation_m=10001),point(elevation_m=float('nan')),point(elevation_m=100,vertical_datum=[])])]:
                replace(folder,layer,body(valid)); path=folder/('intelligence-'+layer+'.json'); original=path.read_bytes()
                for feature in bad:
                    with self.subTest(layer=layer,feature=feature),self.assertRaises(RequestValidationError):
                        replace(folder,layer,body(feature))
                    self.assertEqual(path.read_bytes(),original)
                with self.assertRaises(RequestValidationError):
                    replace(folder,layer,body(valid,rights_confirmed=False))
                self.assertEqual(path.read_bytes(),original)

    def test_authenticated_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'local.sqlite3'),port=0)
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            def req(layer,method='GET',payload=None,auth=True):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Authorization':'Bearer '+server.admin_token} if auth else {}
                if payload is not None: headers['Content-Type']='application/json'; payload=json.dumps(payload)
                try:
                    conn.request(method,'/api/maps/intelligence/'+layer+('/import' if method=='POST' else ''),payload,headers)
                    res=conn.getresponse(); raw=res.read()
                    return res.status,json.loads(raw) if res.getheader('Content-Type','').startswith('application/json') else None
                finally: conn.close()
            try:
                for layer,feature in [('hiking-trails',line()),('elevation-points',point(elevation_m=123))]:
                    self.assertEqual(req(layer,auth=False)[0],401)
                    self.assertEqual(req(layer,'POST',body(feature),False)[0],401)
                    self.assertEqual(req(layer)[1]['state'],'empty')
                    self.assertEqual(req(layer,'POST',body(feature))[0],200)
                    self.assertEqual(req(layer)[1]['state'],'cached')
                    with server.map_lock: self.assertEqual(req(layer,'POST',body(feature))[0],409)
            finally: server.shutdown();worker.join(5);server.server_close()
