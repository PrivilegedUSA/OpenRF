"""Persistent release trust: synthetic keys, disposable private Linux storage."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
try:
    import offline_release as release
    import trusted_release as trust
    import build_release_zip as builder
finally:
    sys.path.pop(0)
try:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
except ImportError:
    Ed25519PrivateKey = None


@unittest.skipUnless(Ed25519PrivateKey and hasattr(os, 'O_NOFOLLOW'), 'optional crypto and Linux required')
class TrustTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = self.root / 'trust'
        self.key = Ed25519PrivateKey.generate()
        self.private = self.root / 'private.pem'
        self.private.write_bytes(self.key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        self.private.chmod(0o600)
        self.public = self.root / 'public.pem'
        self.public.write_bytes(self.key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
        self.pin = release.fingerprint(self.key.public_key())
        self.installed = '0.3.173'
        structural = patch.object(release, 'check_bundle', side_effect=lambda p: builder.verify(p, complete=False))
        structural.start()
        self.addCleanup(structural.stop)
        self.init()

    def init(self, **kwargs):
        return trust.initialize(self.store, self.public, kwargs.pop('pin', self.pin), installed=self.installed, **kwargs)

    def candidate(self, version='0.3.174', content='original', folder=None):
        folder = folder or self.root
        folder.mkdir(exist_ok=True)
        path = folder / f'OpenRF-v{version}.zip'
        with ZipFile(path, 'w') as archive:
            archive.writestr('project/', b'')
            archive.writestr('project/example.py', content)
            archive.writestr('openrf-bundle.json', json.dumps(dict(project='OpenRF', formatVersion=1, version=version)))
        sig = path.with_name(path.name + '.sig.json')
        release.sign_release(path, self.private, sig)
        return path, sig

    def check(self, candidate=None, stage=None, installed=None):
        return trust.check(self.store, *(candidate or self.candidate()), installed=installed or self.installed,
                           destination=self.root / stage if stage else None)

    def status(self):
        return trust.status(self.store, installed=self.installed)

    def test_initial_pin_and_permissions(self):
        self.assertEqual(self.status()['key_fingerprint'], self.pin)
        self.assertEqual(self.status()['recorded_floor'], self.installed)
        self.assertEqual(self.store.stat().st_mode & 0o777, 0o700)
        self.assertEqual((self.store / 'state.json').stat().st_mode & 0o777, 0o600)
        self.assertFalse(self.status()['installer_enforced'])

    def test_wrong_pin_and_existing_store(self):
        with self.assertRaises(FileExistsError):
            self.init()
        self.store = self.root / 'wrong'
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            self.init(pin='0'*64)
        self.assertFalse(self.store.exists())

    def test_verify_read_only(self):
        self.assertTrue(self.check()['signature_verified'])
        self.assertIsNone(self.status()['accepted_release'])

    def test_stage_persistent_and_exact_retry(self):
        candidate = self.candidate()
        self.public.unlink()
        result = self.check(candidate, 'first')
        self.assertEqual(result['recorded_floor'], '0.3.174')
        self.assertEqual(self.status()['accepted_release']['sha256'], result['sha256'])
        self.assertTrue(self.check(candidate, 'retry')['trust_recorded'])
        self.assertFalse(result['installed'])
        self.assertEqual(Path(result['staged_zip']).read_bytes(), candidate[0].read_bytes())
        # Fresh process reads the same pin and floor without the original PEM.
        proc = subprocess.run([sys.executable, str(Path(trust.__file__)), '--trust-dir', str(self.store), 'status'], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)['recorded_floor'], '0.3.174')

    def test_lower_and_same_version_different_digest(self):
        self.check(self.candidate('0.3.175'), 'new')
        for c in (self.candidate('0.3.174'), self.candidate('0.3.175', 'different', self.root / 'other')):
            with self.assertRaisesRegex(ValueError, 'persistent version floor'):
                self.check(c)

    def test_installed_floor_still_enforced(self):
        candidate = self.candidate()
        self.check(candidate, 'first')
        with self.assertRaisesRegex(ValueError, 'not newer'):
            self.check(candidate, installed='0.3.174')

    def test_initial_higher_floor(self):
        self.store = self.root / 'higher'
        self.init(minimum='0.3.175')
        with self.assertRaisesRegex(ValueError, 'persistent version floor'):
            self.check(self.candidate('0.3.175'))
        self.assertTrue(self.check(self.candidate('0.3.176'))['signature_verified'])

    def test_bad_candidate_does_not_advance(self):
        candidate = self.candidate()
        with candidate[0].open('ab') as stream:
            stream.write(b'x')
        with self.assertRaises(ValueError):
            self.check(candidate, 'bad')
        self.assertFalse((self.root / 'bad').exists())
        self.assertEqual(self.status()['recorded_floor'], self.installed)

    def test_failed_stage_does_not_advance(self):
        (self.root / 'exists').mkdir()
        with self.assertRaises(FileExistsError):
            self.check(stage='exists')
        self.assertEqual(self.status()['recorded_floor'], self.installed)

    def test_state_write_failure_refuses_success(self):
        with patch.object(trust, 'persist', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.check(stage='incomplete')
        self.assertEqual(self.status()['recorded_floor'], self.installed)
        self.assertTrue((self.root / 'incomplete').exists())

    def test_missing_or_corrupt_state_fails_closed(self):
        path = self.store / 'state.json'
        path.write_text('{"format":"bad"}')
        with self.assertRaises(ValueError):
            self.status()
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            self.status()
        with self.assertRaises(FileExistsError):
            self.init()

    def test_state_permissions_and_links(self):
        path = self.store / 'state.json'
        path.chmod(0o644)
        with self.assertRaises(ValueError):
            self.status()
        path.chmod(0o600)
        os.link(path, self.root / 'alias')
        with self.assertRaises(ValueError):
            self.status()
        path.unlink()
        path.symlink_to(self.root / 'alias')
        with self.assertRaises(OSError):
            self.status()

    def test_lock_contention_and_symlink(self):
        with trust.locked(self.store):
            with self.assertRaises(BlockingIOError):
                self.status()
        lock = self.store / 'lock'
        lock.unlink()
        lock.symlink_to(self.private)
        with self.assertRaises(OSError):
            self.status()

    def test_stage_not_inside_trust(self):
        with self.assertRaisesRegex(ValueError, 'outside trust'):
            self.check(stage='trust/stage')

    def test_alternate_signer_rejected(self):
        self.private.write_bytes(Ed25519PrivateKey.generate().private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            self.check()

    def test_store_in_checkout_refused(self):
        with patch.object(release, 'ROOT', self.root):
            with self.assertRaisesRegex(ValueError, 'outside'):
                self.status()


if __name__ == '__main__':
    unittest.main()
