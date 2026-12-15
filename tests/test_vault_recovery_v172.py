"""D3 disposable recovery, confidentiality and read-only verification tests."""
import base64
from contextlib import redirect_stdout, redirect_stderr
import getpass
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from openrf import vault_crypto as crypto, vault_records as records
from openrf.local_backup import create
from openrf.local_recovery import CONFIRMATION, check_copy, recover, verify
from openrf.personal_vault import PersonalVault, FILENAME, MARKER, MAX_SIZE
from openrf.storage import Repository
from openrf.vault_recovery import main, prompt, read_copy, verify_copy

PASSWORD = 'disposable original passphrase'
NEW = 'disposable rotated passphrase'


class CopyInputTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_reject_link_and_fifo(self):
        raw = self.root/'raw.orfv'
        raw.write_bytes(b'x'*100)
        link = self.root/'link.orfv'
        link.symlink_to(raw)
        with self.assertRaises(OSError): read_copy(link)
        parent = self.root/'linkdir'
        parent.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(OSError): read_copy(parent/'raw.orfv')
        hard = self.root/'hard.orfv'
        os.link(raw, hard)
        with self.assertRaises(ValueError): read_copy(raw)
        fifo = self.root/'fifo.orfv'
        os.mkfifo(fifo)
        with self.assertRaises(ValueError): read_copy(fifo)
        with self.assertRaises((OSError, ValueError)): read_copy(self.root)

    def test_size_bounds(self):
        f = self.root/'raw.orfv'
        f.write_bytes(b'x')
        with self.assertRaises(ValueError): read_copy(f)
        with f.open('wb') as out: out.truncate(MAX_SIZE+1)
        with self.assertRaises(ValueError): read_copy(f)

    def test_changed_file(self):
        f = self.root/'raw.orfv'
        f.write_bytes(b'x'*100)
        signature = PersonalVault.signature
        with patch('openrf.vault_recovery.PersonalVault.signature', side_effect=[signature(f.stat()), (1,2,3,4,5)]):
            with self.assertRaisesRegex(ValueError, 'changed'): read_copy(f)

    def test_no_echo_fallback(self):
        import warnings
        def unsafe(_label):
            warnings.warn('fallback', getpass.GetPassWarning)
            self.fail('must not reach visible input')
        with patch('openrf.vault_recovery.getpass.getpass', side_effect=unsafe):
            with self.assertRaises(getpass.GetPassWarning): prompt('Test: ')

    def test_missing_backend_refuses_before_prompt(self):
        with patch('openrf.vault_recovery.crypto.available', return_value=False), patch('openrf.vault_recovery.prompt') as p, redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error: main(['--backup','missing.orfv'])
            self.assertEqual(error.exception.code, 1)
            p.assert_not_called()


@unittest.skipUnless(crypto.available(), 'Optional crypto backend unavailable')
class VaultRecoveryAcceptance(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.now = 100
        self.data = self.root/'data'
        self.data.mkdir()
        self.db = self.data/'source.db'
        self.vault = PersonalVault(self.db, clock=lambda: self.now)
        self.target = PersonalVault(self.root/'target.db', clock=lambda: self.now)
        self.call('create'); self.call('unlock')
        self.call('add', kind='note', title='private test title', content='private test content')
        self.call('add', kind='record', title='test record', content='synthetic record')
        self.call('add', kind='document', title='test document', content=base64.b64encode(b'\x00\xffsynthetic document').decode())
        self.backup = self.root/'export.orfv'
        self.backup.write_bytes(base64.b64decode(self.call('backup')['backup']))
        self.live = self.data/self.vault.dirname/FILENAME
        self.recovered = self.root/self.target.dirname/FILENAME

    def call(self, action, vault=None, password=PASSWORD, **fields):
        self.now += 6
        return (vault or self.vault).change({'action':action,'confirmed':True,'passphrase':password,**fields})

    def restore(self):
        self.call('restore', self.target, backup=base64.b64encode(self.backup.read_bytes()).decode())

    def test_authenticated_read_only_and_no_disclosure(self):
        before = self.backup.read_bytes(), self.backup.stat().st_mtime_ns, self.live.read_bytes()
        result = verify_copy(self.backup, PASSWORD)
        self.assertTrue(result['backup_authenticated']); self.assertTrue(result['record_schema_valid'])
        self.assertIsNone(result['records_match']); self.assertFalse(result['freshness_verified'])
        self.assertFalse(result['live_restore_performed'])
        self.assertNotIn('private', json.dumps(result)); self.assertNotIn(PASSWORD, json.dumps(result))
        self.assertEqual(before, (self.backup.read_bytes(), self.backup.stat().st_mtime_ns, self.live.read_bytes()))
        self.assertFalse(self.recovered.exists())

    def test_reencrypted_recovery_and_rotation(self):
        self.restore()
        self.assertNotEqual(self.backup.read_bytes(), self.recovered.read_bytes())
        self.assertTrue(verify_copy(self.backup, PASSWORD, compare=self.recovered, compare_passphrase=PASSWORD)['records_match'])
        self.call('unlock', self.target)
        self.call('rotate', self.target, new_passphrase=NEW)
        self.assertTrue(verify_copy(self.backup, PASSWORD, compare=self.recovered, compare_passphrase=NEW)['records_match'])
        with self.assertRaises(ValueError): verify_copy(self.recovered, PASSWORD)

    def test_valid_but_different_records(self):
        self.restore(); self.call('unlock', self.target)
        item = self.call('list', self.target)['records'][0]
        self.call('update', self.target, id=item['id'], kind='note', title=item['title'], content='changed')
        self.assertFalse(verify_copy(self.backup, PASSWORD, compare=self.recovered, compare_passphrase=PASSWORD)['records_match'])

    def test_wrong_password_tamper_invalid_schema(self):
        with self.assertRaises(ValueError): verify_copy(self.backup, NEW)
        damaged = self.root/'bad.orfv'
        raw = self.backup.read_bytes()
        damaged.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        with self.assertRaises(ValueError): verify_copy(damaged, PASSWORD)
        damaged.write_bytes(crypto.seal(b'{"format":1,"format":1,"records":[]}', PASSWORD))
        with self.assertRaises(ValueError): verify_copy(damaged, PASSWORD)
        with self.assertRaises(ValueError): verify_copy(self.backup, PASSWORD, compare=damaged, compare_passphrase=PASSWORD)
        self.assertEqual(self.backup.read_bytes(), raw)

    def test_empty_marker_and_empty_schema_equivalent(self):
        first, second = self.root/'empty1.orfv', self.root/'empty2.orfv'
        first.write_bytes(crypto.seal(MARKER, PASSWORD)); second.write_bytes(crypto.seal(records.encode([]), NEW))
        self.assertTrue(verify_copy(first,PASSWORD,compare=second,compare_passphrase=NEW)['records_match'])

    def test_outer_backup_recovery_authenticates_inner_vault(self):
        Repository(self.db)
        archive = self.root/'device.orfbackup'; target = self.root/'isolated'
        create(self.db, archive, ('records','vault'), confirmation='CREATE PRIVATE BACKUP', passphrase=NEW)
        review = verify(archive, passphrase=NEW)
        recover(archive,target,confirmation=CONFIRMATION,expected_review=review['review_id'],passphrase=NEW)
        self.assertTrue(check_copy(archive,target,passphrase=NEW)['copy_verified'])
        extracted = target/'data'/self.vault.dirname/FILENAME
        self.assertTrue(verify_copy(self.backup,PASSWORD,compare=extracted,compare_passphrase=PASSWORD)['records_match'])
        with self.assertRaises(ValueError): verify_copy(extracted,NEW)
        self.assertEqual(self.live.read_bytes(), self.backup.read_bytes())

    def test_cli_success_mismatch_and_failure(self):
        output = io.StringIO()
        with patch('openrf.vault_recovery.prompt',return_value=PASSWORD), redirect_stdout(output):
            self.assertEqual(main(['--backup',str(self.backup)]),0)
        self.assertTrue(json.loads(output.getvalue())['backup_authenticated'])
        self.assertNotIn(str(self.backup),output.getvalue())
        other = self.root/'empty.orfv'; other.write_bytes(crypto.seal(MARKER, PASSWORD))
        with patch('openrf.vault_recovery.prompt',return_value=PASSWORD), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(['--backup',str(self.backup),'--compare',str(other)]),2)
            self.assertFalse(json.loads(out.getvalue())['records_match'])
        with patch('openrf.vault_recovery.prompt',return_value=NEW), redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(SystemExit) as e: main(['--backup',str(self.backup)])
            self.assertEqual(e.exception.code,1); self.assertEqual(out.getvalue(),'')
            self.assertNotIn(NEW,err.getvalue()); self.assertNotIn(str(self.backup),err.getvalue())
