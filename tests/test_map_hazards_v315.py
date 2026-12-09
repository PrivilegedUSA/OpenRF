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


def feature(kind='Polygon', coordinates=None):
    return {'type':'Feature','properties':{'name':'TEST ONLY','status':'Fixture'},'geometry':{'type':kind,'coordinates':coordinates if coordinates is not None else [[[-120,38],[-119,38],[-119,39],[-120,38]]]}}


def body(features=None, **kw):
    return dict(geojson=json.dumps({'type':'FeatureCollection','features':[feature()] if features is None else features}),source='Fixture only',source_timestamp='2020-01-01T00:00:00Z',rights_confirmed=True,replace_confirmed=True)|kw


class Hazards(unittest.TestCase):
    def test_independent_cache_and_rejections(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            self.assertEqual(snapshot(folder,'wildfires')['state'],'empty')
            first=replace(folder,'wildfires',body([feature('Point',[-120,38]),feature()]))
            self.assertEqual(first['freshness'],'stale');self.assertFalse(first['live'])
            second=replace(folder,'evacuation',body(source_timestamp=''))
            self.assertEqual(second['freshness'],'unknown')
            for payload in [body([feature('Point',[0,0])]), body([feature(coordinates=[[[0,0],[1,0],[1,1],[0,1]]])]),body([feature(coordinates=[[[179,0],[-179,0],[-179,1],[179,0]]])]),body([feature(coordinates=[[[0,0],[1,0],[2,0],[0,0]]])]),body([feature(coordinates=[[[0,0],[1,0],[1,999],[0,0]]])]),body(rights_confirmed=False),body(source_timestamp='2999-01-01T00:00:00Z'),body(source_timestamp='2020-01-01'),body(geojson='['*2000),body(geojson='x'*524289)]:
                with self.assertRaises(RequestValidationError):replace(folder,'evacuation',payload)
            self.assertEqual(snapshot(folder,'evacuation')['collection'],second['collection'])
            self.assertEqual(snapshot(folder,'wildfires')['collection'],first['collection'])
            self.assertEqual(replace(folder,'wildfires',body([]))['collection']['features'],[])

    def test_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'local.sqlite3'),port=0)
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            def req(method,suffix='',payload=None,auth=True):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Authorization':'Bearer '+server.admin_token} if auth else {}
                if payload is not None:headers['Content-Type']='application/json';payload=json.dumps(payload)
                try:
                    conn.request(method,'/api/maps/intelligence/evacuation'+suffix,payload,headers)
                    res=conn.getresponse();raw=res.read();return res.status,json.loads(raw) if res.getheader('Content-Type','').startswith('application/json') else None
                finally:conn.close()
            try:
                self.assertEqual(req('GET',auth=False)[0],401)
                self.assertEqual(req('POST','/import',body(),False)[0],401)
                self.assertEqual(req('POST','/import',body(rights_confirmed=False))[0],400)
                self.assertEqual(req('POST','/import',body())[0],200)
                self.assertEqual(req('GET')[1]['state'],'cached')
                self.assertEqual(req('GET','?bad=1')[0],400)
                with server.map_lock:self.assertEqual(req('POST','/import',body())[0],409)
                (server.map_directory/'intelligence-evacuation.json').write_text('{}')
                self.assertEqual(req('GET')[0],503)
            finally:server.shutdown();worker.join(5);server.server_close()
