import hashlib
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
from openrf import coverage_compact as c, coverage_manage as m, coverage_downloads as d, coverage_transfer as t
from test_coverage_transfer_v242 import Response
import test_coverage_compact_v232 as fixtures
from http.client import HTTPConnection
from openrf.server import create_server
from openrf.storage import Repository

class ManagementTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.folder=self.root/'fcc-coverage';self.folder.mkdir()
        original=fixtures.CompactTest.fixture(self,self.folder,'130077','att',[('892aa8458c7ffff',-121,38)])
        self.target=c.optimize(self.folder,'06',lambda _:None);c.set_active(self.folder,'06',True,standalone=True);original.unlink()
        self.old=self.target.read_bytes();self.old_flag=self.target.with_suffix('.active').read_bytes()
        self.new=self.root/'new.sqlite3';self.new.write_bytes(self.old)
        with closing(sqlite3.connect(self.new)) as db,db:
            meta=c.manifest(self.new);meta['vintage']='2027-05-24';meta['filing']='D26';meta['originals']=[]
            db.execute("UPDATE metadata SET value=? WHERE key='manifest'",(json.dumps(meta),))
        self.raw=self.new.read_bytes();self.offer=dict(bytes=len(self.raw),download_bytes=len(self.raw),sha256=hashlib.sha256(self.raw).hexdigest(),vintage=meta['vintage'],filing=meta['filing'],carriers=['att'])
    def update(self,report=lambda *_:None,raw=None):
        return t.fetch_pack(self.folder,'06',self.offer,'https://example.test',threading.Event(),report,lambda *a,**k:Response(self.raw if raw is None else raw),update=True)
    def test_replace_preserves_until_validation(self):
        def report(status,*_):
            if status in ('downloading','hashing','validating','installing'):
                self.assertEqual(self.target.read_bytes(),self.old);self.assertTrue(c.active_pack(self.folder,'06',[]))
        self.assertEqual(self.update(report),'updated');self.assertEqual(self.target.read_bytes(),self.raw)
        self.assertEqual(c.active_pack(self.folder,'06',[])[1]['vintage'],'2027-05-24');self.assertFalse(m.recovery_dir(self.folder,'06').exists())
        self.assertEqual(self.update(),'skipped')
    def test_corrupt_replacement_keeps_old(self):
        with self.assertRaisesRegex(ValueError,'checksum'):self.update(raw=self.raw[:-1]+bytes([self.raw[-1]^1]))
        self.assertEqual(self.target.read_bytes(),self.old);self.assertTrue(c.active_pack(self.folder,'06',[]))
    def test_activation_failure_rolls_back(self):
        replace=os.replace
        def fail_once(src,dst):
            if Path(dst)==self.target.with_suffix('.active') and '.downloads' in Path(src).parts: raise OSError('simulated activation failure')
            return replace(src,dst)
        with patch.object(m.os,'replace',side_effect=fail_once):
            with self.assertRaises(OSError):self.update()
        self.assertEqual(self.target.read_bytes(),self.old);self.assertEqual(self.target.with_suffix('.active').read_bytes(),self.old_flag);self.assertTrue(c.active_pack(self.folder,'06',[]))
    def test_remove_and_protected_legacy(self):
        original=fixtures.CompactTest.fixture(self,self.folder,'130077','att',[('892aa8458c7ffff',-121,38)])
        with self.assertRaisesRegex(ValueError,'Legacy'):m.remove_pack(self.folder,'06')
        self.assertTrue(original.exists());original.unlink()
        self.assertEqual(m.remove_pack(self.folder,'06'),len(self.old));self.assertFalse(self.target.exists());self.assertFalse(self.target.with_suffix('.active').exists())
    def test_compiler_guard_and_recovery(self):
        with patch.object(m,'maintenance_blocker',return_value='Compiler running'):
            with self.assertRaisesRegex(ValueError,'Compiler'):m.remove_pack(self.folder,'06')
            with self.assertRaisesRegex(ValueError,'Compiler'):self.update()
            self.assertFalse(next(r for r in d.inventory(self.folder)['states'] if r['state']=='06')['can_remove'])
        m.recovery_dir(self.folder,'06').mkdir(parents=True)
        self.assertEqual(next(r for r in d.inventory(self.folder)['states'] if r['state']=='06')['status'],'review')
        with self.assertRaisesRegex(ValueError,'backup'):m.remove_pack(self.folder,'06')
        self.assertTrue(self.target.exists())
    def test_catalog_eligibility(self):
        catalog=self.root/'catalog.json';row=dict(self.offer,state='06',file=self.target.name,profiles=[{'carrier':'att'}]);row.pop('carriers')
        with patch.dict(os.environ,{'OPENRF_COVERAGE_CATALOG':str(catalog),'OPENRF_COVERAGE_BASE_URL':'https://example.test'}):
            for fmt,expected in [('openrf-coverage-distribution-draft',False),('openrf-coverage-distribution',True)]:
                catalog.write_text(json.dumps(dict(format=fmt,version=1,packs=[row])))
                state=next(r for r in d.inventory(self.folder)['states'] if r['state']=='06');self.assertEqual(state['can_update'],expected);self.assertTrue(state['can_remove'])
    def test_workspace_lock_blocks(self):
        import fcntl
        w=self.root/'fcc-nationwide';w.mkdir()
        with (w/'job.lock').open('a+b') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.assertIn('busy',m.maintenance_blocker(self.folder))
            with self.assertRaises(ValueError):m.remove_pack(self.folder,'06')
    def test_reject_invalid_state(self):
        with self.assertRaises(ValueError):m.remove_pack(self.folder,'../bad')

    def test_http_management_confirmation_and_removal(self):
        server=create_server(Repository(self.root/'main.sqlite'),port=0, require_auth=False)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            def call(action,body):
                conn=HTTPConnection('127.0.0.1',server.server_address[1],timeout=10)
                conn.request('POST','/api/cellular/coverage/downloads/'+action,json.dumps(body),{'Content-Type':'application/json'})
                response=conn.getresponse();result=response.status,json.loads(response.read());conn.close();return result
            self.assertEqual(call('remove',{'state':'06','confirm':False})[0],400)
            self.assertEqual(call('remove',{'state':'06','confirm':True,'path':'/tmp'})[0],400)
            self.assertTrue(self.target.exists())
            self.assertEqual(call('update',{'states':['06'],'confirm':True})[0],400)
            status,result=call('remove',{'state':'06','confirm':True})
            self.assertEqual(status,200);self.assertEqual(result['removed_bytes'],len(self.old));self.assertFalse(self.target.exists())
        finally: server.shutdown();server.server_close();thread.join(3)
