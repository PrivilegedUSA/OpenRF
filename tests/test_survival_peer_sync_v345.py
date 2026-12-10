"""Two local libraries exchange metadata without overwriting or trusting the sender."""
import hashlib
import json
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from openrf import survival_peer_sync as sync
from openrf.server import create_server
from openrf.storage import Repository
from openrf.survival_library import Library


class PeerSyncTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.a = self.make_library('source', {'same.txt': b'same', 'conflict.txt': b'abcd', 'size.txt': b'abc', 'new.txt': b'new', 'private.txt': b'private'})
        self.b = self.make_library('target', {'same.txt': b'same', 'conflict.txt': b'efgh', 'size.txt': b'x'})

    def make_library(self, name, files):
        root = self.base / name
        root.mkdir()
        for path, content in files.items():
            (root / path).write_bytes(content)
        lib = Library(self.base / (name + '.sqlite'))
        lib.set_root(root)
        lib.scan()
        return lib

    def choose(self, *names):
        return [{'file': r['relative_path'], 'revision': r['revision']} for r in self.a.resources() if r['relative_path'] in names]

    def test_selective_comparison_and_no_writes(self):
        manifest = sync.export(self.a, self.choose('same.txt', 'conflict.txt', 'size.txt', 'new.txt'))
        self.assertNotIn('private.txt', str(manifest))
        self.assertNotIn(str(self.base), str(manifest))
        self.assertEqual(next(f for f in manifest['files'] if f['file']=='same.txt')['sha256'], hashlib.sha256(b'same').hexdigest())
        before = {p.name: p.read_bytes() for p in self.b.root().iterdir()}
        rows = self.b.resources()
        results = {f['file']: f['state'] for f in sync.compare(self.b, manifest)['files']}
        self.assertEqual(results, {'same.txt':'checksum_match','conflict.txt':'checksum_conflict','size.txt':'different_size','new.txt':'not_indexed'})
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.b.root().iterdir()})
        self.assertEqual(rows, self.b.resources())

    def test_bounds_and_unknown(self):
        selection = self.choose('same.txt')
        with patch.object(sync, 'MAX_BYTES', 1):
            m = sync.export(self.a, selection)
            self.assertIsNone(m['files'][0]['sha256'])
        self.assertEqual(sync.compare(self.b, m)['files'][0]['state'], 'checksum_not_supplied')
        m = sync.export(self.a, selection)
        with patch.object(sync, 'MAX_BYTES', 1):
            self.assertEqual(sync.compare(self.b, m)['files'][0]['state'], 'not_checked_limit')
        with patch.object(sync, 'MAX_SECONDS', 0):
            self.assertIsNone(sync.export(self.a, selection)['files'][0]['sha256'])
        with sync.operation():
            with self.assertRaises(ValueError): sync.compare(self.b, m)

    def test_untrusted_and_changed(self):
        m = sync.export(self.a, self.choose('same.txt'))
        item = m['files'][0]
        for bad in [dict(item, file='../secret'), dict(item, size=True), dict(item, sha256='x'), dict(item, extra='x')]:
            with self.assertRaises(ValueError): sync.compare(self.b, dict(m, files=[bad]))
        with self.assertRaises(ValueError): sync.compare(self.b, dict(m, files=[item,item]))
        (self.b.root()/'same.txt').unlink()
        (self.b.root()/'same.txt').symlink_to(self.a.root()/'same.txt')
        self.assertEqual(sync.compare(self.b,m)['files'][0]['state'], 'unavailable_or_changed')
        choice = self.choose('same.txt')
        (self.a.root()/'same.txt').write_bytes(b'changed')
        with self.assertRaises(ValueError): sync.export(self.a,choice)

    def test_private_api_confirmation_and_auth(self):
        server = create_server(Repository(self.base/'server.sqlite'), port=0)
        thread = Thread(target=server.serve_forever,daemon=True)
        thread.start()
        original = server.survival_library
        server.survival_library = self.a
        def call(path, body, auth=None, extra=None):
            c = HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                c.request('POST','/api/emergency/survival-library/peer/'+path,json.dumps(body),{'Content-Type':'application/json',**({'Authorization':auth} if auth else {}),**(extra or {})})
                r=c.getresponse();return r.status,r.read()
            finally:c.close()
        try:
            admin='Bearer '+server.admin_token
            body={'confirm':True,'files':self.choose('same.txt')}
            self.assertEqual(call('export',body)[0],401)
            self.assertEqual(call('export',body,admin,{'Origin':'https://example.org'})[0],403)
            self.assertEqual(call('export',dict(body,confirm=False),admin)[0],400)
            status,raw=call('export',body,admin)
            self.assertEqual(status,200)
            payload={'confirm':True,'manifest':json.loads(raw)}
            self.assertEqual(call('compare',payload)[0],401)
            status,raw=call('compare',payload,admin)
            self.assertEqual(status,200)
            self.assertEqual(json.loads(raw)['files'][0]['state'],'checksum_match')
        finally:
            server.survival_library=original
            server.shutdown();thread.join(5);server.server_close()
