"""Phase 4F: reported road closure snapshots, not live navigation decisions."""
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


def point(**props):
    return {'type':'Feature','geometry':{'type':'Point','coordinates':[0,0]},
            'properties':{'name':'Synthetic fixture',**props}}


def body(*features, **overrides):
    return {'geojson':json.dumps({'type':'FeatureCollection','features':list(features)}),
            'source':'Fixture only','source_timestamp':'2020-01-01T00:00:00Z',
            'rights_confirmed':True,'replace_confirmed':True,**overrides}


def line(kind='LineString', coords=None, **props):
    return {**point(**props), 'geometry': {'type':kind,'coordinates': [[0,0],[1,1]] if coords is None else coords}}


class RoadTests(unittest.TestCase):
    def test_categories_geometry_and_independence(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            water=replace(folder,'water-sources',body(point()))
            roads=replace(folder,'road-closures',body(point(category='reported_closed',road='Fixture highway',direction='North',reason='Fixture construction',authority='Fixture agency',reported_schedule='Reported until tomorrow'),line(category='reported_restricted'),line('MultiLineString',[[[0,0],[1,1]],[[2,2],[3,3]]])))
            features=roads['collection']['features']
            self.assertEqual([f['geometry']['type'] for f in features],['Point','LineString','MultiLineString'])
            self.assertEqual([f['properties']['category'] for f in features],['reported_closed','reported_restricted','unknown'])
            self.assertEqual(features[0]['properties']['reported_schedule'],'Reported until tomorrow')
            self.assertEqual(features[0]['properties']['direction'],'North')
            self.assertEqual(snapshot(folder,'road-closures')['collection'],roads['collection'])
            self.assertEqual(snapshot(folder,'water-sources')['collection'],water['collection'])
            self.assertFalse(roads['live']);self.assertTrue(roads['offline_available'])

    def test_freshness(self):
        with tempfile.TemporaryDirectory() as tmp:
            for hours,expected in [(23,'dated'),(24,'stale'),(None,'unknown')]:
                date='' if hours is None else (datetime.now(timezone.utc)-timedelta(hours=hours)).isoformat()
                d=replace(Path(tmp),'road-closures',body(point(),source_timestamp=date))
                self.assertEqual(d['freshness'],expected)
                self.assertEqual(d['collection']['features'][0]['properties']['category'],'unknown')

    def test_reject_without_replacing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);replace(folder,'road-closures',body(point()))
            path=folder/'intelligence-road-closures.json';original=path.read_bytes()
            for feature in (line(coords=[[0,0]]),line(coords=[[0,0],[0,0]]),line(coords=[[179,0],[-179,0]]),line(coords=[[0,0],[1,90]]),line(coords=[[0,0],[1,1,1]]),line('MultiLineString',[]),line('MultiLineString',[[[0,0],[1,1]],[[2,2]]]),line('Polygon',[[[0,0],[1,0],[1,1],[0,0]]]),line(coords=[[0,0],[1,1]]*6001),point(category='open'),point(category=[]),point(category=None),point(reason='bad\ntext'),point(authority='x'*161)):
                with self.subTest(geometry=feature['geometry']['type']),self.assertRaises(RequestValidationError):
                    replace(folder,'road-closures',body(feature))
                self.assertEqual(path.read_bytes(),original)
            for key in ('rights_confirmed','replace_confirmed'):
                with self.assertRaises(RequestValidationError):replace(folder,'road-closures',body(point(),**{key:False}))
                self.assertEqual(path.read_bytes(),original)
            with self.assertRaises(RequestValidationError):replace(folder,'wildfires',body(line()))

    def test_authenticated_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'local.sqlite3'),port=0)
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            def req(method='GET',suffix='',payload=None,auth=True):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Authorization':'Bearer '+server.admin_token} if auth else {}
                if payload is not None:headers['Content-Type']='application/json';payload=json.dumps(payload)
                try:
                    conn.request(method,'/api/maps/intelligence/road-closures'+suffix,payload,headers)
                    res=conn.getresponse();raw=res.read()
                    return res.status,json.loads(raw) if res.getheader('Content-Type','').startswith('application/json') else None
                finally:conn.close()
            try:
                self.assertEqual(req(auth=False)[0],401)
                self.assertEqual(req('POST','/import',body(point()),False)[0],401)
                self.assertEqual(req()[1]['state'],'empty')
                self.assertEqual(req('POST','/import',body(point()))[0],200)
                self.assertEqual(req()[1]['state'],'cached')
                self.assertEqual(req(suffix='?bad=1')[0],400)
                with server.map_lock:self.assertEqual(req('POST','/import',body(point()))[0],409)
                (server.map_directory/'intelligence-road-closures.json').write_text('{}')
                self.assertEqual(req()[0],503)
            finally:server.shutdown();worker.join(5);server.server_close()
