"""Fail-closed coverage gate and safety-critical fault-path regressions."""
import base64
from contextlib import closing
from email.message import Message
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from openrf import local_auth, receive_lifecycle, restore, response_security
from openrf.storage import Repository
from tools.check_backend_coverage import CRITICAL_FLOORS, check_floors


class CoverageGateTests(unittest.TestCase):
    def report(self):
        summary = dict(num_statements=100, covered_lines=100,
                       num_branches=100, covered_branches=100)
        return {'meta': {'branch_coverage': True}, 'totals': dict(summary),
                'files': {name: {'summary': dict(summary)} for name in CRITICAL_FLOORS}}

    def test_full_report_passes(self):
        check_floors(self.report())

    def test_total_and_module_regressions_fail(self):
        report = self.report()
        report['totals']['covered_branches'] = 50
        with self.assertRaisesRegex(ValueError, 'overall'):
            check_floors(report)
        report = self.report()
        report['files']['openrf/local_auth.py']['summary']['covered_branches'] = 60
        with self.assertRaisesRegex(ValueError, 'local_auth'):
            check_floors(report)

    def test_new_security_module_floors_are_enforced(self):
        for name, floor in (('openrf/router.py', 95.0),
                            ('openrf/request_errors.py', 90.0),
                            ('openrf/static_resources.py', 90.0)):
            with self.subTest(module=name):
                self.assertGreaterEqual(CRITICAL_FLOORS[name], floor)
                report = self.report()
                report['files'][name]['summary']['covered_branches'] = 0
                with self.assertRaisesRegex(ValueError, name):
                    check_floors(report)
                del report['files'][name]
                with self.assertRaisesRegex(ValueError, 'Missing coverage'):
                    check_floors(report)

    def test_missing_module_and_disabled_branches_fail(self):
        report = self.report()
        report['meta']['branch_coverage'] = False
        with self.assertRaisesRegex(ValueError, 'Branch coverage'):
            check_floors(report)
        report = self.report()
        del report['files']['openrf/local_auth.py']
        with self.assertRaisesRegex(ValueError, 'Missing coverage'):
            check_floors(report)

    def test_empty_and_inconsistent_totals_fail(self):
        for summary in (dict(num_statements=0, covered_lines=0, num_branches=0, covered_branches=0),
                        dict(num_statements=1, covered_lines=2, num_branches=0, covered_branches=0)):
            report = self.report()
            report['totals'] = summary
            with self.assertRaisesRegex(ValueError, 'coverage counts'):
                check_floors(report)


class AuthPolicyTests(unittest.TestCase):
    def test_malformed_and_oversized_auth(self):
        token = local_auth.new_token()
        for value in ('Bearer', 'Bearer café', 'Basic é', 'Basic !!!!', 'Bearer ' + 'a'*513):
            with self.subTest(value=value):
                headers = Message()
                headers['Authorization'] = value
                self.assertFalse(local_auth.authorized(headers, token))
        for value in ('bEaReR ' + token, 'bAsIc ' + base64.b64encode(('openrf:'+token).encode()).decode()):
            headers = Message()
            headers['Authorization'] = value
            self.assertTrue(local_auth.authorized(headers, token))

    def test_cleanup_missing_and_oversized_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = local_auth.credential_path(8765, Path(tmp))
            token = local_auth.new_token()
            local_auth.remove_token(path, token)
            local_auth.publish_token(path, token)
            path.write_text('x'*129)
            local_auth.remove_token(path, token)
            self.assertEqual(path.read_text(), 'x'*129)
            path.unlink()
            local_auth.remove_token(path, token)

    def test_publish_failure_does_not_destroy_existing_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = local_auth.credential_path(8765, Path(tmp))
            original = local_auth.new_token()
            local_auth.publish_token(path, original)
            with patch('openrf.local_auth.os.replace', side_effect=OSError('fixture failure')):
                with self.assertRaises(OSError):
                    local_auth.publish_token(path, local_auth.new_token())
            self.assertEqual(path.read_text(), original+'\n')
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_report_and_error_csp_do_not_gain_shell_privileges(self):
        policy = response_security.response_policy
        self.assertEqual(policy('/api/report', 'Text/HTML; charset=utf-8', 200), response_security.REPORT_POLICY)
        self.assertEqual(policy('/', 'text/html', 403), response_security.INERT_POLICY)
        self.assertEqual(policy('/static/app.js', 'application/javascript', 200), response_security.SCRIPT_POLICY)
        self.assertIn("frame-src 'none'", response_security.SCRIPT_POLICY)
        self.assertEqual(policy('/index.html', 'text/html', 200), response_security.SHELL_POLICY)


class RestoreFaultTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.live = self.root / 'live.sqlite3'
        self.replacement = self.root / 'replacement.sqlite3'
        for path, value in ((self.live, 'original'), (self.replacement, 'replacement')):
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('CREATE TABLE fixture (value TEXT)')
                db.execute('INSERT INTO fixture VALUES (?)', (value,))
        self.original = self.live.read_bytes()

    def test_refuse_sidecar_and_lock_without_replacement(self):
        with patch('openrf.restore.decrypt_preview', return_value=({}, self.replacement.read_bytes())):
            with restore.exclusive_lock(self.live):
                with self.assertRaisesRegex(ValueError, 'holds the database lock'):
                    restore.restore(self.live, b'fixture', 'fixture', 'RESTORE OPENRF')
            sidecar = Path(str(self.live)+'-wal')
            sidecar.touch()
            with self.assertRaisesRegex(ValueError, 'sidecar'):
                restore.restore(self.live, b'fixture', 'fixture', 'RESTORE OPENRF')
        self.assertEqual(self.live.read_bytes(), self.original)
        self.assertTrue(sidecar.exists())

    def test_invalid_replacement_removes_temporary_file(self):
        with patch('openrf.restore.decrypt_preview', return_value=({}, b'not sqlite')):
            with self.assertRaises(sqlite3.DatabaseError):
                restore.restore(self.live, b'fixture', 'fixture', 'RESTORE OPENRF')
        self.assertEqual(self.live.read_bytes(), self.original)
        self.assertFalse(list(self.root.glob('.openrf-restore-*.sqlite3')))

    def test_post_replace_integrity_failure_rolls_back(self):
        real_check = restore._quick_check
        def verify(path):
            if path == self.live and path.read_bytes() != self.original:
                raise ValueError('injected integrity failure')
            real_check(path)
        with patch('openrf.restore.decrypt_preview', return_value=({}, self.replacement.read_bytes())), \
             patch('openrf.restore._quick_check', side_effect=verify):
            with self.assertRaisesRegex(ValueError, 'injected integrity failure'):
                restore.restore(self.live, b'fixture', 'fixture', 'RESTORE OPENRF')
        with closing(sqlite3.connect(self.live)) as db:
            self.assertEqual(db.execute('SELECT value FROM fixture').fetchone()[0], 'original')
            self.assertEqual(db.execute('PRAGMA quick_check').fetchone()[0], 'ok')
        self.assertFalse(list(self.root.glob('.openrf-restore-*.sqlite3')))

    def test_success_retains_consistent_private_safety_copy(self):
        with patch('openrf.restore.decrypt_preview', return_value=({}, self.replacement.read_bytes())):
            result = restore.restore(self.live, b'fixture', 'fixture', 'RESTORE OPENRF')
        self.assertTrue(result['restored'])
        safety = Path(result['safety_copy'])
        self.assertEqual(safety.stat().st_mode & 0o777, 0o600)
        for path, expected in ((self.live, 'replacement'), (safety, 'original')):
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('SELECT value FROM fixture').fetchone()[0], expected)
                self.assertEqual(db.execute('PRAGMA quick_check').fetchone()[0], 'ok')

    def test_confirmation_and_missing_database_reject_before_decryption(self):
        with patch('openrf.restore.decrypt_preview') as decrypt:
            with self.assertRaisesRegex(ValueError, 'confirmation'):
                restore.restore(self.live, b'fixture', 'fixture', 'wrong')
            with self.assertRaisesRegex(ValueError, 'must already exist'):
                restore.restore(self.root / 'missing.sqlite3', b'fixture', 'fixture', 'RESTORE OPENRF')
            decrypt.assert_not_called()
        self.assertEqual(self.live.read_bytes(), self.original)

    def test_cli_preview_never_modifies_database(self):
        backup = self.root / 'fixture.orfbak'
        backup.write_bytes(b'fixture')
        with patch('openrf.restore.getpass.getpass', return_value='fixture'), \
             patch('openrf.restore.decrypt_preview', return_value=({'counts': {}}, b'fixture')), \
             patch('openrf.restore.restore') as replace:
            self.assertEqual(restore.main(['--backup', str(backup), '--db', str(self.live), '--preview']), 0)
            replace.assert_not_called()
        self.assertEqual(self.live.read_bytes(), self.original)

    def test_repository_transaction_rolls_back_and_closes(self):
        repo = Repository(self.root / 'repo.sqlite3')
        with self.assertRaisesRegex(RuntimeError, 'fixture abort'):
            with repo._connect() as db:
                db.execute('INSERT INTO sessions(name, started_at) VALUES (?, ?)', ('fixture', '2026-01-01'))
                raise RuntimeError('fixture abort')
        with self.assertRaises(sqlite3.ProgrammingError):
            db.execute('SELECT 1')
        self.assertEqual(repo.sessions(), [])


class ReceiverFaultTests(unittest.TestCase):
    def test_poll_failure_and_live_pipes_preserved(self):
        process = Mock()
        process.poll.side_effect = OSError('fixture')
        self.assertFalse(receive_lifecycle.exited(process))
        self.assertFalse(receive_lifecycle.close_exited_pipes(process))
        process.stdout.close.assert_not_called()

    def test_worker_cannot_join_itself(self):
        process = Mock()
        process.poll.return_value = None
        self.assertFalse(receive_lifecycle.stop_receiver(process, threading.current_thread()))
        process.terminate.assert_called_once()
        process.stdout.close.assert_not_called()

    def test_timeout_retains_owned_pipes(self):
        process = Mock()
        process.poll.return_value = None
        process.wait.side_effect = subprocess.TimeoutExpired('fixture', 0)
        self.assertFalse(receive_lifecycle.stop_receiver(process, None, timeout=0))
        process.kill.assert_called_once()
        process.stdout.close.assert_not_called()

    def test_close_failure_not_reported_as_success(self):
        process = Mock()
        process.poll.return_value = 0
        process.stdin = None
        process.stdout.closed = False
        process.stdout.close.side_effect = OSError('fixture')
        self.assertFalse(receive_lifecycle.close_exited_pipes(process))
        process.stdout.close.assert_called_once()
