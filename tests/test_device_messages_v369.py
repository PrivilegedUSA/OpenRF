"""Offline two-installation envelope tests: no trust, text storage or transport."""
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from uuid import uuid4

from openrf.device_messages import operate, _tag
from openrf.device_diagnostics import snapshot
from openrf.device_peers import change, listing
from openrf.device_profile import change as profile
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


class PeerTextTests(unittest.TestCase):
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
        self.key = 'ab' * 32  # deterministic fixture only, never a production key

    def prepare(self, **kw):
        return dict(action='prepare', confirmed=True, peer_id=self.bid, key=self.key, text='Hello 🌎') | kw

    def verify(self, envelope, **kw):
        return dict(action='verify', confirmed=True, peer_id=self.aid, key=self.key, envelope=envelope) | kw

    def test_exchange_no_state_change(self):
        before = listing(self.b)
        prepared = operate(self.a, self.prepare())
        envelope = prepared['envelope']
        self.assertNotIn(self.key, envelope)
        result = operate(self.b, self.verify(envelope))
        self.assertEqual(result['status'], 'key_verified')
        self.assertEqual(result['text'], 'Hello 🌎')
        for k in ('encrypted','trust_granted','transmitted','stored'):
            self.assertIs(result[k], False)
        self.assertEqual(listing(self.b), before)
        self.assertIs(result['replay_checked'], True)
        with self.assertRaises(RequestValidationError):
            operate(self.b, self.verify(envelope))
        self.assertNotEqual(operate(self.a, self.prepare())['envelope'], envelope)

    def test_tampering_and_binding(self):
        envelope = operate(self.a, self.prepare())['envelope']
        for field, value in [('text','altered'),('sender',str(uuid4())),('recipient',self.aid),('nonce','0'*32),('created_unix',0),('tag','0'*64)]:
            with self.subTest(field=field), self.assertRaises(RequestValidationError):
                operate(self.b, self.verify(json.dumps(json.loads(envelope) | {field:value})))
        with self.assertRaises(RequestValidationError): operate(self.b, self.verify(envelope,key='cd'*32))
        with self.assertRaises(RequestValidationError): operate(self.a, self.verify(envelope,peer_id=self.bid))
        change(self.b, dict(action='remove', confirmed=True, installation_id=self.aid))
        with self.assertRaises(RequestValidationError): operate(self.b, self.verify(envelope))

    def test_validation(self):
        self.assertEqual(operate(self.a, self.prepare(text='é'*256))['status'],'prepared')
        for body in (self.prepare(text='é'*257),self.prepare(text='\ud800'),self.prepare(text='\x00'),self.prepare(text=' '),self.prepare(key='0'*64),self.prepare(key='short'),self.prepare(confirmed=1),self.prepare(action=[]),self.prepare(peer_id=self.aid),self.prepare(extra=True)):
            with self.subTest(body=body), self.assertRaises(RequestValidationError): operate(self.a,body)
        envelope=operate(self.a,self.prepare())['envelope']
        for bad in ('[1]','{','x'*8193,envelope.replace('"kind":','"kind":"duplicate","kind":'),json.dumps(json.loads(envelope)|{'trust':True})):
            with self.assertRaises(RequestValidationError): operate(self.b,self.verify(bad))

    def test_replay_after_restart_and_reenrollment(self):
        raw = operate(self.a, self.prepare())['envelope']
        operate(self.b, self.verify(raw))
        self.b = Repository(self.b.path)
        change(self.b, dict(action='remove', confirmed=True, installation_id=self.aid))
        change(self.b, dict(action='enroll', confirmed=True, card=listing(self.a)['local_card']))
        with self.assertRaises(RequestValidationError):
            operate(self.b, self.verify(raw))
        # Only metadata is retained, not the text, key or tag.
        with self.b._connect() as db:
            rows = [dict(r) for r in db.execute('SELECT * FROM ecosystem_text_verifications')]
        self.assertEqual(rows, [dict(sender=self.aid, nonce=json.loads(raw)['nonce'])])
        self.assertEqual(snapshot(self.b)['text_verifications'], 1)

    def test_concurrent_verification_and_capacity(self):
        raw = operate(self.a, self.prepare())['envelope']
        def attempt(_):
            try:
                return operate(Repository(self.b.path), self.verify(raw))['status']
            except RequestValidationError:
                return 'rejected'
        with ThreadPoolExecutor(max_workers=4) as pool:
            statuses = list(pool.map(attempt, range(4)))
        self.assertEqual(statuses.count('key_verified'), 1)
        self.assertEqual(statuses.count('rejected'), 3)
        fresh = operate(self.a, self.prepare())['envelope']
        with patch('openrf.device_messages.MAX_VERIFICATIONS', 1):
            with self.assertRaisesRegex(RequestValidationError, 'history full'):
                operate(self.b, self.verify(fresh))
        self.assertEqual(snapshot(self.b)['text_verifications'], 1)
        self.assertEqual(operate(self.b, self.verify(fresh))['status'], 'key_verified')

    def test_authentication_failure_does_not_consume_nonce(self):
        raw = operate(self.a, self.prepare())['envelope']
        with self.assertRaises(RequestValidationError):
            operate(self.b, self.verify(raw, key='cd'*32))
        self.assertEqual(snapshot(self.b)['text_verifications'], 0)
        self.assertEqual(operate(self.b, self.verify(raw))['status'], 'key_verified')
        # Even a correctly authenticated different payload with the same nonce is refused.
        changed = json.loads(raw); changed.pop('tag'); changed['text'] = 'Different'
        changed['tag'] = _tag(bytes.fromhex(self.key), changed)
        with self.assertRaisesRegex(RequestValidationError, 'already verified'):
            operate(self.b, self.verify(json.dumps(changed)))

    def test_additive_migration_and_no_freshness_claim(self):
        with self.b._connect() as db:
            db.execute('DROP TABLE ecosystem_text_verifications')
        before = listing(self.b)
        self.b = Repository(self.b.path)
        self.assertEqual(listing(self.b), before)
        with patch('openrf.device_messages.time.time', return_value=0):
            raw = operate(self.a, self.prepare())['envelope']
        r = operate(self.b, self.verify(raw))
        self.assertEqual(r['created_unix'], 0)  # Sender time is not a freshness check.
        self.assertTrue(r['replay_checked'])

    def test_private_http(self):
        server=create_server(self.a,port=0,require_auth=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def req(body,auth=True,cross=False,query=''):
            headers={'Content-Type':'application/json'}
            if auth: headers['Authorization']='Bearer '+server.admin_token
            if cross: headers['Sec-Fetch-Site']='cross-site'
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                conn.request('POST','/api/device/peer-text'+query,json.dumps(body),headers)
                r=conn.getresponse();raw=r.read();return r.status,r.getheader('Cache-Control'),raw
            finally: conn.close()
        try:
            self.assertEqual(req(self.prepare(),auth=False)[0],401)
            self.assertEqual(req(self.prepare(),cross=True)[0],403)
            self.assertEqual(req(self.prepare(),query='?send=1')[0],400)
            code,cache,raw=req(self.prepare());self.assertEqual(code,200);self.assertIn('no-store',cache)
            self.assertNotIn(self.key.encode(),raw)
            self.assertEqual(operate(self.b,self.verify(json.loads(raw)['envelope']))['status'],'key_verified')
        finally: server.shutdown();thread.join(5);server.server_close()
