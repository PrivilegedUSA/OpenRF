"""Phase 9E: adversarial schema, storage and actual HTTP recovery checks."""
import base64
import json
import os
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

from openrf import vault_crypto as crypto, vault_records as records
from openrf.personal_vault import PersonalVault, MARKER, FILENAME, MAX_SIZE
from openrf.server import create_server
from openrf.storage import Repository

PASSWORD = 'disposable security test passphrase'


class SchemaTests(unittest.TestCase):
    def test_strict_json(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":{"b":1,"b":2}}', b'{"a":NaN}',
                    b'{"a":Infinity}', '{}'.encode('utf-16'), b'\xff'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                records.strict_json(raw)
        self.assertEqual(records.strict_json(b'{"a":1}'), {'a':1})

    def test_authenticated_schema_rejections(self):
        item = {'id':'a'*32,'kind':'note','title':'example','content':'test'}
        for raw in (b'{"format":0,"format":1,"records":[]}', b'{"format":true,"records":[]}',
                    json.dumps({'format':1,'records':[item,item]}).encode(),
                    json.dumps({'format':1,'records':[{**item,'content':'\ud800'}]}).encode(),
                    json.dumps({'format':1,'records':[{**item,'kind':'document','content':'Zh=='}]}).encode(),
                    b'['*1200+b']'*1200):
            with self.subTest(raw=raw[:100]), self.assertRaises(ValueError):
                records.decode(raw, MARKER)
        self.assertEqual(records.decode(records.encode([item]), MARKER), [item])


@unittest.skipUnless(crypto.available(), 'Optional crypto backend missing')
class HardeningTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.now = 100

    def call(self, vault, action, **fields):
        self.now += 6
        return vault.change({'action':action,'confirmed':True,'passphrase':PASSWORD,**fields})

    def test_hardlink_fifo_and_directory_permissions(self):
        v = PersonalVault(self.root/'db', clock=lambda:self.now)
        self.call(v,'create')
        path = self.root/v.dirname/FILENAME
        link = self.root/'second-copy'
        os.link(path,link)
        self.assertEqual(v.status()['state'],'unavailable')
        link.unlink()
        self.call(v,'unlock')
        path.parent.chmod(0o755)
        self.assertEqual(v.status()['state'],'unavailable')
        path.parent.chmod(0o700)
        self.assertEqual(v.status()['state'],'locked')
        raw = path.read_bytes()
        path.unlink(); os.mkfifo(path,0o600)
        self.assertEqual(v.status()['state'],'unavailable')
        with self.assertRaises(ValueError): self.call(v,'create')
        path.unlink(); path.write_bytes(raw); path.chmod(0o600)
        self.assertEqual(self.call(v,'unlock')['state'],'unlocked')

    def test_near_capacity_http_recovery(self):
        # Five full documents and a sixth sized to just below the serialized cap.
        def doc(i, size):
            return {'id':f'{i:032x}','kind':'document','title':'disposable document',
                    'content':base64.b64encode(b'x'*size).decode('ascii')}
        items = [doc(i, records.MAX_DOCUMENT) for i in range(5)]
        lo, hi = 1, records.MAX_DOCUMENT
        while lo < hi:
            n = (lo+hi+1)//2
            try: records.encode(items+[doc(5,n)])
            except ValueError: hi=n-1
            else: lo=n
        items.append(doc(5,lo))
        payload = records.encode(items)
        self.assertGreater(len(payload),records.MAX_TOTAL-8)
        ciphertext = crypto.seal(payload,PASSWORD)
        self.assertGreater(len(ciphertext),MAX_SIZE-8)
        server = create_server(Repository(self.root/'http.db'),port=0,require_auth=True)
        server.personal_vault.clock=lambda:self.now
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        def request(raw, auth=True, extra=None, declared_length=None):
            self.now += 6
            c=HTTPConnection('127.0.0.1',server.server_port,timeout=10)
            h={'Content-Type':'application/json',**(extra or {})}
            if auth:h['Authorization']='Bearer '+server.admin_token
            try:
                if declared_length is not None:
                    c.putrequest('POST','/api/vault')
                    for key,value in h.items(): c.putheader(key,value)
                    c.putheader('Content-Length',str(declared_length));c.endheaders()
                else: c.request('POST','/api/vault',raw,h)
                r=c.getresponse();return r.status,r.getheader('Cache-Control'),r.read()
            finally:c.close()
        def send(action, **fields):
            return request(json.dumps({'action':action,'confirmed':True,'passphrase':PASSWORD,**fields}))
        try:
            for raw in ('{"action":"lock","action":"create","confirmed":true}', '{"action":{},"confirmed":true}', '{"action":"restore","confirmed":true,"backup":NaN}'):
                code,cache,_=request(raw)
                self.assertEqual((code,cache),(400,'no-store'))
            self.assertEqual(request('',declared_length=768*1024+1)[:2],(400,'no-store'))
            self.assertEqual(server.personal_vault.status()['state'],'missing')
            encoded=base64.b64encode(ciphertext).decode('ascii')
            raw=json.dumps({'action':'restore','confirmed':True,'passphrase':PASSWORD,'backup':encoded})
            self.assertEqual(request('',auth=False,declared_length=len(raw))[0],401)
            self.assertEqual(request('',extra={'Sec-Fetch-Site':'cross-site'},declared_length=len(raw))[0],403)
            code,cache,body=request(raw)
            self.assertEqual((code,cache),(200,'no-store'))
            self.assertTrue(json.loads(body)['restored'])
            self.assertEqual(send('unlock')[0],200)
            code,cache,body=send('backup')
            self.assertEqual((code,cache),(200,'no-store'))
            self.assertEqual(crypto.unseal(base64.b64decode(json.loads(body)['backup']),PASSWORD),payload)
            self.assertEqual(server.personal_vault.status()['state'],'locked')
            self.assertEqual(request(raw)[0],400)
        finally:server.shutdown();thread.join(5);server.server_close()

    def test_ambiguous_authenticated_backup_rejected(self):
        v=PersonalVault(self.root/'db',clock=lambda:self.now)
        raw=crypto.seal(b'{"format":0,"format":1,"records":[]}',PASSWORD)
        with self.assertRaises(ValueError):self.call(v,'restore',backup=base64.b64encode(raw).decode('ascii'))
        self.assertEqual(v.status()['state'],'missing')
