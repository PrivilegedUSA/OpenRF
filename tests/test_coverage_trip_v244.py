import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from openrf.coverage_trip import route_states, trip_plan, boundaries
from openrf.coverage_downloads import NAMES
from openrf.server import create_server
from openrf.storage import Repository

class TripCoverageTests(unittest.TestCase):
    def test_geography_and_intermediate_states(self):
        self.assertEqual(set(boundaries()),set(NAMES))
        self.assertEqual(route_states([[-121.49,38.58],[-119.81,39.53]]),['06','32'])
        self.assertEqual(route_states([[-121.49,38.58],[-121.47,38.59]]),['06'])
        self.assertEqual(route_states([[-104.99,39.74],[-94.58,39.1]]),['08','20','29'])
        self.assertEqual(route_states([[-118.24,34.05],[-115.14,36.17],[-112.07,33.45]]),['04','06','32'])
        self.assertEqual(route_states([[-157.85,21.31],[-157.9,21.32]]),['15'])
        self.assertEqual(route_states([[-149.9,61.2],[-149.91,61.22]]),['02'])
        self.assertIn('11',route_states([[-77.04,38.91],[-77.05,38.92]]))
        self.assertEqual(route_states([[0,0],[1,1]]),[])

    def test_bad_inputs(self):
        for points in (None,[],[[0,0]],[[0,0],[0,0]],[[0,0],[True,1]],[[0,0],[float('nan'),1]],[[179,10],[-179,10]],[[0,0],[0,91]],[[0,0]]*20001):
            with self.subTest(points=str(points)[:50]),self.assertRaises(ValueError):route_states(points)

    def test_plan_only_missing_published_downloads(self):
        offer={'bytes':123,'download_bytes':123,'sha256':'a'*64}
        rows=[dict(state='06',status='active',offer=offer),dict(state='32',status='missing',offer=offer),dict(state='04',status='inactive',offer=offer)]
        inv=dict(states=rows,downloads_enabled=True,free_bytes=1000)
        points=[[-118.24,34.05],[-115.14,36.17],[-112.07,33.45]]
        result=trip_plan(points,inv)
        self.assertEqual((result['active_count'],result['missing_count'],result['review_count'],result['ready_count'],result['download_bytes']),(1,1,1,1,123))
        self.assertTrue(result['read_only']);self.assertFalse(result['external_requests'])
        inv['downloads_enabled']=False
        self.assertEqual(trip_plan(points,inv)['ready_count'],0)

    def test_local_http_route_plan(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict('os.environ',{'OPENRF_COVERAGE_CATALOG':'','OPENRF_COVERAGE_BASE_URL':''}):
            server=create_server(Repository(Path(tmp)/'main.sqlite'),port=0, require_auth=False)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                def request(path,body=None,host=None):
                    c=HTTPConnection('127.0.0.1',server.server_address[1],timeout=10)
                    h={'Content-Type':'application/json'}
                    if host:h['Host']=host
                    c.request('POST' if body is not None else 'GET',path,body=json.dumps(body) if body is not None else None,headers=h)
                    r=c.getresponse();out=r.status,r.read();c.close();return out
                path='/api/cellular/coverage/downloads/trip-plan';body={'points':[[-121.49,38.58],[-119.81,39.53]]}
                code,data=request(path,body);self.assertEqual(code,200);out=json.loads(data)
                self.assertEqual([r['state'] for r in out['states']],['06','32']);self.assertEqual(out['ready_count'],0)
                self.assertFalse((Path(tmp)/'fcc-coverage').exists())
                self.assertEqual(request(path,{'points':[]})[0],400)
                self.assertEqual(request(path,body,host='evil.example')[0],403)
                self.assertEqual(request('/static/coverage-trip.js')[0],200)
            finally:server.shutdown();server.server_close();thread.join(3)
