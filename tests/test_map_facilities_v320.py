"""Phase 4G: source-reported facilities; never verified availability."""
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


class FacilityTests(unittest.TestCase):
    def test_metadata_and_independent_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            h = replace(folder, 'hospitals', body(point(operator='Fixture hospital', address='Fixture address', contact='Fixture phone', services='Reported outpatient', access='Reported restricted', status='Reported closed', verified=True)))
            s = replace(folder, 'emergency-shelters', body(point()))
            props = h['collection']['features'][0]['properties']
            self.assertEqual(props, {'name':'Synthetic fixture','operator':'Fixture hospital','address':'Fixture address','contact':'Fixture phone','services':'Reported outpatient','access':'Reported restricted','status':'Reported closed'})
            self.assertEqual(s['collection']['features'][0]['properties']['services'], '')
            self.assertEqual(snapshot(folder, 'hospitals')['collection'], h['collection'])
            self.assertEqual(snapshot(folder, 'emergency-shelters')['collection'], s['collection'])
            self.assertFalse(h['live']); self.assertFalse(s['live'])
            self.assertTrue(s['offline_available'])

    def test_freshness_by_layer(self):
        with tempfile.TemporaryDirectory() as tmp:
            for layer, hours in [('hospitals', 90*24), ('emergency-shelters', 24)]:
                for elapsed, expected in [(hours-1,'dated'),(hours,'stale'),(None,'unknown')]:
                    date = '' if elapsed is None else (datetime.now(timezone.utc)-timedelta(hours=elapsed)).isoformat()
                    self.assertEqual(replace(Path(tmp),layer,body(point(),source_timestamp=date))['freshness'],expected)

    def test_rejected_import_preserves_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for layer in ('hospitals','emergency-shelters'):
                replace(folder, layer, body(point()))
                path=folder/('intelligence-'+layer+'.json'); original=path.read_bytes()
                for feature in (line(), line('Polygon', [[[0,0],[1,0],[1,1],[0,0]]]), point(contact='x'*161), point(services='bad\ntext'), point(access=[]), point(operator=None)):
                    with self.subTest(layer=layer, feature=feature), self.assertRaises(RequestValidationError):
                        replace(folder,layer,body(feature))
                    self.assertEqual(path.read_bytes(),original)
                with self.assertRaises(RequestValidationError):
                    replace(folder,layer,body(point(),rights_confirmed=False))
                self.assertEqual(path.read_bytes(),original)

    def test_auth_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'local.sqlite3'),port=0)
            worker=threading.Thread(target=server.serve_forever,daemon=True); worker.start()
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
                for layer in ('hospitals','emergency-shelters'):
                    self.assertEqual(req(layer,auth=False)[0],401)
                    self.assertEqual(req(layer,'POST',body(point()),False)[0],401)
                    self.assertEqual(req(layer)[1]['state'],'empty')
                    self.assertEqual(req(layer,'POST',body(point()))[0],200)
                    self.assertEqual(req(layer)[1]['state'],'cached')
                    with server.map_lock: self.assertEqual(req(layer,'POST',body(point()))[0],409)
            finally: server.shutdown(); worker.join(5); server.server_close()
