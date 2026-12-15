"""Real HTTPS C2 lifecycle tests, plus local backup boundary checks."""
import hashlib
from http.client import HTTPSConnection
import json
from pathlib import Path
import shutil
import sqlite3
import ssl
import unittest
from urllib.parse import urlencode

from openrf import survival_tls, local_backup
from openrf.guest_pairing import digest
from openrf.survival_sharing import Sharing
import test_guest_pairing_v167 as fixture


@unittest.skipUnless(survival_tls.available(), 'OpenSSL required')
class GuestSecurityTests(unittest.TestCase):
    setUp = fixture.PairingTests.setUp
    start = fixture.PairingTests.start
    request = fixture.PairingTests.request
    invite = fixture.PairingTests.invite
    pair = fixture.PairingTests.pair
    me = fixture.PairingTests.me

    def joined(self, name='Guest'):
        status, body, _ = self.pair(self.invite(name))
        self.assertEqual(status, 201)
        return json.loads(body)

    def action(self, action, ident=None):
        return self.sharing.moderate(self.session.id, action, ident)['pairing']

    def login(self, key):
        status, _, h = self.request(self.session.path+'login', 'POST', urlencode({'key':key}),
                                    {'Content-Type':'application/x-www-form-urlencoded','Origin':self.origin})
        self.assertEqual(status,303)
        return h['Set-Cookie'].split(';')[0]

    def test_persistent_cert_and_explicit_trust(self):
        self.start(); fingerprint = self.status['certificate_sha256']
        identity = self.session.store.directory / 'tls-127.0.0.1.pem'
        self.assertEqual(identity.stat().st_mode & 0o777, 0o600)
        pem = identity.read_text().split('-----END CERTIFICATE-----')[0]+'-----END CERTIFICATE-----'
        self.assertNotIn('PRIVATE KEY',pem)
        # Exact self-signed leaf explicitly trusted by test client, hostname checks on.
        ctx = ssl.create_default_context(cadata=pem)
        self.assertTrue(ctx.check_hostname)
        self.sharing.stop(); self.start()
        self.assertEqual(self.status['certificate_sha256'], fingerprint)
        c=HTTPSConnection('127.0.0.1',self.port,context=ctx,timeout=4)
        try:
            c.request('GET','/'); self.assertEqual(c.getresponse().status,303)
        finally:c.close()
        self.sharing.stop()
        # Wrong SAN fails closed rather than silently changing pins.
        wrong = identity.parent / 'tls-127.0.0.2.pem'
        shutil.copyfile(identity,wrong); wrong.chmod(0o600)
        with self.assertRaises(ValueError):survival_tls.session_context('127.0.0.2',wrong)
        identity.write_text('corrupted certificate')
        with self.assertRaises(ValueError):self.start()
        self.assertEqual(self.sharing.status()['state'],'stopped')
        identity.unlink(); self.start()
        self.assertNotEqual(self.status['certificate_sha256'],fingerprint)

    def test_permissions_logout_and_revocation(self):
        self.start(); a=self.joined('A'); b=self.joined('B')
        ident=a['participant']['id']; key=a['key']; cookie=self.login(key)
        headers={'Cookie':cookie}; path=self.session.path
        self.assertIn(b'Signed in as',self.request(path,headers=headers)[1])
        self.assertEqual(self.request(path+'logout','POST',headers=headers)[0],403)
        status,_,h=self.request(path+'logout','POST',headers={**headers,'Origin':self.origin})
        self.assertEqual(status,303);self.assertIn('Max-Age=0',h['Set-Cookie'])
        self.assertNotIn(b'Signed in as',self.request(path,headers=headers)[1]);self.assertEqual(self.me(key)[0],200)
        cookie=self.login(key); headers={'Cookie':cookie}
        rows=self.action('pair_suspend',ident)['participants']
        self.assertEqual(next(r for r in rows if r['id']==ident)['permissions'],[])
        self.assertEqual(self.me(key)[0],401);self.assertEqual(self.me(b['key'])[0],200)
        self.assertNotIn(b'Signed in as',self.request(path,headers=headers)[1])
        self.sharing.stop();self.start();self.assertEqual(self.me(key)[0],401)
        self.action('pair_resume',ident);self.assertEqual(self.me(key)[0],200)
        with self.assertRaises(ValueError):self.action('pair_forget',ident)
        pending=self.invite('Pending');self.action('pair_revoke_all')
        self.assertEqual(self.pair(pending)[0],401)
        self.assertEqual(self.me(key)[0],401);self.assertEqual(self.me(b['key'])[0],401)
        with self.assertRaises(ValueError):self.action('pair_resume',ident)
        self.action('pair_forget',ident)
        self.sharing.stop();self.start();self.assertEqual(self.me(key)[0],401)

    def test_old_content_backup_cannot_resurrect_keys(self):
        # Simulate pre-upgrade legacy credentials in the restorable library DB.
        old='A'*43
        with sqlite3.connect(self.library.db_path) as db:
            db.execute('CREATE TABLE guest_participants_v1(id TEXT,name TEXT,secret_hash TEXT,revoked INTEGER)')
            db.execute('INSERT INTO guest_participants_v1 VALUES (?,?,?,0)',('legacy','Old',digest(old)))
        self.start(); self.assertEqual(self.me(old)[0],401)
        a=self.joined(); key=a['key']; ident=a['participant']['id']
        security=self.session.store.directory
        self.assertEqual(security.stat().st_mode & 0o777,0o700)
        self.assertNotIn(key.encode(),(security/'participants.sqlite3').read_bytes())
        self.sharing.stop(); snapshot=self.library.db_path.read_bytes()
        self.start(); self.action('pair_revoke',ident);self.sharing.stop()
        self.library.db_path.write_bytes(snapshot); self.start()
        self.assertEqual(self.me(old)[0],401); self.assertEqual(self.me(key)[0],401)
        self.sharing.stop()
        entries,_ = local_backup._plan(self.library.db_path, ['records'], self.base.parent/'out.zip')
        self.assertTrue(entries)
        self.assertFalse(any(security in path.parents for _,path,_,_ in entries))

    def test_insecure_private_directory_refused(self):
        directory=self.library.db_path.parent/('.'+self.library.db_path.name+'.guest-security')
        directory.mkdir(mode=0o755)
        with self.assertRaises(ValueError):self.start()
        directory.rmdir(); directory.symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(ValueError):self.start()
        self.assertEqual(self.sharing.status()['state'],'stopped')
