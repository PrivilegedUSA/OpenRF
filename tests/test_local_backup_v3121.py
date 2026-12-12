import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from openrf.local_backup import create
from openrf.restore import exclusive_lock
from openrf.survival_library import Library


class LocalBackupTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.data = self.base/'data'
        self.data.mkdir()
        self.db = self.data/'main.sqlite3'
        with sqlite3.connect(self.db) as db:
            db.execute('CREATE TABLE records (value TEXT)')
            db.execute("INSERT INTO records VALUES ('sample')")
        db.close()
        self.out = self.base/'backup.zip'

    def create(self, groups=('records',)):
        return create(self.db, self.out, groups, confirmation='CREATE PRIVATE BACKUP')

    def test_preview_and_checksum(self):
        original = self.db.read_bytes()
        result = create(self.db, self.out, preview=True)
        self.assertEqual(result['files'], 1)
        self.assertFalse(self.out.exists())
        self.assertTrue(result['missing'])
        self.create()
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)
        with zipfile.ZipFile(self.out) as z:
            self.assertIsNone(z.testzip())
            manifest = json.loads(z.read('manifest.json'))
            self.assertFalse(manifest['encrypted'])
            data = z.read('data/main.sqlite3')
            self.assertEqual(data, original)
            self.assertEqual(manifest['members'][0]['sha256'], hashlib.sha256(data).hexdigest())
        self.assertEqual(self.db.read_bytes(), original)
        with self.assertRaisesRegex(ValueError, 'already exists'):
            self.create()

    def test_explicit_confirmation_and_lock(self):
        with self.assertRaisesRegex(ValueError, 'confirmation'):
            create(self.db, self.out)
        with exclusive_lock(self.db):
            with self.assertRaisesRegex(ValueError, 'running'):
                self.create()
        self.assertFalse(self.out.exists())

    def test_wal_refusal(self):
        with sqlite3.connect(self.db) as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute("INSERT INTO records VALUES ('wal')")
        try:
            with self.assertRaisesRegex(ValueError, 'sidecars'):
                self.create()
        finally:
            db.close()
        self.assertFalse(self.out.exists())

    def test_opt_in_vault_and_library(self):
        lib = self.base/'library'
        lib.mkdir()
        Library(self.data/'survival-library.sqlite3').set_root(lib)
        (lib/'book.pdf').write_bytes(b'book')
        (lib/'unknown.key').write_bytes(b'secret')
        vault = self.data/'main.sqlite3.personal-vault'
        vault.mkdir()
        (vault/'vault.orfv').write_bytes(b'encrypted fixture')
        (self.data/'identity').write_bytes(b'key')
        self.create(('records','library','vault'))
        with zipfile.ZipFile(self.out) as z:
            self.assertIn('library/book.pdf', z.namelist())
            self.assertIn('data/main.sqlite3.personal-vault/vault.orfv', z.namelist())
            self.assertNotIn('library/unknown.key', z.namelist())
            self.assertNotIn('data/identity', z.namelist())

    def test_unsafe_paths(self):
        maps = self.data/'maps'
        maps.mkdir()
        (maps/'link.json').symlink_to(self.db)
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            self.create(('maps',))
        with self.assertRaisesRegex(ValueError, 'outside'):
            create(self.db, self.data/'x.zip', preview=True)
        self.assertFalse(self.out.exists())

    def test_failed_copy_no_partial_output(self):
        with patch('openrf.local_backup.zipfile.ZipFile.writestr', side_effect=OSError('fixture')):
            with self.assertRaises(OSError):
                self.create()
        self.assertFalse(self.out.exists())
        self.assertFalse(list(self.base.glob('.openrf-backup-*')))

    def test_space_and_size_limits(self):
        with patch('openrf.local_backup.MAX_BYTES', 1):
            with self.assertRaisesRegex(ValueError, 'limit'):
                self.create()
        with patch('openrf.local_backup.os.fstatvfs') as free:
            free.return_value.f_bavail = 0
            free.return_value.f_frsize = 4096
            with self.assertRaisesRegex(ValueError, 'space'):
                self.create()
        self.assertFalse(self.out.exists())

    def test_map_catalog_and_category_summary(self):
        maps = self.data/'maps'
        maps.mkdir()
        (maps/'.openrf-map-areas.json').write_text('[]')
        (maps/'.unknown.json').write_text('{}')
        self.create(('records', 'maps'))
        with zipfile.ZipFile(self.out) as archive:
            self.assertIn('data/maps/.openrf-map-areas.json', archive.namelist())
            self.assertNotIn('data/maps/.unknown.json', archive.namelist())
            manifest = json.loads(archive.read('manifest.json'))
            self.assertEqual(manifest['categories']['maps'], {'files': 1, 'bytes': 2})

    def test_changed_external_library_identity(self):
        root = self.base/'library'
        root.mkdir()
        Library(self.data/'survival-library.sqlite3').set_root(root)
        root.rename(self.base/'original')
        root.mkdir()
        (root/'book.pdf').write_bytes(b'not the same library')
        with self.assertRaisesRegex(ValueError, 'identity changed'):
            self.create(('records', 'library'))
        self.assertFalse(self.out.exists())

    def test_unsafe_lock_file(self):
        (self.data/'.openrf-restore.lock').symlink_to(self.db)
        with self.assertRaisesRegex(ValueError, 'Unsafe recovery lock'):
            self.create()
        self.assertFalse(self.out.exists())

    def test_reviewed_inventory_change_refused(self):
        preview = create(self.db, self.out, preview=True)
        with sqlite3.connect(self.db) as db:
            db.execute("INSERT INTO records VALUES ('changed')")
        db.close()
        with self.assertRaisesRegex(ValueError, 'changed since preview'):
            create(self.db, self.out, confirmation='CREATE PRIVATE BACKUP', expected_plan=preview['plan_id'])
        self.assertFalse(self.out.exists())
