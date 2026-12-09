"""Phase 4E: reported water-source reference points, not safety assessments."""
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


class WaterTests(unittest.TestCase):
    def test_categories_and_independent_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            camp=replace(folder,'campgrounds',body(point()))
            water=replace(folder,'water-sources',body(point(water_type='tap',potability='reported_drinking',manager='Fixture',access='Unknown',seasonality='Seasonal'),point(water_type='spring',potability='reported_nonpotable'),point(water_type='well')))
            props=[f['properties'] for f in water['collection']['features']]
            self.assertEqual([p['potability'] for p in props],['reported_drinking','reported_nonpotable','unknown'])
            self.assertEqual(props[0]['seasonality'],'Seasonal')
            self.assertEqual(props[0]['access'],'Unknown')
            self.assertEqual(props[0]['manager'],'Fixture')
            self.assertEqual(snapshot(folder,'water-sources')['collection'],water['collection'])
            self.assertEqual(snapshot(folder,'campgrounds')['collection'],camp['collection'])
            self.assertFalse(water['live']);self.assertTrue(water['offline_available'])
            self.assertEqual(water['freshness'],'stale')

    def test_dates_and_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for days,expected in [(29,'dated'),(30,'stale'),(None,'unknown')]:
                date='' if days is None else (datetime.now(timezone.utc)-timedelta(days=days)).isoformat()
                d=replace(folder,'water-sources',body(point(),source_timestamp=date))
                self.assertEqual(d['freshness'],expected)
                self.assertEqual(d['collection']['features'][0]['properties']['water_type'],'unknown')
                self.assertEqual(d['collection']['features'][0]['properties']['potability'],'unknown')
            self.assertEqual(replace(folder,'campgrounds',body(point(),source_timestamp=(datetime.now(timezone.utc)-timedelta(days=31)).isoformat()))['freshness'],'dated')

    def test_reject_without_replacing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);replace(folder,'water-sources',body(point()))
            path=folder/'intelligence-water-sources.json';original=path.read_bytes()
            polygon={**point(),'geometry':{'type':'Polygon','coordinates':[[[0,0],[1,0],[1,1],[0,0]]]}}
            for feature in (polygon,point(potability=True),point(potability='safe'),point(potability=None),point(water_type=[]),point(water_type='riverbank'),point(seasonality='x'*161),point(access='bad\ntext')):
                with self.subTest(feature=feature),self.assertRaises(RequestValidationError):
                    replace(folder,'water-sources',body(feature))
                self.assertEqual(path.read_bytes(),original)
            for key in ('rights_confirmed','replace_confirmed'):
                with self.assertRaises(RequestValidationError):replace(folder,'water-sources',body(point(),**{key:False}))
                self.assertEqual(path.read_bytes(),original)

    def test_authenticated_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'local.sqlite3'),port=0)
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            def req(method='GET',suffix='',payload=None,auth=True):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Authorization':'Bearer '+server.admin_token} if auth else {}
                if payload is not None:headers['Content-Type']='application/json';payload=json.dumps(payload)
                try:
                    conn.request(method,'/api/maps/intelligence/water-sources'+suffix,payload,headers)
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
                (server.map_directory/'intelligence-water-sources.json').write_text('{}')
                self.assertEqual(req()[0],503)
            finally:server.shutdown();worker.join(5);server.server_close()
