"""D2 disposable real-schema restore/rollback and fault tests."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from openrf.local_backup import create
from openrf.local_recovery import recover, verify, CONFIRMATION
from openrf.local_restore import operate, RESTORE, ROLLBACK, PREFIX
from openrf.restore import exclusive_lock, lock_path
from openrf.storage import Repository
from openrf.vault_crypto import available


class LocalRestoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root/'data/openrf.sqlite3'
        Repository(self.db)
        self.set_name('old')
        self.archive = self.root/'backup.zip'
        self.copy = self.root/'copy'
        self.make_archive()
        self.set_name('new')
        self.secret = self.db.parent/'owner-password.json'
        self.secret.write_bytes(b'current owner only')
        self.guest = self.db.parent/'.survival-library.sqlite3.guest-security'
        self.guest.mkdir()
        (self.guest/'participants.sqlite3').write_bytes(b'current authorization only')
        self.original = self.db.read_bytes()

    def set_name(self, name):
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute('DELETE FROM sessions')
            con.execute("INSERT INTO sessions(name, started_at) VALUES (?, '2026-01-01T00:00:00Z')", (name,))

    def name(self):
        with closing(sqlite3.connect(self.db.as_uri()+'?mode=ro&immutable=1', uri=True)) as con:
            return con.execute('SELECT name FROM sessions').fetchone()[0]

    def make_archive(self, password=None):
        create(self.db, self.archive, confirmation='CREATE PRIVATE BACKUP', passphrase=password)
        recover(self.archive, self.copy, confirmation=CONFIRMATION,
                expected_review=verify(self.archive, passphrase=password)['review_id'], passphrase=password)

    def preview(self, **kw):
        return operate(self.db, archive=self.archive, recovered=self.copy, **kw)

    def apply(self, plan=None, **kw):
        plan = plan or self.preview(**kw)
        return operate(self.db, archive=self.archive, recovered=self.copy, preview=False,
                       expected_plan=plan['plan_id'], confirmation=RESTORE, **kw)

    def test_round_trip_and_preserved_credentials(self):
        plan = self.preview()
        self.assertFalse(plan['live_restore_performed'])
        self.assertEqual(self.db.read_bytes(), self.original)
        self.assertFalse(list(self.db.parent.glob(PREFIX+'*')))
        result = self.apply(plan)
        self.assertEqual(self.name(), 'old')
        tx = Path(result['rollback_directory'])
        self.assertEqual((tx/'before.sqlite3').read_bytes(), self.original)
        self.assertEqual(tx.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.db.stat().st_mode & 0o777, 0o600)
        rollback = operate(self.db, transaction=tx)
        self.assertTrue(rollback['matches_original_replacement'])
        result2 = operate(self.db, transaction=tx, preview=False, confirmation=ROLLBACK, expected_plan=rollback['plan_id'])
        self.assertEqual(self.name(), 'new')
        self.assertTrue((Path(result2['rollback_directory'])/'before.sqlite3').exists())
        self.assertEqual(self.secret.read_bytes(), b'current owner only')
        self.assertEqual((self.guest/'participants.sqlite3').read_bytes(), b'current authorization only')
        self.assertTrue((tx/'before.sqlite3').exists())

    def test_rollback_after_new_records_keeps_newer_copy(self):
        tx = Path(self.apply()['rollback_directory'])
        self.set_name('after restore')
        newer = self.db.read_bytes()
        plan = operate(self.db, transaction=tx)
        self.assertFalse(plan['matches_original_replacement'])
        result = operate(self.db, transaction=tx, preview=False, confirmation=ROLLBACK, expected_plan=plan['plan_id'])
        self.assertEqual((Path(result['rollback_directory'])/'before.sqlite3').read_bytes(), newer)
        self.assertEqual(self.name(), 'new')

    def test_explicit_confirmation(self):
        with self.assertRaisesRegex(ValueError, 'Explicit'):
            operate(self.db, archive=self.archive, recovered=self.copy, preview=False)
        self.assertEqual(self.db.read_bytes(), self.original)

    def test_changed_live_after_preview(self):
        plan = self.preview()
        self.set_name('later')
        with self.assertRaisesRegex(ValueError, 'Plan changed'):
            self.apply(plan)
        self.assertEqual(self.name(), 'later')

    def test_changed_recovery_copy(self):
        path = self.copy/'data/openrf.sqlite3'
        path.write_bytes(b'tampered')
        with self.assertRaises(ValueError):
            self.preview()
        self.assertEqual(self.db.read_bytes(), self.original)

    def test_schema_mismatch(self):
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute('CREATE TABLE another_schema (x TEXT)')
        with self.assertRaisesRegex(ValueError, 'schemas differ'):
            self.preview()

    def test_sidecar_refusal(self):
        sidecar = Path(str(self.db)+'-wal')
        sidecar.write_bytes(b'preserve me')
        with self.assertRaisesRegex(ValueError, 'sidecars'):
            self.preview()
        self.assertEqual(sidecar.read_bytes(), b'preserve me')

    def test_running_lock_and_cli_startup_no_init(self):
        with exclusive_lock(self.db):
            with self.assertRaisesRegex(ValueError, 'running'):
                self.preview()
            with patch('openrf.server.Repository._initialize', side_effect=AssertionError('must not initialize')):
                from openrf.server import create_server
                with self.assertRaisesRegex(ValueError, 'running'):
                    create_server(self.db, port=0)
        self.assertEqual(self.db.read_bytes(), self.original)

    def test_symlink_lock_rejected(self):
        lock_path(self.db).unlink()
        lock_path(self.db).symlink_to(self.secret)
        with self.assertRaises(OSError):
            self.preview()
        self.assertEqual(self.secret.read_bytes(), b'current owner only')

    def test_failed_replace_preserves_verified_safety(self):
        plan = self.preview()
        with patch('openrf.local_restore.os.replace', side_effect=OSError('simulated replacement failure')):
            with self.assertRaisesRegex(OSError, 'simulated'):
                self.apply(plan)
        self.assertEqual(self.db.read_bytes(), self.original)
        tx, = self.db.parent.glob(PREFIX+'*')
        self.assertEqual((tx/'before.sqlite3').read_bytes(), self.original)
        self.assertTrue((tx/'ROLLBACK.json').is_file())

    def test_full_server_restart_after_restore(self):
        from openrf.server import create_server
        server = create_server(self.db, port=0)
        self.assertTrue(server.server_close())
        self.set_name('server backup')
        self.archive = self.root/'server-backup.zip'
        self.copy = self.root/'server-copy'
        self.make_archive()
        self.set_name('after server backup')
        self.apply()
        server = create_server(self.db, port=0)
        try:
            self.assertEqual(self.name(), 'server backup')
        finally:
            self.assertTrue(server.server_close())

    def test_missing_target_is_not_created(self):
        self.db.unlink()
        with self.assertRaises(FileNotFoundError):
            self.preview()
        self.assertFalse(self.db.exists())

    def test_insufficient_space_preserves_live(self):
        from types import SimpleNamespace
        plan = self.preview()
        with patch('openrf.local_restore.os.fstatvfs', return_value=SimpleNamespace(f_bavail=0, f_frsize=4096)):
            with self.assertRaisesRegex(ValueError, 'Insufficient free space'):
                self.apply(plan)
        self.assertEqual(self.db.read_bytes(), self.original)
        self.assertFalse(list(self.db.parent.glob(PREFIX+'*')))

    def test_archive_changed_after_preview(self):
        plan = self.preview()
        self.archive.write_bytes(b'not an archive')
        with self.assertRaises(ValueError):
            self.apply(plan)
        self.assertEqual(self.db.read_bytes(), self.original)

    def test_tampered_rollback(self):
        tx = Path(self.apply()['rollback_directory'])
        receipt = tx/'ROLLBACK.json'
        data = json.loads(receipt.read_text())
        data['before_sha256'] = '0'*64
        receipt.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'does not match receipt'):
            operate(self.db, transaction=tx)
        self.assertEqual(self.name(), 'old')

    def test_cli_preview_no_change(self):
        result = subprocess.run([sys.executable, '-m', 'openrf.local_restore', '--db', str(self.db), '--backup', str(self.archive), '--recovered', str(self.copy)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout)['live_restore_performed'])
        self.assertEqual(self.db.read_bytes(), self.original)

    @unittest.skipUnless(available(), 'optional cryptography unavailable')
    def test_encrypted_restore(self):
        self.archive = self.root/'encrypted.orfbackup'
        self.copy = self.root/'encrypted-copy'
        self.set_name('encrypted old')
        password = 'synthetic restore passphrase'
        self.make_archive(password)
        self.set_name('new')
        with self.assertRaises(ValueError):
            self.preview(passphrase='wrong synthetic passphrase')
        plan = self.preview(passphrase=password)
        self.assertTrue(plan['authenticated'])
        self.apply(plan, passphrase=password)
        self.assertEqual(self.name(), 'encrypted old')
