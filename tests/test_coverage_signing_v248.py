import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from openrf import coverage_distribution as pub, coverage_signing as sig, coverage_downloads as downloads
from test_coverage_transfer_v242 import Response

@unittest.skipUnless(shutil.which('openssl'),'OpenSSL required for signed catalogs')
class SigningTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.root=Path(tmp.name)
        self.private=self.root/'private.pem';self.public=self.root/'public.pem'
        subprocess.run(['openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:2048','-out',str(self.private)],check=True,capture_output=True)
        subprocess.run(['openssl','pkey','-in',str(self.private),'-pubout','-out',str(self.public)],check=True,capture_output=True)
        import hashlib
        self.body=b'coverage wire test'; self.digest=hashlib.sha256(self.body).hexdigest()
        self.catalog=self.root/'catalog.json'; self.data=dict(format='openrf-coverage-distribution',version=1,publication='Operator-approved distribution',packs=[dict(state='06',file='fcc-06-shared.sqlite3',bytes=len(self.body),download_bytes=len(self.body),sha256=self.digest,vintage='2026-06-30',profiles=[{'carrier':'att'}])]); self.catalog.write_text(json.dumps(self.data))
        self.env=patch.dict(os.environ,{'OPENRF_COVERAGE_PUBLIC_KEY':str(self.public)});self.env.start();self.addCleanup(self.env.stop)
    def test_pin_rejects_unsigned_and_tampering(self):
        with self.assertRaisesRegex(ValueError,'signed'):downloads.catalog(self.catalog)
        pub.sign_catalog(self.root,self.private,self.public)
        self.assertTrue(sig.read(self.catalog)[1]); self.assertEqual(downloads.catalog(self.catalog)[1]['06']['sha256'],self.digest)
        env=json.loads(self.catalog.read_text()); payload=json.loads(base64.b64decode(env['payload']));payload['packs'][0]['bytes']+=1;env['payload']=base64.b64encode(json.dumps(payload).encode()).decode();self.catalog.write_text(json.dumps(env))
        with self.assertRaisesRegex(ValueError,'signature'):downloads.catalog(self.catalog)
    def test_fetch_preserves_previous_on_downgrade(self):
        pub.sign_catalog(self.root,self.private,self.public);raw=self.catalog.read_bytes();dest=self.root/'fetched.json'
        self.assertEqual(pub.fetch_catalog('https://example.test',dest,lambda *a,**k:Response(raw)),1)
        with self.assertRaises(ValueError):pub.fetch_catalog('https://example.test',dest,lambda *a,**k:Response(json.dumps(self.data).encode()))
        self.assertEqual(dest.read_bytes(),raw)
    def test_wrong_key_and_no_pin(self):
        pub.sign_catalog(self.root,self.private,self.public)
        with patch.dict(os.environ,{'OPENRF_COVERAGE_PUBLIC_KEY':''}):
            with self.assertRaisesRegex(ValueError,'pinned'):downloads.catalog(self.catalog)
        with self.assertRaises(ValueError):downloads.catalog(self.catalog, self.root/'wrong.pem')
    def test_audit_range_and_full_hash(self):
        pub.sign_catalog(self.root,self.private,self.public)
        def opener(req,timeout):
            self.assertTrue(req.full_url.endswith('/objects/'+self.digest+'/fcc-06-shared.sqlite3'))
            value=req.get_header('Range')
            if value:
                offset=int(value.split('=')[1].split('-')[0]);return Response(self.body[offset:offset+1],206,{'Content-Range':f'bytes {offset}-{offset}/{len(self.body)}'})
            return Response(self.body)
        self.assertEqual(pub.audit('https://example.test',self.catalog,True,opener,lambda _:None),1)
        with self.assertRaisesRegex(ValueError,'range'):pub.audit('https://example.test',self.catalog,False,lambda *a,**k:Response(self.body))
        def corrupt(req,timeout):return opener(req,timeout) if req.get_header('Range') else Response(b'x'*len(self.body))
        with self.assertRaisesRegex(ValueError,'checksum'):pub.audit('https://example.test',self.catalog,True,corrupt)
