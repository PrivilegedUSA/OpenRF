"""Phase 4D independent local land references and private API."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from datetime import datetime, timezone, timedelta

from openrf.map_hazards import replace, snapshot
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


def feature(kind, coords, **props):
    return {'type':'Feature','geometry':{'type':kind,'coordinates':coords},
            'properties':{'name':'Synthetic fixture only',**props}}


def land(**props):
    return feature('Polygon', [[[0,0],[1,0],[1,1],[0,0]]], **props)


def camp(**props):
    return feature('Point', [0,0], **props)


def body(*features, **overrides):
    return {'geojson':json.dumps({'type':'FeatureCollection','features':list(features)}),
            'source':'Fixture only','source_timestamp':'2020-01-01T00:00:00Z',
            'rights_confirmed':True,'replace_confirmed':True,**overrides}


class LandCampTests(unittest.TestCase):
    def test_roundtrip_and_age(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            date=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat()
            a=replace(folder,'public-lands',body(land(manager='Fixture manager',designation='Fixture forest',access='Unknown'),source_timestamp=date))
            b=replace(folder,'campgrounds',body(camp(camping_type='Fixture tent',access='Reported closed'),camp(),source_timestamp=''))
            self.assertEqual(a['freshness'],'dated')
            self.assertEqual(b['freshness'],'unknown')
            self.assertFalse(a['live'])
            self.assertTrue(b['offline_available'])
            self.assertEqual(a['collection']['features'][0]['properties']['designation'],'Fixture forest')
            self.assertEqual(b['collection']['features'][1]['properties']['access'],'')
            self.assertEqual(snapshot(folder,'public-lands')['collection'],a['collection'])
            self.assertEqual(snapshot(folder,'campgrounds')['collection'],b['collection'])
            self.assertEqual(snapshot(folder,'floods')['state'],'empty')
            self.assertEqual(replace(folder,'public-lands',body(land()))['freshness'],'stale')
            self.assertEqual(replace(folder,'wildfires',body(land(),source_timestamp=date))['freshness'],'stale')

    def test_invalid_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for layer, valid, invalid in [('public-lands',land(),[camp(),land(manager=[]),land(designation='x'*161)]),('campgrounds',camp(),[land(),camp(access=False),camp(camping_type='bad\ntext'),feature('Point',[0,90])])]:
                replace(folder,layer,body(valid))
                path=folder/('intelligence-'+layer+'.json');old=path.read_bytes()
                for f in invalid:
                    with self.subTest(layer=layer,feature=f),self.assertRaises(RequestValidationError):
                        replace(folder,layer,body(f))
                    self.assertEqual(path.read_bytes(),old)
                for key in ('rights_confirmed','replace_confirmed'):
                    with self.assertRaises(RequestValidationError):replace(folder,layer,body(valid,**{key:False}))
                    self.assertEqual(path.read_bytes(),old)

    def test_multipolygon(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=feature('MultiPolygon',[land()['geometry']['coordinates'],[[[2,2],[3,2],[3,3],[2,2]]]])
            self.assertEqual(replace(Path(tmp),'public-lands',body(f))['collection']['features'][0]['geometry']['type'],'MultiPolygon')

    def test_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'local.sqlite3'),port=0)
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            def req(layer,method='GET',suffix='',payload=None,auth=True):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Authorization':'Bearer '+server.admin_token} if auth else {}
                if payload is not None:headers['Content-Type']='application/json';payload=json.dumps(payload)
                try:
                    conn.request(method,'/api/maps/intelligence/'+layer+suffix,payload,headers)
                    res=conn.getresponse();raw=res.read()
                    return res.status,json.loads(raw) if res.getheader('Content-Type','').startswith('application/json') else None
                finally:conn.close()
            try:
                for layer,f in [('public-lands',land()),('campgrounds',camp())]:
                    self.assertEqual(req(layer,auth=False)[0],401)
                    self.assertEqual(req(layer,'POST','/import',body(f),False)[0],401)
                    self.assertEqual(req(layer)[1]['state'],'empty')
                    self.assertEqual(req(layer,'POST','/import',body(f))[0],200)
                    self.assertEqual(req(layer)[1]['state'],'cached')
                    self.assertEqual(req(layer,suffix='?bad=1')[0],400)
                    with server.map_lock:self.assertEqual(req(layer,'POST','/import',body(f))[0],409)
                    (server.map_directory/('intelligence-'+layer+'.json')).write_text('{}')
                    self.assertEqual(req(layer)[0],503)
            finally:server.shutdown();worker.join(5);server.server_close()
