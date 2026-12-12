"""Synthetic signing keys and disposable release data only."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
try:
    import offline_release as release
    import build_release_zip as builder
finally:
    sys.path.pop(0)
try:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
except ImportError:
    Ed25519PrivateKey = None


@unittest.skipUnless(Ed25519PrivateKey and hasattr(os, 'O_NOFOLLOW'), 'optional cryptography and Linux required')
class OfflineReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.zip = self.root / 'OpenRF-v0.3.125.zip'
        with ZipFile(self.zip, 'w') as archive:
            archive.writestr('project/', b'')
            archive.writestr('project/example.py', 'raise RuntimeError("must not execute")')
            archive.writestr('openrf-bundle.json', '{"project":"OpenRF","formatVersion":1,"version":"0.3.125"}')
        self.private = self.root / 'private.pem'
        self.public = self.root / 'public.pem'
        self.key = Ed25519PrivateKey.generate()
        self.private.write_bytes(self.key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        self.private.chmod(0o600)
        self.public.write_bytes(self.key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
        self.pin = release.fingerprint(self.key.public_key())
        self.sig = self.root / (self.zip.name + '.sig.json')
        # Small fixture still exercises path/CRC/manifest checks. Complete actual-release
        # validation is independently rehearsed with the real cumulative ZIP.
        self.structural = patch.object(release, 'check_bundle', side_effect=lambda path: builder.verify(path, complete=False))
        self.structural.start()
        self.addCleanup(self.structural.stop)
        release.sign_release(self.zip, self.private, self.sig)

    def verify(self, **kwargs):
        return release.verify_release(self.zip, self.sig, self.public, self.pin,
                                      installed=kwargs.pop('installed', '0.3.124'), **kwargs)

    def change_payload(self, **changes):
        data = json.loads(self.sig.read_text()); data['payload'].update(changes)
        self.sig.write_text(json.dumps(data))

    def resign(self, **changes):
        data = json.loads(self.sig.read_text()); data['payload'].update(changes)
        data['signature'] = self.key.sign(release.payload_bytes(data['payload'])).hex()
        self.sig.write_text(json.dumps(data))

    def test_verify_exact_bytes_and_no_install(self):
        before = set(self.root.iterdir())
        result = self.verify()
        self.assertTrue(result['signature_verified'])
        self.assertFalse(result['installed'])
        self.assertEqual(result['sha256'], hashlib.sha256(self.zip.read_bytes()).hexdigest())
        self.assertEqual(set(self.root.iterdir()), before)

    def test_stage_only_zip_and_signature_and_permissions(self):
        dest = self.root / 'new-stage'
        result = self.verify(destination=dest)
        self.assertEqual(set(p.name for p in dest.iterdir()), {self.zip.name, self.sig.name})
        self.assertEqual(Path(result['staged_zip']).read_bytes(), self.zip.read_bytes())
        self.assertEqual(dest.stat().st_mode & 0o777, 0o700)
        self.assertEqual(Path(result['staged_zip']).stat().st_mode & 0o777, 0o600)
        self.assertFalse(result['installed'])

    def test_wrong_pin(self):
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            release.verify_release(self.zip, self.sig, self.public, '0'*64, installed='0.3.124')

    def test_wrong_key(self):
        self.public.write_bytes(Ed25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            self.verify()

    def test_modified_signed_metadata(self):
        self.change_payload(sha256='0'*64)
        with self.assertRaisesRegex(ValueError, 'signature verification failed'):
            self.verify()

    def test_same_size_modified_archive_and_cleanup(self):
        raw = bytearray(self.zip.read_bytes()); raw[45] ^= 1; self.zip.write_bytes(raw)
        dest = self.root / 'new-stage'
        with patch.object(release, 'structural_check') as structural:
            with self.assertRaisesRegex(ValueError, 'bytes do not match'):
                self.verify(destination=dest)
            structural.assert_not_called()
        self.assertFalse(dest.exists())

    def test_truncated_archive(self):
        self.zip.write_bytes(self.zip.read_bytes()[:-1])
        with self.assertRaisesRegex(ValueError, 'bytes do not match'):
            self.verify()

    def test_append_archive(self):
        with self.zip.open('ab') as f: f.write(b'x')
        with self.assertRaisesRegex(ValueError, 'size exceeds'):
            self.verify()

    def test_missing_signature(self):
        self.sig.unlink()
        with self.assertRaises(FileNotFoundError): self.verify()

    def test_no_rollback_and_floor_cannot_weaken(self):
        for installed, floor in [('0.3.125', None), ('0.3.126', '0.3.1'), ('0.3.124', '0.3.125')]:
            with self.subTest(installed=installed, floor=floor), self.assertRaisesRegex(ValueError, 'not newer'):
                self.verify(installed=installed, floor=floor)
        self.assertTrue(self.verify(floor='0.3.1')['signature_verified'])

    def test_numeric_version_order(self):
        self.assertTrue(self.verify(installed='0.3.99')['signature_verified'])
        with self.assertRaisesRegex(ValueError, 'canonical'):
            self.verify(installed='00.3.124')

    def test_existing_destination_preserved(self):
        dest = self.root / 'existing'; dest.mkdir(); sentinel=dest/'keep'; sentinel.write_text('unchanged')
        with self.assertRaises(FileExistsError): self.verify(destination=dest)
        self.assertEqual(sentinel.read_text(),'unchanged')

    def test_insecure_parent_refused(self):
        parent=self.root/'shared'; parent.mkdir(mode=0o755); parent.chmod(0o755)
        with self.assertRaisesRegex(ValueError,'owner-only'): self.verify(destination=parent/'new')

    def test_symlink_candidate_refused(self):
        target=self.root/'target'; self.zip.rename(target); self.zip.symlink_to(target)
        with self.assertRaises(OSError): self.verify()

    def test_duplicate_and_oversized_sidecars(self):
        self.sig.write_text('{"payload":{},"payload":{},"signature":""}')
        with self.assertRaisesRegex(ValueError,'Duplicate'): self.verify()
        self.sig.write_bytes(b' '* (release.MAX_METADATA+1))
        with self.assertRaisesRegex(ValueError,'exceeds limit'): self.verify()

    def test_invalid_payload_types(self):
        for change in [{'bytes':True}, {'version':'0.03.125'}, {'filename':'../bad.zip'}, {'sha256':[]}, {'format':'other'}]:
            with self.subTest(change=change):
                self.change_payload(**change)
                with self.assertRaises(ValueError): self.verify()

    def test_sign_no_overwrite_and_insecure_key(self):
        raw=self.sig.read_bytes()
        with self.assertRaises(FileExistsError): release.sign_release(self.zip,self.private,self.sig)
        self.assertEqual(self.sig.read_bytes(),raw)
        self.private.chmod(0o644)
        with self.assertRaisesRegex(ValueError,'owner-only'): release.sign_release(self.zip,self.private,self.sig)

    def test_encrypted_key_prompt_fails_closed(self):
        self.private.write_bytes(self.key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.BestAvailableEncryption(b'fixture passphrase')))
        self.sig.unlink()
        with patch.object(sys.stdin, 'isatty', return_value=False):
            with self.assertRaisesRegex(ValueError, 'interactive terminal'):
                release.sign_release(self.zip, self.private, self.sig)
        with patch.object(sys.stdin, 'isatty', return_value=True), patch.object(release.getpass, 'getpass', side_effect=release.getpass.GetPassWarning):
            with self.assertRaisesRegex(ValueError, 'Secure signing-key prompt unavailable'):
                release.sign_release(self.zip, self.private, self.sig)
        self.assertFalse(self.sig.exists())
        with patch.object(sys.stdin, 'isatty', return_value=True), patch.object(release.getpass, 'getpass', return_value='fixture passphrase'):
            release.sign_release(self.zip, self.private, self.sig)
        self.assertTrue(self.verify()['signature_verified'])

    def test_signed_manifest_version_mismatch(self):
        # An authorized signer must not bypass the candidate filename/manifest contract.
        with ZipFile(self.zip,'w') as archive:
            archive.writestr('project/', b'')
            archive.writestr('openrf-bundle.json', '{"project":"OpenRF","formatVersion":1,"version":"0.3.126"}')
        self.resign(bytes=self.zip.stat().st_size,sha256=hashlib.sha256(self.zip.read_bytes()).hexdigest())
        with self.assertRaisesRegex(ValueError, 'filename/manifest mismatch'):
            self.verify()

    def test_authenticated_unsafe_zip_still_refused(self):
        with ZipFile(self.zip,'a') as archive: archive.writestr('project/../bad',b'x')
        self.resign(bytes=self.zip.stat().st_size,sha256=hashlib.sha256(self.zip.read_bytes()).hexdigest())
        dest=self.root/'new-stage'
        with self.assertRaisesRegex(ValueError,'Unsafe Windows'): self.verify(destination=dest)
        self.assertFalse(dest.exists())

    def test_signed_wrong_filename_refused(self):
        other=self.root/'OpenRF-v0.3.126.zip'; self.zip.rename(other)
        with self.assertRaisesRegex(ValueError,'filename'):
            release.verify_release(other,self.sig,self.public,self.pin,installed='0.3.124')

    def test_expanded_size_bound(self):
        with patch.object(release,'MAX_UNPACKED',1):
            with self.assertRaisesRegex(ValueError,'inventory limits'): self.verify()

    def test_missing_dependency_fails_closed(self):
        with patch.dict(sys.modules, {'cryptography.hazmat.primitives':None}):
            with self.assertRaisesRegex(ValueError,'dependency'): self.verify()


if __name__ == '__main__':
    unittest.main()
