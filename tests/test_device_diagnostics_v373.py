"""Read-only ecosystem inventory, with no remote reachability claims."""
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

from openrf.device_diagnostics import snapshot
from openrf.device_profile import change as profile
from openrf.device_peers import change, listing
from openrf.server import create_server
from openrf.storage import Repository


class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.repo = Repository(Path(temp.name) / 'local.db')
        self.other = Repository(Path(temp.name) / 'other.db')

    def enroll(self):
        for r in (self.repo, self.other):
            profile(r, dict(action='create',confirmed=True,name='Test field',role='field'))
        card=listing(self.other)['local_card']
        change(self.repo,dict(action='enroll',confirmed=True,card=card))
        return json.loads(card)['installation_id']

    def test_empty_no_mutation_or_network(self):
        with patch('socket.create_connection', side_effect=AssertionError('unexpected network')):
            r=snapshot(self.repo)
        self.assertIsNone(r['profile']);self.assertEqual(r['peers'],[])
        self.assertEqual(r['journal_imports'],0);self.assertEqual(r['sensor_reports'],0)
        for key in ('network_probed','hardware_verified','discovery_enabled','trusted_pairing_enabled','transport_enabled'):
            self.assertIs(r[key],False)
        self.assertIsNone(listing(self.repo)['local_card'])

    def test_history_counts_and_removed_peer(self):
        peer=self.enroll(); unknown=str(uuid4()); t='2025-01-01T00:00:00Z'; later='2025-01-02T00:00:00Z'
        with self.repo._connect() as db:
            db.executemany('INSERT INTO ecosystem_journal_imports VALUES(?,?,?,?,?)',[(peer,1,1,99,t),(peer,2,1,100,later),(unknown,1,1,101,t)])
            db.executemany('INSERT INTO ecosystem_sensor_reports VALUES(?,?,?,?)',[(peer,1,'{"private":"secret"}',t),(unknown,1,'{}',later)])
        r=snapshot(self.repo); p=r['peers'][0]
        self.assertEqual((r['journal_imports'],r['sensor_reports']),(3,2))
        self.assertEqual((p['journal_imports'],p['sensor_reports']),(2,1))
        self.assertEqual(p['last_journal_import_utc'],later);self.assertEqual(p['last_sensor_import_utc'],t)
        self.assertEqual((p['connection'],p['state'],p['permissions']),('unknown','unverified',[]))
        self.assertEqual((r['unenrolled_journal_imports'],r['unenrolled_sensor_reports']),(1,1))
        self.assertNotIn('secret',json.dumps(r));self.assertNotIn(unknown,json.dumps(r))
        change(self.repo,dict(action='remove',confirmed=True,installation_id=peer))
        r=snapshot(Repository(self.repo.path));self.assertEqual(r['peers'],[])
        self.assertEqual((r['unenrolled_journal_imports'],r['unenrolled_sensor_reports']),(3,2))
        self.assertNotIn(peer,json.dumps(r))

    def test_empty_enrolled_peer(self):
        peer=self.enroll();r=snapshot(self.repo);p=r['peers'][0]
        self.assertEqual(p['installation_id'],peer);self.assertIsNone(p['last_sensor_import_utc']);self.assertIsNone(p['last_journal_import_utc'])
        self.assertEqual(p['connection'],'unknown');self.assertEqual(p['journal_imports'],0)
        self.assertEqual(r['peer_capacity'],32);self.assertEqual(r['journal_capacity'],1024);self.assertEqual(r['sensor_capacity'],128)

    def test_private_get_only(self):
        self.enroll();server=create_server(self.repo,port=0,require_auth=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def req(auth=True,cross=False,query='',method='GET'):
            headers={'Authorization':'Bearer '+server.admin_token} if auth else {}
            if cross:headers['Sec-Fetch-Site']='cross-site'
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                conn.request(method,'/api/device/ecosystem-diagnostics'+query,headers=headers)
                r=conn.getresponse();return r.status,r.getheader('Cache-Control'),r.read()
            finally:conn.close()
        try:
            self.assertEqual(req(False)[0],401);self.assertEqual(req(cross=True)[0],403);self.assertEqual(req(query='?probe=1')[0],400)
            status,cache,raw=req();self.assertEqual(status,200);self.assertIn('no-store',cache)
            self.assertFalse(json.loads(raw)['network_probed']);self.assertNotEqual(req(method='POST')[0],200)
        finally:server.shutdown();thread.join(5);server.server_close()
