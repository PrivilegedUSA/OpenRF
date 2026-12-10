"""Disposable vault backup/restore and rotation regression."""
import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from openrf import vault_crypto as crypto, vault_records as records
from openrf.personal_vault import PersonalVault, FILENAME

OLD = 'disposable original passphrase'
NEW = 'disposable replacement passphrase'

@unittest.skipUnless(crypto.available(), 'Optional crypto backend missing')
class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.now = 100
        self.vault = PersonalVault(self.root / 'source.db', clock=lambda: self.now)
        self.target = PersonalVault(self.root / 'target.db', clock=lambda: self.now)
        self.path = self.root / self.vault.dirname / FILENAME
        self.call('create'); self.call('unlock')
        self.call('add', kind='note', title='private title', content='disposable content')

    def call(self, action, vault=None, **fields):
        self.now += 6
        return (vault or self.vault).change({'action':action, 'confirmed':True, 'passphrase':OLD, **fields})

    def test_roundtrip_and_no_overwrite(self):
        raw = self.path.read_bytes()
        backup = self.call('backup')
        self.assertEqual(backup['state'], 'locked')
        self.assertEqual(base64.b64decode(backup['backup']), raw)
        self.assertNotIn(b'private title', raw)
        result = self.call('restore', self.target, backup=backup['backup'])
        self.assertTrue(result['restored']); self.assertEqual(result['state'], 'locked')
        target = self.root / self.target.dirname / FILENAME
        saved = target.read_bytes()
        self.assertNotEqual(saved, raw)
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(ValueError): self.call('restore', self.target, backup=backup['backup'])
        self.assertEqual(saved, target.read_bytes())
        self.call('unlock', self.target)
        item, = self.call('list', self.target)['records']
        self.assertEqual(self.call('read', self.target, id=item['id'])['record']['content'], 'disposable content')

    def test_bad_backups_and_wrong_passphrase(self):
        raw = self.path.read_bytes()
        bad = raw[:-1] + bytes([raw[-1]^1])
        for backup, password in [('!', OLD), (base64.b64encode(bad).decode(), OLD), (base64.b64encode(raw).decode(), NEW), (base64.b64encode(crypto.seal(b'not a record schema', OLD)).decode(), OLD), ('A'*720000, OLD)]:
            with self.assertRaises(ValueError): self.call('restore', self.target, backup=backup, passphrase=password)
            self.assertEqual(self.target.status()['state'], 'missing')
        self.assertEqual(raw,self.path.read_bytes())

    def test_rotation_preserves_records_and_old_backup(self):
        old = self.path.read_bytes()
        result = self.call('rotate', new_passphrase=NEW)
        self.assertEqual(result['state'], 'locked')
        self.assertTrue(result['rotated'])
        with self.assertRaises(ValueError): self.call('unlock')
        self.call('unlock', passphrase=NEW)
        self.assertEqual(len(self.call('list', passphrase=NEW)['records']),1)
        self.assertEqual(crypto.unseal(old,OLD),crypto.unseal(self.path.read_bytes(),NEW))

    def test_rotation_failures_preserve_original(self):
        raw = self.path.read_bytes()
        with self.assertRaises(ValueError): self.call('rotate', new_passphrase='short')
        self.call('unlock')
        with patch('openrf.personal_vault.os.replace', side_effect=OSError):
            with self.assertRaises(ValueError): self.call('rotate', new_passphrase=NEW)
        self.assertEqual(raw,self.path.read_bytes())
        self.assertEqual(list(self.path.parent.iterdir()),[self.path])
        self.call('unlock')
        seal=crypto.seal
        def delayed(*args):
            result=seal(*args); self.now+=301; return result
        with patch.object(crypto,'seal',side_effect=delayed):
            with self.assertRaises(ValueError): self.call('rotate', new_passphrase=NEW)
        self.assertEqual(raw,self.path.read_bytes())

    def test_missing_vault_race_and_explicit_confirmation(self):
        backup=base64.b64encode(self.path.read_bytes()).decode()
        with self.assertRaises(ValueError): self.target.change({'action':'restore','confirmed':False,'passphrase':OLD,'backup':backup})
        self.target._status=lambda: {'state':'missing'}
        # Simulate an existing file appearing after status check.
        with self.target.directory(create=True) as directory:
            self.target.publish(directory,self.path.read_bytes())
        target=self.root/self.target.dirname/FILENAME
        old=target.read_bytes()
        with self.assertRaises(ValueError): self.call('restore',self.target,backup=backup)
        self.assertEqual(old,target.read_bytes())
