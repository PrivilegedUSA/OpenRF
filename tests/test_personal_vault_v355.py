"""Phase 9C: real encrypted records with disposable data only."""
import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from http.client import HTTPConnection
from threading import Thread

from openrf import vault_crypto, vault_records
from openrf.personal_vault import PersonalVault, FILENAME, MARKER, TIMEOUT
from openrf.server import create_server
from openrf.storage import Repository

PASSWORD = 'disposable test passphrase 355'


@unittest.skipUnless(vault_crypto.available(), 'Optional crypto backend missing')
class ContentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / 'db.sqlite'
        self.now = 100
        self.v = PersonalVault(self.db, clock=lambda: self.now)
        self.path = self.db.parent / self.v.dirname / FILENAME
        self.call('create')
        self.call('unlock')

    def call(self, action, **fields):
        self.now += 6
        body = {'action': action, 'confirmed': True}
        if action != 'lock':
            body['passphrase'] = PASSWORD
        return self.v.change({**body, **fields})

    def note(self, **fields):
        return self.call('add', **{'kind': 'note', 'title': 'Secret title sample', 'content': 'Test contents <script> — sample', **fields})

    def test_legacy_marker_roundtrip_and_replace(self):
        self.assertEqual(vault_crypto.unseal(self.path.read_bytes(), PASSWORD), MARKER)
        self.assertEqual(self.call('list')['records'], [])
        self.note()
        old = self.path.read_bytes()
        self.assertNotIn(b'Secret title sample', old)
        self.assertNotIn(b'Test contents', old)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.path.stat().st_nlink, 1)
        item, = self.call('list')['records']
        self.assertNotIn('content', item)
        self.assertEqual(self.call('read', id=item['id'])['record']['content'], 'Test contents <script> — sample')
        self.call('update', id=item['id'], kind='record', title='New title', content='Replacement')
        self.assertNotEqual(old, self.path.read_bytes())
        self.assertEqual(self.call('read', id=item['id'])['record']['content'], 'Replacement')
        self.call('delete', id=item['id'])
        self.assertEqual(self.call('list')['records'], [])
        self.v = PersonalVault(self.db, clock=lambda: self.now)
        self.assertEqual(self.v.status()['state'], 'locked')
        self.call('unlock')
        self.assertEqual(self.call('list')['records'], [])
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_document_and_input_validation(self):
        raw = bytes(range(256))*256
        encoded = base64.b64encode(raw).decode('ascii')
        self.call('add', kind='document', title='small document', content=encoded)
        item, = self.call('list')['records']
        self.assertEqual(base64.b64decode(self.call('read', id=item['id'])['record']['content']), raw)
        original = self.path.read_bytes()
        for fields in ({'kind': 'document', 'content': 'invalid!'}, {'kind': 'document', 'content': base64.b64encode(raw+b'x').decode()}, {'title': 'bad\nname'}, {'content': 'x'*8193}, {'kind': 'other'}):
            with self.assertRaises(ValueError): self.note(**fields)
            self.assertEqual(self.v.status()['state'], 'locked')
            self.assertEqual(self.path.read_bytes(), original)
            self.call('unlock')

    def test_passphrase_required_and_expiration(self):
        self.note()
        with self.assertRaisesRegex(ValueError, 'cooldown'):
            self.v.change({'action':'list','confirmed':True,'passphrase':PASSWORD})
        with self.assertRaises(ValueError): self.call('list', passphrase='wrong disposable password')
        self.assertEqual(self.v.status()['state'], 'locked')
        with self.assertRaises(ValueError): self.call('list')
        self.call('unlock')
        self.now += TIMEOUT
        with self.assertRaises(ValueError): self.call('list')
        self.call('unlock')
        self.call('lock')
        with self.assertRaises(ValueError): self.call('list')

    def test_atomic_failure_preserves_original_and_other_manager_invalidates(self):
        self.note(); raw = self.path.read_bytes()
        with patch('openrf.personal_vault.os.replace', side_effect=OSError):
            with self.assertRaises(ValueError): self.note()
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.call('unlock')
        other = PersonalVault(self.db, clock=lambda: self.now)
        other.change({'action':'unlock','confirmed':True,'passphrase':PASSWORD})
        self.note()
        self.assertEqual(other.status()['state'], 'locked')
        self.assertEqual(len(self.call('list')['records']),2)
        with self.v.directory():
            self.assertEqual(other.status()['state'], 'unavailable')

    def test_capacity_and_expiry_during_encryption(self):
        self.note(); raw = self.path.read_bytes()
        with patch.object(vault_records,'MAX_RECORDS',1):
            with self.assertRaises(ValueError): self.note()
        self.assertEqual(raw, self.path.read_bytes())
        self.call('unlock')
        seal = vault_crypto.seal
        def slow(*args):
            result = seal(*args)
            self.now += TIMEOUT
            return result
        with patch.object(vault_crypto,'seal',side_effect=slow):
            with self.assertRaises(ValueError): self.note()
        self.assertEqual(raw, self.path.read_bytes())

    def test_private_http_content(self):
        server = create_server(Repository(self.db), port=0, require_auth=True)
        server.personal_vault.clock = lambda: self.now
        thread = Thread(target=server.serve_forever, daemon=True); thread.start()
        def request(body, auth=True, headers=None):
            self.now += 6
            c = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            h = {'Content-Type':'application/json', **(headers or {})}
            if auth: h['Authorization']='Bearer '+server.admin_token
            try:
                c.request('POST','/api/vault',json.dumps({'confirmed':True,'passphrase':PASSWORD,**body}),h)
                r=c.getresponse(); return r.status,r.getheader('Cache-Control'),r.read()
            finally: c.close()
        try:
            self.assertEqual(request({'action':'list'},auth=False)[0],401)
            self.assertEqual(request({'action':'list'},headers={'Origin':'https://invalid.example'})[0],403)
            self.assertEqual(request({'action':'list'})[0],400)
            self.assertEqual(request({'action':'unlock'})[0],200)
            doc=base64.b64encode(b'x'*65536).decode()
            self.assertEqual(request({'action':'add','kind':'document','title':'private file','content':doc})[0],200)
            code,cache,raw=request({'action':'list'})
            self.assertEqual((code,cache),(200,'no-store'))
            self.assertNotIn(doc.encode(),raw)
            ident=json.loads(raw)['records'][0]['id']
            code,cache,raw=request({'action':'read','id':ident})
            self.assertEqual((code,cache),(200,'no-store'))
            self.assertEqual(json.loads(raw)['record']['content'],doc)
        finally:
            server.shutdown(); thread.join(5); server.server_close()
