import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.client import HTTPConnection
import unittest
from unittest.mock import patch

from openrf import vault_crypto
from openrf.personal_vault import PersonalVault, FILENAME, MARKER, TIMEOUT
from openrf.server import create_server
from openrf.storage import Repository


@unittest.skipUnless(vault_crypto.available(), 'Optional crypto backend missing')
class PersonalVaultTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / 'test.sqlite'
        self.now = 100
        self.vault = PersonalVault(self.db, clock=lambda: self.now)
        self.path = self.db.parent / self.vault.dirname / FILENAME

    def call(self, action, password='disposable test passphrase'):
        return self.vault.change({'action':action,'confirmed':True, **({} if action=='lock' else {'passphrase':password})})

    def create(self):
        self.assertEqual(self.call('create')['state'], 'locked')
        self.now += 5

    def test_create_unlock_lock_timeout_and_restart(self):
        self.assertEqual(self.vault.status()['state'], 'missing')
        self.assertFalse(self.path.parent.exists())
        self.create()
        raw = self.path.read_bytes()
        self.assertNotIn(MARKER, raw)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.path.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.call('unlock')['state'], 'unlocked')
        self.assertEqual(PersonalVault(self.db).status()['state'], 'locked')
        self.now += TIMEOUT
        self.assertEqual(self.vault.status()['state'], 'locked')
        self.assertEqual(self.call('unlock')['state'], 'unlocked')
        self.assertEqual(self.call('lock')['state'], 'locked')
        self.assertEqual(self.path.read_bytes(), raw)

    def test_wrong_password_and_retry_no_overwrite(self):
        self.create(); raw = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'could not be authenticated'):
            self.call('unlock','incorrect test passphrase')
        with self.assertRaisesRegex(ValueError, 'cooldown'):
            self.call('unlock')
        self.now += 5
        with self.assertRaisesRegex(ValueError, 'already exists'):
            self.call('create')
        self.assertEqual(self.path.read_bytes(),raw)
        self.assertEqual(self.vault.status()['state'],'locked')

    def test_changed_permissions_and_ciphertext(self):
        self.create(); self.call('unlock')
        self.path.chmod(0o644)
        self.assertEqual(self.vault.status()['state'],'unavailable')
        self.path.chmod(0o600)
        self.assertEqual(self.vault.status()['state'],'locked')
        raw = self.path.read_bytes(); self.path.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        self.now += 5
        with self.assertRaises(ValueError): self.call('unlock')

    def test_symlinks_and_atomic_failure(self):
        self.path.parent.mkdir(mode=0o700)
        target = self.db.parent/'other'; target.write_bytes(b'unchanged')
        self.path.symlink_to(target)
        self.assertEqual(self.vault.status()['state'],'unavailable')
        with self.assertRaises(ValueError): self.call('create')
        self.path.unlink(); self.now += 5
        with patch('openrf.personal_vault.os.link',side_effect=OSError):
            with self.assertRaises(ValueError): self.call('create')
        self.assertEqual(list(self.path.parent.iterdir()),[])
        self.assertEqual(target.read_bytes(),b'unchanged')
        self.path.parent.rmdir(); self.path.parent.symlink_to(self.db.parent,target_is_directory=True)
        self.now += 5
        with self.assertRaises(ValueError): self.call('create')

    def test_busy_and_missing_backend(self):
        self.vault.guard.acquire()
        try:
            with self.assertRaisesRegex(ValueError,'busy'): self.call('create')
        finally: self.vault.guard.release()
        with patch.object(vault_crypto,'available',return_value=False):
            with self.assertRaisesRegex(ValueError,'unavailable'): self.call('create')
        self.assertFalse(self.path.exists())

    def test_private_http(self):
        for require_auth in (True,False):
            server=create_server(Repository(self.db),port=0,require_auth=require_auth)
            thread=Thread(target=server.serve_forever,daemon=True); thread.start()
            def request(method,body=None,auth=True,headers=None,suffix=''):
                c=HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                try:
                    h={'Content-Type':'application/json',**(headers or {})}
                    if auth and server.admin_token: h['Authorization']='Bearer '+server.admin_token
                    c.request(method,'/api/vault'+suffix,json.dumps(body) if body is not None else None,h)
                    r=c.getresponse(); return r.status,r.getheader('Cache-Control'),r.read()
                finally: c.close()
            try:
                if not require_auth:
                    self.assertEqual(request('GET')[0],400); continue
                self.assertEqual(request('GET',auth=False)[0],401)
                self.assertEqual(request('POST',{'action':'lock','confirmed':True},headers={'Origin':'https://invalid.example'})[0],403)
                self.assertEqual(request('GET',suffix='?passphrase=x')[0],400)
                self.assertEqual(request('POST',{'action':'create','confirmed':1,'passphrase':'test passphrase'})[0],400)
                code,cache,raw=request('POST',{'action':'create','confirmed':True,'passphrase':'disposable test passphrase'})
                self.assertEqual((code,cache),(200,'no-store'))
                self.assertNotIn(b'disposable',raw)
                self.assertTrue(json.loads(raw)['content_enabled'])
            finally: server.shutdown(); thread.join(5); server.server_close()


class MissingBackendTests(unittest.TestCase):
    def test_no_plaintext_fallback(self):
        with TemporaryDirectory() as d, patch.object(vault_crypto,'available',return_value=False):
            v=PersonalVault(Path(d)/'db')
            self.assertFalse(v.status()['crypto_available'])
            with self.assertRaises(ValueError): v.change({'action':'create','confirmed':True,'passphrase':'disposable test passphrase'})
            self.assertEqual(list(Path(d).iterdir()),[])
