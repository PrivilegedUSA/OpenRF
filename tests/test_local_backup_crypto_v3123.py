"""Synthetic 15J envelope and integrated backup/recovery regressions."""
import io
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from openrf import local_backup_crypto as crypto
from openrf.local_backup import create
from openrf.local_recovery import verify, recover, CONFIRMATION
from openrf.vault_crypto import available

PASSWORD = 'synthetic backup passphrase only'


@unittest.skipUnless(available(), 'optional cryptography unavailable')
class EncryptedBackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data = self.root/'data'
        self.data.mkdir()
        self.db = self.data/'openrf.sqlite3'
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('create table private (value text)')
            conn.execute('insert into private values (?)', ('PRIVATE_TEST_VALUE',))
        self.maps = self.data/'maps'
        self.maps.mkdir()
        self.payload = b'PRIVATE_TEST_MAP' + os.urandom(crypto.CHUNK*2)
        (self.maps/'secret.json').write_bytes(self.payload)
        self.output = self.root/'field.orfbackup'

    def make(self, output=None):
        return create(self.db, output or self.output, ('records','maps'),
                      confirmation='CREATE PRIVATE BACKUP', passphrase=PASSWORD)

    def test_end_to_end(self):
        preview = create(self.db, self.output, ('records','maps'), preview=True)
        self.assertTrue(preview['encrypted'])
        report = create(self.db, self.output, ('records','maps'), confirmation='CREATE PRIVATE BACKUP',
                        expected_plan=preview['plan_id'], passphrase=PASSWORD)
        self.assertTrue(report['encrypted'])
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(b'PRIVATE_TEST', self.output.read_bytes())
        self.assertNotIn(b'secret.json', self.output.read_bytes())
        self.assertFalse(zipfile.is_zipfile(self.output))
        reviewed = verify(self.output, passphrase=PASSWORD)
        self.assertTrue(reviewed['authenticated'])
        receipt = recover(self.output, self.root/'recovered', confirmation=CONFIRMATION,
                          expected_review=reviewed['review_id'], passphrase=PASSWORD)
        self.assertTrue(receipt['authenticated'])
        self.assertEqual(receipt['sqlite_files_checked'], 1)
        self.assertEqual((self.root/'recovered/data/maps/secret.json').read_bytes(), self.payload)
        self.assertEqual((self.root/'recovered/data/openrf.sqlite3').read_bytes(), self.db.read_bytes())
        self.assertFalse(list(self.root.glob('.openrf-backup-*')))

    def test_wrong_missing_password(self):
        self.make()
        for password in (None, 'incorrect passphrase'):
            with self.subTest(password=password), self.assertRaises(ValueError):
                verify(self.output, passphrase=password)

    def test_truncation_append_reorder_and_bitflip(self):
        self.make()
        data = self.output.read_bytes()
        h, f = crypto.HEADER, crypto.FRAME
        changes = [data[:-1], data[:-f], data+b'x', data[:h]+data[h+f:h+2*f]+data[h:h+f]+data[h+2*f:],
                   data[:h+10]+bytes([data[h+10]^1])+data[h+11:],
                   data[:len(crypto.MAGIC)]+bytes([data[len(crypto.MAGIC)]^1])+data[len(crypto.MAGIC)+1:]]
        for i, content in enumerate(changes):
            self.output.write_bytes(content)
            with self.subTest(i=i), self.assertRaises(ValueError):
                verify(self.output, passphrase=PASSWORD)

    def test_fresh_salt_and_review_binding(self):
        self.make()
        review = verify(self.output, passphrase=PASSWORD)
        other = self.root/'other.orfbackup'
        self.make(other)
        self.assertNotEqual(self.output.read_bytes()[:crypto.HEADER], other.read_bytes()[:crypto.HEADER])
        with self.assertRaisesRegex(ValueError, 'changed since review'):
            recover(other, self.root/'recovered', confirmation=CONFIRMATION,
                    expected_review=review['review_id'], passphrase=PASSWORD)
        self.assertFalse((self.root/'recovered').exists())

    def test_plain_compatibility_and_downgrade(self):
        plain = self.root/'old.zip'
        create(self.db, plain, confirmation='CREATE PRIVATE BACKUP')
        self.assertFalse(verify(plain)['authenticated'])
        with self.assertRaises(ValueError):
            verify(plain, passphrase=PASSWORD)
        plain.rename(self.output)
        with self.assertRaises(ValueError):
            verify(self.output)

    def test_no_fallback_and_cleanup(self):
        with self.assertRaises(ValueError):
            create(self.db, self.output, confirmation='CREATE PRIVATE BACKUP')
        with patch('openrf.local_backup_crypto.Writer.finish', side_effect=OSError('fixture')):
            with self.assertRaises(OSError):
                self.make()
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.root.glob('.openrf-backup-*')))

    def test_frame_boundaries_and_seek(self):
        for length in (0, 1, crypto.CHUNK, crypto.CHUNK+1):
            with self.subTest(length=length):
                payload = os.urandom(length)
                sink = io.BytesIO()
                writer = crypto.Writer(sink, PASSWORD)
                writer.write(payload)
                writer.finish()
                reader = crypto.Reader(sink, len(sink.getvalue()), PASSWORD, length)
                self.assertEqual(reader.read(), payload)
                reader.seek(-min(10,length), 2)
                self.assertEqual(reader.read(), payload[length-min(10,length):])
                if length:
                    with self.assertRaises(ValueError):
                        crypto.Reader(sink, len(sink.getvalue()), PASSWORD, length-1)

    def test_preview_mode_bound(self):
        preview = create(self.db, self.root/'old.zip', preview=True)
        with self.assertRaisesRegex(ValueError, 'inventory changed'):
            create(self.db, self.output, confirmation='CREATE PRIVATE BACKUP', passphrase=PASSWORD,
                   expected_plan=preview['plan_id'])

    def test_missing_crypto_fails_closed(self):
        import builtins
        real_import = builtins.__import__
        def blocked(name, *args, **kwargs):
            if name.startswith('cryptography'):
                raise ImportError('fixture missing optional dependency')
            return real_import(name, *args, **kwargs)
        with patch('builtins.__import__', side_effect=blocked):
            with self.assertRaisesRegex(ValueError, 'optional cryptography'):
                self.make()
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.root.glob('.openrf-backup-*')))
        self.make()
        with patch('builtins.__import__', side_effect=blocked):
            with self.assertRaisesRegex(ValueError, 'optional cryptography'):
                verify(self.output, passphrase=PASSWORD)

    def test_damaged_recovery_never_creates_destination(self):
        self.make()
        reviewed = verify(self.output, passphrase=PASSWORD)
        blob = self.output.read_bytes()
        self.output.write_bytes(blob[:-1]+bytes([blob[-1]^1]))
        target = self.root/'recovered'
        with self.assertRaisesRegex(ValueError, 'could not be authenticated'):
            recover(self.output, target, confirmation=CONFIRMATION,
                    expected_review=reviewed['review_id'], passphrase=PASSWORD)
        self.assertFalse(target.exists())

    def test_zip64(self):
        with patch('zipfile.ZIP64_LIMIT', 100):
            self.make()
        self.assertTrue(verify(self.output, passphrase=PASSWORD)['authenticated'])


class PromptTests(unittest.TestCase):
    def test_no_echo_fallback(self):
        import warnings
        import getpass
        with patch('getpass.getpass', side_effect=lambda _: warnings.warn('no tty', getpass.GetPassWarning)):
            with self.assertRaisesRegex(ValueError, 'non-echoing'):
                crypto.prompt('secret')
