"""Selective journal copy, no transport or overwrite."""
import http.client
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from openrf import field_journal as journal
from openrf.device_peers import change, listing
from openrf.device_profile import change as profile
from openrf.device_sync import operate
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


class JournalSyncTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.a = Repository(Path(temp.name) / 'a.db')
        self.b = Repository(Path(temp.name) / 'b.db')
        for repo in (self.a, self.b):
            profile(repo, dict(action='create', confirmed=True, name='Test unit', role='field'))
        ac, bc = (listing(r)['local_card'] for r in (self.a, self.b))
        self.aid, self.bid = (json.loads(c)['installation_id'] for c in (ac, bc))
        for repo, card in ((self.a, bc), (self.b, ac)):
            change(repo, dict(action='enroll', confirmed=True, card=card))
        self.key = 'ab' * 32
        self.note = journal.create(self.a, dict(title='Field test', note='Test note 🌎', category='General', tags=['private-tag'], location=dict(source='manual', latitude=1, longitude=2)))

    def prepare(self, **kw):
        return operate(self.a, dict(action='prepare', confirmed=True, peer_id=self.bid, key=self.key, source_id=self.note['id'], revision=self.note['revision']) | kw)['envelope']

    def receive(self, envelope, action='preview', **kw):
        return operate(self.b, dict(action=action, confirmed=True, peer_id=self.aid, key=self.key, envelope=envelope) | kw)

    def test_copy_and_persistence(self):
        self.assertEqual(operate(self.a,dict(action='list',confirmed=True))['entries'], [dict(id=self.note['id'], revision=1,title='Field test')])
        envelope = self.prepare()
        self.assertNotIn(self.key, envelope)
        self.assertEqual(set(json.loads(envelope)['record']), {'title','note','category'})
        self.assertNotIn('private-tag', envelope)
        existing = journal.create(self.b,dict(title='Field test',note='Original',category='General',tags=[]))
        p = self.receive(envelope)
        self.assertFalse(p['already_imported'])
        self.assertEqual(len(journal.list_entries(self.b)['entries']),1)
        saved = self.receive(envelope,'import')['local_id']
        rows = {r['id']:r for r in journal.list_entries(Repository(self.b.path))['entries']}
        self.assertEqual(rows[existing['id']]['note'],'Original')
        self.assertEqual(rows[saved]['note'],self.note['note'])
        self.assertEqual(rows[saved]['tags'],['peer-import'])
        self.assertIsNone(rows[saved]['location'])
        self.assertTrue(self.receive(envelope)['already_imported'])
        self.assertEqual(operate(self.b,dict(action='list',confirmed=True))['entries'],[dict(id=existing['id'],revision=1,title='Field test')])
        journal.change(self.b,dict(id=saved,revision=1),delete=True)
        self.b=Repository(self.b.path)
        with self.assertRaises(RequestValidationError): self.receive(envelope,'import')
        journal.change(self.a,dict(id=self.note['id'],revision=1,title='Updated',note='New',category='General',tags=[]))
        with self.assertRaises(RequestValidationError): self.prepare()
        with self.assertRaises(RequestValidationError): self.receive(self.prepare(revision=2),'import')

    def test_tamper_and_validation(self):
        envelope=self.prepare()
        for bad in (json.dumps(json.loads(envelope)|{'source_id':99}),json.dumps(json.loads(envelope)|{'record':dict(title='altered',note='bad',category='General')}),envelope.replace('"kind":','"kind":"duplicate","kind":'),json.dumps(json.loads(envelope)|{'location':{}})):
            with self.assertRaises(RequestValidationError): self.receive(bad,'import')
        for kw in ({'key':'cd'*32},{'confirmed':False},{'peer_id':self.bid},{'extra':True}):
            with self.assertRaises(RequestValidationError): self.receive(envelope,'import',**kw)
        too_large=journal.create(self.a,dict(title='Large',note='é'*1024,category='General',tags=[]))
        with self.assertRaises(RequestValidationError): self.prepare(source_id=too_large['id'],revision=1)
        change(self.b,dict(action='remove',confirmed=True,installation_id=self.aid))
        with self.assertRaises(RequestValidationError): self.receive(envelope,'import')
        self.assertEqual(journal.list_entries(self.b)['entries'],[])

    def test_concurrent_duplicate(self):
        envelope=self.prepare()
        def attempt(_):
            try: return self.receive(envelope,'import')['status']
            except RequestValidationError: return 'rejected'
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sorted(pool.map(attempt,range(4))),['imported','rejected','rejected','rejected'])
        self.assertEqual(len(journal.list_entries(self.b)['entries']),1)

    def test_private_http(self):
        server=create_server(self.b,port=0,require_auth=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        body=dict(action='import',confirmed=True,peer_id=self.aid,key=self.key,envelope=self.prepare())
        def req(auth=True,cross=False,query=''):
            headers={'Content-Type':'application/json'}
            if auth: headers['Authorization']='Bearer '+server.admin_token
            if cross: headers['Sec-Fetch-Site']='cross-site'
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                conn.request('POST','/api/device/peer-journal'+query,json.dumps(body),headers)
                r=conn.getresponse();return r.status,r.getheader('Cache-Control'),r.read()
            finally: conn.close()
        try:
            self.assertEqual(req(auth=False)[0],401)
            self.assertEqual(req(cross=True)[0],403)
            self.assertEqual(req(query='?send=1')[0],400)
            status,cache,raw=req();self.assertEqual(status,200);self.assertIn('no-store',cache)
            self.assertNotIn(self.key.encode(),raw)
            self.assertEqual(json.loads(raw)['status'],'imported')
            self.assertEqual(req()[0],400)
        finally: server.shutdown();thread.join(5);server.server_close()
