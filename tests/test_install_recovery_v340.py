"""Recovery fault paths on disposable databases; no operator data or native tools."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from openrf import emergency_backup, restore
from openrf.emergency import EmergencyStore


class RecoveryFailureTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.live = self.root / 'live.sqlite3'
        replacement = self.root / 'backup.sqlite3'
        for path, value in ((self.live, 'original'), (replacement, 'replacement')):
            with closing(sqlite3.connect(path)) as db:
                db.execute('CREATE TABLE fixture (value TEXT)')
                db.execute('INSERT INTO fixture VALUES (?)', (value,))
                db.commit()
        self.original = self.live.read_bytes()
        self.replacement = replacement.read_bytes()

    def test_sidecar_refusal_preserves_all_files(self):
        for suffix in ('-wal', '-shm', '-journal'):
            with self.subTest(suffix=suffix):
                sidecar = Path(str(self.live) + suffix)
                sidecar.write_bytes(b'synthetic outstanding sidecar')
                with patch('openrf.restore.decrypt_preview', return_value=({}, self.replacement)):
                    with self.assertRaisesRegex(ValueError, 'sidecar'):
                        restore.restore(self.live, b'fixture', 'fixture', 'RESTORE OPENRF')
                self.assertEqual(self.live.read_bytes(), self.original)
                self.assertEqual(sidecar.read_bytes(), b'synthetic outstanding sidecar')
                self.assertFalse(list(self.root.glob('*.before-restore-*')))
                self.assertFalse(list(self.root.glob('.openrf-restore-*.sqlite3')))
                sidecar.unlink()

    def test_failed_atomic_replacement_preserves_original_and_safety_copy(self):
        with patch('openrf.restore.decrypt_preview', return_value=({}, self.replacement)), \
             patch('openrf.restore.os.replace', side_effect=OSError('fixture replacement failure')):
            with self.assertRaisesRegex(OSError, 'fixture replacement failure'):
                restore.restore(self.live, b'fixture', 'fixture', 'RESTORE OPENRF')
        self.assertEqual(self.live.read_bytes(), self.original)
        self.assertFalse(list(self.root.glob('.openrf-restore-*.sqlite3')))
        copies = list(self.root.glob('*.before-restore-*'))
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].stat().st_mode & 0o777, 0o600)
        with closing(sqlite3.connect(copies[0])) as db:
            self.assertEqual(db.execute('SELECT value FROM fixture').fetchone(), ('original',))
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchall(), [('ok',)])
        with restore.exclusive_lock(self.live):
            pass  # Failed restore released the recovery lock.

    @unittest.skipUnless(emergency_backup.available(), 'optional cryptography unavailable')
    def test_encrypted_snapshot_includes_committed_wal_and_preserves_newer_data(self):
        path = self.root / 'emergency.sqlite3'
        EmergencyStore(path)
        secret = 'synthetic fixture passphrase only'
        with closing(sqlite3.connect(path)) as writer:
            self.assertEqual(writer.execute('PRAGMA journal_mode=WAL').fetchone(), ('wal',))
            writer.execute('PRAGMA wal_autocheckpoint=0')
            writer.execute('INSERT INTO emergency_checkins (person,status,note,source,recorded_utc) '
                           'VALUES (?,?,?,?,?)', ('Synthetic committed record', 'SAFE', '',
                                                 'SELF_REPORTED', '2026-01-01T00:00:00+00:00'))
            writer.commit()
            self.assertGreater(Path(str(path) + '-wal').stat().st_size, 0)
            blob = emergency_backup.create(path, secret)
            self.assertEqual(emergency_backup.inspect(blob, secret)['counts']['emergency_checkins'], 1)
            with self.assertRaisesRegex(ValueError, 'sidecar'):
                restore.restore(path, blob, secret, 'RESTORE OPENRF')
        EmergencyStore(path).add_checkin({'person': 'Synthetic newer record', 'status': 'SAFE',
            'note': '', 'source': 'SELF_REPORTED', 'location': None})
        result = restore.restore(path, blob, secret, 'RESTORE OPENRF')
        self.assertEqual([r['person'] for r in EmergencyStore(path).checkins()], ['Synthetic committed record'])
        self.assertEqual({r['person'] for r in EmergencyStore(result['safety_copy']).checkins()},
                         {'Synthetic committed record', 'Synthetic newer record'})
