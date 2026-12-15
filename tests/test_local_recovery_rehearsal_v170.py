"""D1: repeatable recovery checks using real OpenRF data and isolated files."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing

from openrf.local_backup import create
from openrf.local_recovery import CONFIRMATION, check_copy, recover, verify
from openrf.storage import Repository
from openrf.vault_crypto import available


class RecoveryRehearsal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / 'data'
        self.db = self.data / 'openrf.sqlite3'
        Repository(self.db)
        # Real main database schema, including a synthetic saved session.
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("INSERT INTO sessions(name, started_at) VALUES ('recovery drill', '2026-01-01T00:00:00Z')")
        maps = self.data / 'maps'
        maps.mkdir()
        (maps / 'test.json').write_text('{}')
        security = self.data / '.survival-library.sqlite3.guest-security'
        security.mkdir()
        (security / 'participants.sqlite3').write_bytes(b'not included')
        (self.data / 'owner-password.json').write_bytes(b'not included')
        self.archive = self.root / 'backup.zip'
        self.copy = self.root / 'recovered'
        self.make_copy()

    def make_copy(self, password=None):
        create(self.db, self.archive, ('records', 'maps'), confirmation='CREATE PRIVATE BACKUP', passphrase=password)
        review = verify(self.archive, passphrase=password)
        recover(self.archive, self.copy, confirmation=CONFIRMATION, expected_review=review['review_id'], passphrase=password)

    def test_recheck_is_read_only_and_excludes_security(self):
        source = self.db.read_bytes()
        recovered = self.copy / 'data/openrf.sqlite3'
        snapshot = {p.relative_to(self.copy): (p.read_bytes(), p.stat().st_mtime_ns) for p in self.copy.rglob('*') if p.is_file()}
        report = check_copy(self.archive, self.copy)
        self.assertTrue(report['copy_verified'])
        self.assertFalse(report['live_restore_performed'])
        self.assertEqual(report['groups_checked']['records'], {'files_checked': 1, 'sqlite_checked': 1})
        self.assertEqual(report['groups_checked']['maps'], {'files_checked': 1, 'sqlite_checked': 0})
        with closing(sqlite3.connect(recovered.as_uri()+'?mode=ro&immutable=1', uri=True)) as conn:
            self.assertEqual(conn.execute('SELECT name FROM sessions').fetchone(), ('recovery drill',))
        self.assertEqual(self.db.read_bytes(), source)
        self.assertEqual(snapshot, {p.relative_to(self.copy): (p.read_bytes(), p.stat().st_mtime_ns) for p in self.copy.rglob('*') if p.is_file()})
        self.assertFalse((self.copy/'data/owner-password.json').exists())
        self.assertFalse((self.copy/'data/.survival-library.sqlite3.guest-security').exists())

    def test_changed_member(self):
        (self.copy/'data/maps/test.json').write_text('[]')
        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
            check_copy(self.archive, self.copy)

    def test_changed_database(self):
        target = self.copy/'data/openrf.sqlite3'
        with closing(sqlite3.connect(target)) as conn, conn:
            conn.execute("UPDATE sessions SET name='modified'")
        with self.assertRaisesRegex(ValueError, 'checksum mismatch|size mismatch'):
            check_copy(self.archive, self.copy)

    def test_cli(self):
        result = subprocess.run([sys.executable, '-m', 'openrf.local_recovery', '--backup', str(self.archive),
                                 '--check-copy', str(self.copy)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)['copy_verified'])

    def test_wrong_archive(self):
        other = self.root/'different.zip'
        create(self.db, other, ('records',), confirmation='CREATE PRIVATE BACKUP')
        with self.assertRaises(ValueError):
            check_copy(other, self.copy)

    def test_missing_member(self):
        (self.copy/'data/maps/test.json').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing'):
            check_copy(self.archive, self.copy)

    def test_unexpected_sidecar(self):
        (self.copy/'data/openrf.sqlite3-wal').write_bytes(b'')
        with self.assertRaises(ValueError):
            check_copy(self.archive, self.copy)

    def test_unexpected_directory(self):
        (self.copy/'extra').mkdir(mode=0o700)
        with self.assertRaisesRegex(ValueError, 'Unexpected'):
            check_copy(self.archive, self.copy)

    def test_missing_receipt(self):
        (self.copy/'RECOVERY-COMPLETE.json').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing'):
            check_copy(self.archive, self.copy)

    def test_forged_receipt(self):
        path = self.copy/'RECOVERY-COMPLETE.json'
        receipt = json.loads(path.read_text())
        receipt['review_id'] = '0'*64
        path.write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError, 'receipt does not match'):
            check_copy(self.archive, self.copy)

    def test_linked_member(self):
        target = self.copy/'data/maps/test.json'
        target.unlink()
        target.symlink_to(self.data/'maps/test.json')
        with self.assertRaises(ValueError):
            check_copy(self.archive, self.copy)

    def test_insecure_permissions(self):
        (self.copy/'data/maps/test.json').chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'owner-only'):
            check_copy(self.archive, self.copy)

    @unittest.skipUnless(available(), 'optional cryptography unavailable')
    def test_encrypted_rehearsal(self):
        self.archive = self.root/'encrypted.orfbackup'
        self.copy = self.root/'encrypted-copy'
        password = 'synthetic rehearsal passphrase'
        self.make_copy(password)
        self.assertTrue(check_copy(self.archive, self.copy, passphrase=password)['authenticated'])
        with self.assertRaises(ValueError):
            check_copy(self.archive, self.copy, passphrase='incorrect passphrase')
