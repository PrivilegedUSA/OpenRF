import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch
from openrf.animal_tracking import history, positions, profiles
from openrf.storage import Repository
from openrf.request_errors import RequestValidationError
from test_animal_positions_v3102 import STAMP, SCOPE, BODY, packet


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'db'; self.repo = Repository(self.path)
        self.clock = patch('openrf.animal_tracking.history.now_ms', return_value=STAMP*1000+1000)
        self.time = self.clock.start(); self.addCleanup(self.clock.stop)
        with patch('openrf.animal_tracking.profiles.now_iso', return_value=datetime.fromtimestamp(STAMP, timezone.utc).isoformat()):
            self.animal = profiles.change(self.repo, BODY)['profiles'][0]

    def settings(self, enabled=True, days=7):
        p = profiles.listing(self.repo)['history_policy']
        return history.operate(self.repo, dict(action='settings', confirm=True, enabled=enabled, days=days, generation=p['generation']))

    def ingest(self, sec, lat=380000000):
        p = packet(STAMP+sec); p['decoded']['position']['latitudeI'] = lat
        return positions.ingest(self.repo, SCOPE, p, received_ms=(STAMP+sec+1)*1000)

    def review(self, action='review'):
        return history.operate(self.repo, dict(action=action, animal_id=self.animal['id']))

    def test_opt_in_restart_conflict_and_clear(self):
        self.assertFalse(profiles.listing(self.repo)['history_policy']['enabled'])
        self.ingest(1); self.settings(); self.ingest(2); self.ingest(3)
        self.time.return_value = (STAMP+10)*1000
        self.assertEqual(self.ingest(2,390000000), 'OLDER')
        self.assertEqual(self.ingest(3), 'DUPLICATE')
        self.repo = Repository(self.path)
        fixes = self.review()['fixes']; self.assertEqual(len(fixes),2)
        self.assertEqual(fixes[0]['state'],'CONFLICT'); self.assertIsNone(fixes[0]['latitude'])
        self.assertEqual(fixes[1]['state'],'HISTORICAL')
        self.settings(False); self.ingest(11); self.time.return_value=(STAMP+13)*1000
        self.assertEqual(len(self.review('export')['fixes']),2)
        history.operate(self.repo, dict(action='clear',confirm=True,animal_id=self.animal['id']))
        self.assertEqual(self.review()['fixes'],[])
        self.assertIsNotNone(profiles.listing(self.repo)['profiles'][0]['latest_position'])

    def test_retention_and_reassignment(self):
        self.settings(); self.ingest(2); self.time.return_value=(STAMP+5)*1000
        with patch('openrf.animal_tracking.profiles.now_iso', return_value=datetime.fromtimestamp(STAMP+5, timezone.utc).isoformat()):
            profiles.change(self.repo, dict(BODY,action='update',id=self.animal['id'],revision=1,receiver_scope='',collar_id=''))
            profiles.change(self.repo, dict(BODY,action='update',id=self.animal['id'],revision=2))
        self.ingest(6); self.time.return_value=(STAMP+8)*1000
        self.assertEqual(len({x['assignment_id'] for x in self.review()['fixes']}),2)
        self.time.return_value=(STAMP+86420)*1000; self.settings(days=1)
        self.assertEqual(self.review()['fixes'],[])
        self.ingest(86421); self.time.return_value=(STAMP+86423)*1000
        self.assertEqual(len(self.review()['fixes']),1)
        profiles.change(self.repo,dict(action='delete',confirm=True,id=self.animal['id'],revision=3))
        with self.repo._connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM animal_history_fixes').fetchone()[0],0)

    def test_cap_validation_and_clock(self):
        self.settings()
        with patch.object(history,'MAX_ROWS',2):
            for n in (2,3,4): self.ingest(n)
        self.assertEqual(len(self.review()['fixes']),2)
        self.assertTrue(all(f['state']=='CLOCK_UNCERTAIN' for f in self.review()['fixes']))
        with self.assertRaises(RequestValidationError): history.operate(self.repo,dict(action='settings',confirm=True,enabled=True,days=31,generation=1))
        with self.assertRaises(RequestValidationError): history.operate(self.repo,dict(action='settings',confirm=True,enabled=True,days=7,generation=0))

    def test_http_private_history(self):
        import http.client
        import json
        import threading
        from openrf.server import create_server
        server = create_server(self.repo, port=0, require_auth=True)
        worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
        def req(body, *, auth=True, cross=False, query=''):
            conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            headers = {'Content-Type':'application/json'}
            if auth: headers['Authorization'] = 'Bearer '+server.admin_token
            if cross: headers['Sec-Fetch-Site'] = 'cross-site'
            try:
                conn.request('POST','/api/animals/history'+query,json.dumps(body),headers)
                response=conn.getresponse(); raw=response.read(); return response.status, json.loads(raw) if response.status==200 else None
            finally: conn.close()
        try:
            body=dict(action='review',animal_id=self.animal['id'])
            self.assertEqual(req(body,auth=False)[0],401)
            self.assertEqual(req(body,cross=True)[0],403)
            self.assertEqual(req(body,query='?x=1')[0],400)
            self.assertEqual(req(dict(body,extra=True))[0],400)
            status,data=req(body); self.assertEqual(status,200); self.assertEqual(data['fixes'],[])
        finally: server.shutdown(); server.server_close(); worker.join(5)
