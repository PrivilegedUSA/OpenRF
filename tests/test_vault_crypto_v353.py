import builtins
import hashlib
import unittest
from unittest.mock import patch

from openrf import vault_crypto as vault
from openrf.request_errors import RequestValidationError

PASSWORD = 'test only passphrase 123'


class VaultInputTests(unittest.TestCase):
    def test_dependency_absence_fails_closed(self):
        real_import = builtins.__import__

        def missing(name, *args, **kwargs):
            if name.startswith('cryptography'):
                raise ImportError('synthetic missing package')
            return real_import(name, *args, **kwargs)

        with patch('builtins.__import__', side_effect=missing):
            self.assertFalse(vault.available())
            with self.assertRaisesRegex(RequestValidationError, 'optional cryptography'):
                vault.seal(b'test', PASSWORD)
            envelope = vault.MAGIC + bytes(vault.SALT_BYTES + vault.NONCE_BYTES + vault.TAG_BYTES)
            with self.assertRaisesRegex(RequestValidationError, 'optional cryptography'):
                vault.unseal(envelope, PASSWORD)

    def test_invalid_input_before_backend_or_kdf(self):
        with patch.object(vault, '_backend', side_effect=AssertionError('unexpected backend')):
            for password in ('short', ' ' * 12, 'x' * 257, 'x' * 12 + '\ud800', None):
                with self.subTest(password=repr(password)), self.assertRaises(RequestValidationError):
                    vault.seal(b'test', password)
            for payload in ('text', bytearray(b'x'), bytes(vault.MAX_PLAINTEXT_BYTES + 1)):
                with self.assertRaises(RequestValidationError):
                    vault.seal(payload, PASSWORD)
            for envelope in (b'', b'wrong' * 100, vault.MAGIC, vault.MAGIC + bytes(vault.MAX_ENVELOPE_BYTES), None):
                with self.assertRaisesRegex(RequestValidationError, vault.INVALID_ENVELOPE):
                    vault.unseal(envelope, PASSWORD)


@unittest.skipUnless(vault.available(), 'optional cryptography not installed')
class VaultCryptoTests(unittest.TestCase):
    def test_roundtrip_fresh_salt_nonce_and_unicode(self):
        password = 'une phrase secrète 🔑'
        data = b'private synthetic note\x00\xff'
        first = vault.seal(data, password)
        second = vault.seal(data, password)
        self.assertNotEqual(first[len(vault.MAGIC):vault.HEADER_BYTES], second[len(vault.MAGIC):vault.HEADER_BYTES])
        self.assertNotIn(data, first)
        self.assertNotIn(password.encode(), first)
        self.assertEqual(vault.unseal(first, password), data)
        self.assertEqual(vault.unseal(second, password), data)
        self.assertEqual(vault.unseal(vault.seal(b'', PASSWORD), PASSWORD), b'')

    def test_reference_interoperability(self):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        salt, nonce = bytes(range(16)), bytes(range(12))
        header = b'OpenRF-vault-v1\x00' + salt + nonce
        key = hashlib.pbkdf2_hmac('sha256', PASSWORD.encode(), b'OpenRF-vault-v1\x00' + salt, 600_000, 32)
        expected = header + AESGCM(key).encrypt(nonce, b'fixture', header)
        with patch.object(vault.secrets, 'token_bytes', side_effect=[salt, nonce]):
            self.assertEqual(vault.seal(b'fixture', PASSWORD), expected)
        self.assertEqual(vault.unseal(expected, PASSWORD), b'fixture')

    def test_wrong_password_and_tampering(self):
        envelope = vault.seal(b'private synthetic data', PASSWORD)
        candidates = [(envelope, 'wrong test passphrase'), (envelope[:-1], PASSWORD), (envelope + b'X', PASSWORD)]
        for index in (0, len(vault.MAGIC), vault.HEADER_BYTES - 1, vault.HEADER_BYTES, len(envelope) - 1):
            corrupted = bytearray(envelope)
            corrupted[index] ^= 1
            candidates.append((bytes(corrupted), PASSWORD))
        for altered, password in candidates:
            with self.assertRaisesRegex(RequestValidationError, vault.INVALID_ENVELOPE):
                vault.unseal(altered, password)

    def test_maximum_payload(self):
        data = b'x' * vault.MAX_PLAINTEXT_BYTES
        envelope = vault.seal(data, PASSWORD)
        self.assertEqual(len(envelope), vault.MAX_ENVELOPE_BYTES)
        self.assertEqual(vault.unseal(envelope, PASSWORD), data)


if __name__ == '__main__':
    unittest.main()
