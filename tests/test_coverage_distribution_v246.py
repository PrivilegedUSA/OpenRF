import hashlib
import json
from pathlib import Path
import tempfile
import threading
import unittest
from openrf import coverage_compact as c, coverage_downloads as d, coverage_transfer as t, coverage_distribution as pub
from test_coverage_compact_v232 import CompactTest
from test_coverage_transfer_v242 import Response

class DistributionTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name); self.src=root/'source';self.src.mkdir();self.out=root/'release';self.dest=root/'destination'
        CompactTest.fixture(self,self.src,'130077','att',[('892aa8458c7ffff',-121,38)])
        self.pack=c.optimize(self.src,'06',lambda _:None);c.set_active(self.src,'06',True,standalone=True)
        self.raw=self.pack.read_bytes();self.draft=pub.prepare(self.src,self.out,['06','32'],lambda _:None)
        self.row=self.draft['packs'][0]; self.offer=d.catalog(self.out/pub.DRAFT)[1]['06'];self.gz=(self.out/'objects'/self.row['download_sha256']/(self.pack.name+'.gz')).read_bytes()
        self.stop=threading.Event(); self.calls=[]
    def opener(self,req,timeout):
        self.calls.append(req); start=int(req.get_header('Range')[6:-1]) if req.get_header('Range') else 0
        return Response(self.gz[start:],206 if start else 200,{'Content-Length':str(len(self.gz)-start),**({'Content-Range':f'bytes {start}-{len(self.gz)-1}/{len(self.gz)}'} if start else {})})
    def fetch(self,offer=None,opener=None):
        return t.fetch_pack(self.dest,'06',offer or self.offer,'https://example.test/objects',self.stop,lambda *_:None,opener or self.opener)
    def test_prepare_deterministic_and_approval(self):
        self.assertEqual(len(self.draft['packs']),1);self.assertEqual(self.pack.read_bytes(),self.raw)
        self.assertEqual(pub.prepare(self.src,self.out,['06'],lambda _:None)['packs'],self.draft['packs'])
        self.assertFalse((self.out/pub.PUBLISHED).exists())
        with self.assertRaisesRegex(ValueError,'rights'):pub.approve(self.out)
        self.assertEqual(pub.approve(self.out,True)['format'],'openrf-coverage-distribution')
        with self.assertRaises(ValueError):pub.prepare(self.src,self.src/'nested',['06'])
    def test_compressed_resume_install(self):
        with self.assertRaises(OSError):self.fetch(opener=lambda *a,**k:Response(self.gz[:100],headers={'Content-Length':str(len(self.gz))}))
        self.assertEqual(self.fetch(),'installed');self.assertEqual(self.calls[-1].get_header('Range'),'bytes=100-');self.assertTrue(self.calls[-1].full_url.endswith('/'+self.row['download_sha256']+'/'+self.pack.name+'.gz'))
        self.assertEqual(c.compact_target(self.dest,'06').read_bytes(),self.raw);self.assertTrue(c.active_pack(self.dest,'06',[]))
    def test_bad_wire_and_expansion_limit(self):
        bad=bytearray(self.gz);bad[-1]^=1
        with self.assertRaisesRegex(ValueError,'checksum'):self.fetch(opener=lambda *a,**k:Response(bad))
        with self.assertRaisesRegex(ValueError,'exceeds'):self.fetch(dict(self.offer,bytes=10))
        self.assertFalse(c.compact_target(self.dest,'06').exists())
        self.assertEqual(self.fetch(),'installed')
    def test_catalog_fetch_atomic(self):
        pub.approve(self.out,True); raw=(self.out/pub.PUBLISHED).read_bytes(); target=self.dest/'catalog.json'
        self.assertEqual(pub.fetch_catalog('https://example.test',target,lambda *a,**k:Response(raw)),1)
        with self.assertRaises(ValueError):pub.fetch_catalog('https://example.test',target,lambda *a,**k:Response((self.out/pub.DRAFT).read_bytes()))
        self.assertEqual(target.read_bytes(),raw)
    def test_corrupt_publication_rejected(self):
        (self.out/'objects'/self.row['download_sha256']/(self.pack.name+'.gz')).write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError,'corrupt'):pub.approve(self.out,True)
        self.assertFalse((self.out/pub.PUBLISHED).exists())
    def test_upload_order_and_dry_run(self):
        pub.approve(self.out,True); calls=[]
        def runner(cmd,check):calls.append(cmd)
        args=(self.out,'a'*32,'coverage-test','openrf')
        commands=pub.upload(*args,runner=runner)
        self.assertEqual(calls,[]);self.assertEqual(len(commands),2)
        self.assertTrue(any('/objects/' in x for x in commands[0]));self.assertTrue(any(x.endswith('/catalog.json') for x in commands[1]))
        pub.upload(*args,execute=True,runner=runner);self.assertEqual(calls,commands)
        def fail(cmd,check):
            raise RuntimeError('upload failed')
        with self.assertRaises(RuntimeError):pub.upload(*args,execute=True,runner=fail)
