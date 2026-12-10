"""Manual card exchange must never grant device trust or permissions."""
import http.client
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import threading
import unittest
from uuid import uuid4

from openrf.device_peers import change, listing, MAX_PEERS
from openrf.device_profile import change as create_profile
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


def card(**kw):
    return json.dumps(dict(kind='OPENRF_DEVICE_CARD', schema_version=1,
                           installation_id=str(uuid4()), name='Remote unit', role='field') | kw)


def enroll(text, **kw):
    return dict(action='enroll', confirmed=True, card=text) | kw


class PeerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'db'
        self.repo = Repository(self.path)

    def profile(self, repo):
        create_profile(repo, dict(action='create', confirmed=True, name='Local unit', role='base'))
        return listing(repo)['local_card']

    def test_exchange_persistence_and_removal(self):
        self.assertIsNone(listing(self.repo)['local_card'])
        other = Repository(self.path.with_name('other'))
        remote = self.profile(other)
        with self.assertRaises(RequestValidationError): change(self.repo, enroll(remote))
        own = self.profile(self.repo)
        self.assertEqual(set(json.loads(own)), {'kind','schema_version','installation_id','name','role'})
        r = change(self.repo, enroll(remote))
        peer = r['peers'][0]
        self.assertEqual(peer['installation_id'], json.loads(remote)['installation_id'])
        self.assertEqual(peer['state'], 'unverified')
        self.assertEqual(peer['permissions'], [])
        self.assertTrue(r['local_only'])
        for key in ('discovery_enabled','transport_enabled','trusted_pairing_enabled'):
            self.assertIs(r[key], False)
        self.assertEqual(listing(Repository(self.path)), r)
        self.assertEqual(listing(other)['peers'], [])
        for text in (own,remote,card(installation_id=peer['installation_id'],name='Imposter')):
            with self.assertRaises(RequestValidationError): change(self.repo, enroll(text))
        self.assertEqual(listing(self.repo), r)
        removal = dict(action='remove', confirmed=True, installation_id=peer['installation_id'])
        with self.assertRaises(RequestValidationError): change(self.repo, removal | {'confirmed': False})
        self.assertEqual(change(self.repo, removal)['peers'], [])
        with self.assertRaises(RequestValidationError): change(self.repo, removal)

    def test_validation_and_forged_trust(self):
        self.profile(self.repo)
        good = card()
        for text in (None, '', 'x'*1025, '[1]', '{', good.replace('"kind":', '"kind":"duplicate","kind":'),
                     card(schema_version=True),card(installation_id='bad'),card(name='<script>'),card(name='a\u202eb'),
                     card(role=[]),card(permissions=['read']),card(state='trusted'),card(endpoint='https://example.com')):
            with self.subTest(text=text), self.assertRaises(RequestValidationError): change(self.repo,enroll(text))
        for body in (enroll(good,confirmed=1),enroll(good,paired=True),enroll(good,action=[]),{'action':'remove','confirmed':True,'installation_id':None}):
            with self.assertRaises(RequestValidationError): change(self.repo,body)
        self.assertEqual(listing(self.repo)['peers'],[])

    def test_capacity_concurrency_and_migration(self):
        own = self.profile(self.repo)
        with self.repo._connect() as db:
            db.execute('DROP TABLE ecosystem_peers')
            db.execute("INSERT INTO sessions(name,started_at,status) VALUES('keep','2026-01-01','COMPLETED')")
        other = Repository(self.path)
        self.assertEqual(listing(other)['local_card'], own)
        with other._connect() as db:
            self.assertEqual(db.execute('SELECT name FROM sessions').fetchone()[0], 'keep')
        for _ in range(MAX_PEERS-1): change(self.repo,enroll(card()))
        def attempt(repo):
            try: change(repo,enroll(card()));return True
            except RequestValidationError: return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(attempt,[self.repo,other])),1)
        self.assertEqual(len(listing(other)['peers']), MAX_PEERS)

    def test_private_http(self):
        self.profile(self.repo)
        server = create_server(self.repo,port=0,require_auth=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def req(method,payload=None,auth=True,cross=False,query=''):
            headers={'Content-Type':'application/json'}
            if auth: headers['Authorization']='Bearer '+server.admin_token
            if cross: headers['Sec-Fetch-Site']='cross-site'
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                conn.request(method,'/api/device/peers'+query,json.dumps(payload) if payload is not None else None,headers)
                response=conn.getresponse(); raw=response.read()
                return response.status,response.getheader('Cache-Control'),json.loads(raw) if response.status==200 else None
            finally: conn.close()
        try:
            self.assertEqual(req('GET',auth=False)[0],401)
            self.assertEqual(req('POST',enroll(card()),auth=False)[0],401)
            self.assertEqual(req('POST',enroll(card()),cross=True)[0],403)
            self.assertEqual(req('GET',query='?discover=1')[0],400)
            self.assertEqual(req('POST',enroll(card()),query='?trust=1')[0],400)
            self.assertEqual(req('POST',enroll(card(),trusted=True))[0],400)
            code,cache,result=req('POST',enroll(card()))
            self.assertEqual(code,200);self.assertIn('no-store',cache)
            self.assertEqual(req('GET')[2],result)
            self.assertEqual(result['peers'][0]['permissions'],[])
        finally: server.shutdown();thread.join(5);server.server_close()
