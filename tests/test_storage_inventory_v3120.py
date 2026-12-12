import hashlib
import http.client
import json
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from openrf import storage_inventory as inv
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = self.root/'test.sqlite3'
        self.db.write_bytes(b'1234')
        self.maps = self.root/'maps'; self.maps.mkdir()
        self.assets = self.root/'assets'; self.assets.mkdir()
        self.library = self.root/'external-library'; self.library.mkdir()
        self.server = SimpleNamespace(repository=SimpleNamespace(path=self.db), map_directory=self.maps,
            map_asset_directory=self.assets, survival_library=SimpleNamespace(root=lambda:self.library))

    def test_categories_logical_sizes_privacy_links_and_volume(self):
        (self.root/'test.sqlite3-wal').write_bytes(b'12')
        (self.maps/'nested').mkdir()
        (self.maps/'nested'/'private-name').write_bytes(b'abc')
        os.link(self.maps/'nested'/'private-name',self.maps/'hardlink')
        (self.maps/'outside').symlink_to(self.db)
        (self.library/'a.zim').write_bytes(b'x'*12)
        (self.root/'not-managed').write_bytes(b'x'*100)
        result = inv.inventory(self.server)
        rows = {r['id']:r for r in result['categories']}
        self.assertEqual(rows['records']['bytes'],6)
        self.assertEqual(rows['maps']['bytes'],3)
        self.assertEqual(rows['maps']['state'],'partial')
        self.assertEqual(rows['library']['bytes'],12)
        self.assertEqual(rows['coverage']['state'],'not_found')
        self.assertIsNone(rows['coverage']['bytes'])
        self.assertFalse(result['totals_additive'])
        self.assertEqual(len(result['volumes']),1)
        self.assertNotIn(str(self.root),json.dumps(result))
        self.assertNotIn('private-name',json.dumps(result))

    def test_limits_and_symlink_root(self):
        for i in range(4): (self.maps/str(i)).write_bytes(b'x')
        with patch.object(inv,'MAX_ENTRIES',2):
            rows={r['id']:r for r in inv.inventory(self.server)['categories']}
        self.assertEqual(rows['maps']['files'],2)
        self.assertEqual(rows['maps']['state'],'partial')
        self.server.map_directory=self.root/'map-alias'; self.server.map_directory.symlink_to(self.maps)
        rows={r['id']:r for r in inv.inventory(self.server)['categories']}
        self.assertEqual(rows['maps']['state'],'unavailable')
        self.assertIsNone(rows['maps']['bytes'])

    def make_cache(self, sub=''):
        root=self.root/'fcc-coverage'/sub
        root.mkdir(parents=True,exist_ok=True)
        source=root/('fcc-06-shared.sqlite3' if sub else 'fcc-06.sqlite3')
        source.write_bytes(b'not opened by inventory')
        cache=root/'.overview-v1';cache.mkdir(exist_ok=True)
        profile=['carrier','5G','Outdoor stationary (all)']; factor=8
        name=hashlib.sha256(json.dumps([source.name,profile,factor]).encode()).hexdigest()[:24]+'.json'
        derived=cache/name
        derived.write_text(json.dumps(dict(source=inv._stamp(source.stat()),profile=profile,factor=factor,cells=[[1,2,3]])))
        return source,cache,derived

    def test_cleanup_preview_confirmation_and_exclusions(self):
        source,cache,derived=self.make_cache()
        source2,cache2,derived2=self.make_cache('compact-v2')
        unknown=cache/('a'*24+'.json');unknown.write_text('{}')
        link=cache/('b'*24+'.json');link.symlink_to(source)
        other=cache/'unrelated.txt';other.write_text('keep')
        preview=inv.cleanup(self.server,{'action':'preview'})
        self.assertEqual(preview['files'],2)
        self.assertTrue(derived.exists())
        with self.assertRaises(RequestValidationError):
            inv.cleanup(self.server,{'action':'apply','review':preview['review'],'confirm':False})
        result=inv.cleanup(self.server,{'action':'apply','review':preview['review'],'confirm':True})
        self.assertEqual(result['removed_files'],2)
        self.assertFalse(derived.exists());self.assertFalse(derived2.exists())
        for p in (source,source2,unknown,link,other): self.assertTrue(p.exists())
        with self.assertRaises(RequestValidationError):
            inv.cleanup(self.server,{'action':'apply','review':preview['review'],'confirm':True})

    def test_changed_review_hardlink_and_source_fingerprint(self):
        source,cache,derived=self.make_cache()
        preview=inv.cleanup(self.server,{'action':'preview'})
        derived.write_text(derived.read_text()+' ')
        with self.assertRaises(RequestValidationError):
            inv.cleanup(self.server,{'action':'apply','review':preview['review'],'confirm':True})
        self.assertTrue(derived.exists())
        alias=self.root/'keep';os.link(derived,alias)
        self.assertEqual(inv.cleanup(self.server,{'action':'preview'})['files'],0)
        alias.unlink();source.write_bytes(b'changed source')
        self.assertEqual(inv.cleanup(self.server,{'action':'preview'})['files'],0)

    def test_unsafe_cache_root(self):
        source,cache,derived=self.make_cache()
        target=self.root/'moved';cache.rename(target);cache.symlink_to(target)
        with self.assertRaises(RequestValidationError): inv.cleanup(self.server,{'action':'preview'})
        self.assertTrue((target/derived.name).exists())

    def test_guard(self):
        with inv._GUARD:
            with self.assertRaises(RequestValidationError): inv.inventory(self.server)
            with self.assertRaises(RequestValidationError): inv.cleanup(self.server,{'action':'preview'})

    def test_http_boundaries(self):
        server=create_server(Repository(self.root/'http.sqlite3'),port=0)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        self.addCleanup(server.server_close); self.addCleanup(worker.join,5);self.addCleanup(server.shutdown)
        def req(method,path,body=None,auth=True,origin=None):
            h={'Content-Type':'application/json'}
            if auth:h['Authorization']='Bearer '+server.admin_token
            if origin:h['Origin']=origin
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=6)
            try:
                conn.request(method,path,body=json.dumps(body) if body is not None else None,headers=h)
                res=conn.getresponse();return res.status,res.read()
            finally:conn.close()
        read='/api/device/storage-inventory'; write='/api/device/storage-cleanup'
        self.assertEqual(req('GET',read,auth=False)[0],401)
        self.assertEqual(req('POST',write,{'action':'preview'},auth=False)[0],401)
        self.assertEqual(req('POST',write,{'action':'preview'},origin='https://bad.invalid')[0],403)
        self.assertEqual(req('GET',read+'?path=/')[0],400)
        self.assertEqual(req('POST',write,{'action':'preview','path':'/'})[0],400)
        self.assertEqual(req('GET',read)[0],200)
        self.assertEqual(req('POST',write,{'action':'preview'})[0],200)


if __name__=='__main__': unittest.main()
