import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from http.client import HTTPConnection
from openrf import coverage_compact as c, coverage_downloads as d, coverage_transfer as t
from openrf.server import create_server
from openrf.storage import Repository
import test_coverage_compact_v232 as fixtures


class Response(io.BytesIO):
    def __init__(self,body,status=200,headers=None):
        super().__init__(body); self.status=status; self.headers=headers or {'Content-Length':str(len(body))}


class TransferTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.dest=self.root/'target'; self.source=self.root/'source';self.source.mkdir()
        fixtures.CompactTest.fixture(self,self.source,'130077','att',[('892aa8458c7ffff',-121,38)])
        self.pack=c.optimize(self.source,'06',lambda _:None);self.raw=self.pack.read_bytes();meta=c.manifest(self.pack)
        self.offer=dict(bytes=len(self.raw),download_bytes=len(self.raw),sha256=hashlib.sha256(self.raw).hexdigest(),vintage=meta['vintage'],filing=meta['filing'],carriers=['att'])
        self.base='https://example.test/coverage';self.stop=threading.Event();self.calls=[]
    def opener(self,req,timeout):
        self.calls.append(req)
        range_=req.get_header('Range');start=int(range_[6:-1]) if range_ else 0
        return Response(self.raw[start:],206 if start else 200,{'Content-Length':str(len(self.raw)-start),**({'Content-Range':f'bytes {start}-{len(self.raw)-1}/{len(self.raw)}'} if start else {})})
    def fetch(self,opener=None,report=lambda *_:None,offer=None):
        return t.fetch_pack(self.dest,'06',offer or self.offer,self.base,self.stop,report,opener or self.opener)
    def staged(self):
        return c.compact_target(c.compact_target(self.dest,'06').parent/'.downloads'/('06-'+self.offer['sha256']),'06')
    def test_pause_resume_and_activate(self):
        # Stop after a real partial download (truncate the first response body to force retry).
        def partial(req,timeout):return Response(self.raw[:10000],200,{'Content-Length':str(len(self.raw))})
        with self.assertRaises(OSError):self.fetch(partial)
        self.assertEqual(self.staged().stat().st_size,10000)
        self.stop.set()
        with self.assertRaises(t.Paused):self.fetch()
        self.stop.clear();self.assertEqual(self.fetch(),'installed')
        self.assertEqual(self.calls[-1].get_header('Range'),'bytes=10000-')
        self.assertTrue(c.active_pack(self.dest,'06',[]));self.assertEqual(c.compact_target(self.dest,'06').read_bytes(),self.raw)
        self.assertFalse(self.staged().exists());self.assertEqual(self.fetch(),'skipped');self.assertEqual(len(self.calls),1)
    def test_cooperative_pause_after_write(self):
        def report(stage,n,total):
            if stage=='downloading' and n>0:self.stop.set()
        with self.assertRaises(t.Paused):self.fetch(report=report)
        self.assertFalse(c.compact_target(self.dest,'06').exists());self.stop.clear();self.assertEqual(self.fetch(),'installed')
    def test_range_ignored_restarts_and_bad_range_rejected(self):
        p=self.staged();p.parent.mkdir(parents=True);p.write_bytes(self.raw[:100])
        with self.assertRaisesRegex(ValueError,'range'):self.fetch(lambda *_ ,**kw:Response(self.raw[100:],206,{'Content-Range':'bad'}))
        self.assertEqual(p.stat().st_size,100)
        self.assertEqual(self.fetch(lambda *_,**kw:Response(self.raw)),'installed')
    def test_checksum_and_metadata(self):
        bad=bytearray(self.raw);bad[-1]^=1
        with self.assertRaisesRegex(ValueError,'checksum'):self.fetch(lambda *_,**kw:Response(bad))
        self.assertFalse(self.staged().exists());self.assertFalse(c.compact_target(self.dest,'06').exists())
        with self.assertRaisesRegex(ValueError,'metadata'):self.fetch(offer=dict(self.offer,filing='bad'))
        self.assertFalse(c.compact_target(self.dest,'06').exists())
    def test_existing_and_concurrent_pack_preserved(self):
        target=c.compact_target(self.dest,'06')
        def race(stage,n,total):
            if stage=='validating':target.write_bytes(b'compiler')
        self.assertEqual(self.fetch(report=race),'skipped');self.assertEqual(target.read_bytes(),b'compiler')
        self.assertEqual(self.fetch(),'skipped');self.assertEqual(target.read_bytes(),b'compiler')
    def test_catalog_gate_and_manager(self):
        catalog=self.root/'catalog.json';row=dict(self.offer,state='06',file=self.pack.name,profiles=[dict(carrier='att')]);row.pop('carriers')
        def write(fmt):catalog.write_text(json.dumps(dict(format=fmt,version=1,packs=[row])))
        with patch.dict(os.environ,{'OPENRF_COVERAGE_CATALOG':str(catalog),'OPENRF_COVERAGE_BASE_URL':self.base}):
            write('openrf-coverage-distribution-draft');self.assertFalse(d.inventory(self.dest)['downloads_enabled'])
            manager=t.Manager(self.dest)
            with self.assertRaises(ValueError):manager.start(['06'])
            write('openrf-coverage-distribution');self.assertTrue(d.inventory(self.dest)['downloads_enabled'])
            with patch.object(t,'fetch_pack',side_effect=lambda f,s,o,b,stop,report:t_fetch(f,s,o,b,stop,report,self.opener)):
                manager.start(['06','32']);manager.thread.join(5)
            self.assertEqual(manager.snapshot()['status'],'complete');self.assertEqual([i['status'] for i in manager.snapshot()['items']],['installed','skipped']);manager.close()
            self.assertTrue(c.active_pack(self.dest,'06',[]))
    def test_http_controls_gate(self):
        with patch.dict(os.environ,{'OPENRF_COVERAGE_CATALOG':'','OPENRF_COVERAGE_BASE_URL':''}):
            server=create_server(Repository(self.root/'main.sqlite'),port=0, require_auth=False);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                def call(method,path,body=None,headers=None):
                    conn=HTTPConnection('127.0.0.1',server.server_address[1],timeout=10)
                    conn.request(method,'/api/cellular/coverage/downloads/'+path,json.dumps(body) if body is not None else None,headers or {'Content-Type':'application/json'});res=conn.getresponse();result=res.status,json.loads(res.read());conn.close();return result
                self.assertEqual(call('GET','job')[1]['status'],'idle')
                self.assertEqual(call('POST','start',{'confirm':True,'states':['06']})[0],400)
                self.assertEqual(call('POST','start',{'confirm':True,'states':['06'],'url':'https://evil.test'})[0],400)
                self.assertEqual(call('POST','pause',{'confirm':True})[0],202)
                self.assertEqual(call('POST','resume',{'confirm':True})[0],400)
            finally:server.shutdown();server.server_close();thread.join(3)

t_fetch=t.fetch_pack
