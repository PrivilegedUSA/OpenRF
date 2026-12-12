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
from openrf.local_recovery import CONFIRMATION, recover, verify


class LocalRecoveryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.data = self.base/'source'
        self.data.mkdir()
        self.db = self.data/'main.sqlite3'
        with sqlite3.connect(self.db) as conn:
            conn.execute('CREATE TABLE records (note TEXT)')
            conn.execute("INSERT INTO records VALUES ('sample')")
        conn.close()
        self.maps = self.data/'maps'
        self.maps.mkdir()
        (self.maps/'map.json').write_text('{}')
        self.archive = self.base/'backup.zip'
        create(self.db, self.archive, ('records','maps'), confirmation='CREATE PRIVATE BACKUP')
        self.target = self.base/'recovered'

    def rewrite(self, mutate):
        with zipfile.ZipFile(self.archive) as z:
            entries = {name:z.read(name) for name in z.namelist() if name != 'manifest.json'}
            manifest = json.loads(z.read('manifest.json'))
        mutate(entries, manifest)
        with zipfile.ZipFile(self.archive,'w') as z:
            for name, data in entries.items():
                z.writestr(name,data)
            z.writestr('manifest.json',json.dumps(manifest))

    def restore(self, report=None):
        return recover(self.archive, self.target, confirmation=CONFIRMATION,
                       expected_review=(report or verify(self.archive))['review_id'])

    def test_round_trip(self):
        original = self.db.read_bytes()
        report = verify(self.archive)
        self.assertTrue(report['verified'])
        self.assertFalse(report['authenticated'])
        self.assertFalse(report['sqlite_checked'])
        self.assertFalse(self.target.exists())
        receipt = self.restore(report)
        self.assertEqual(receipt['sqlite_files_checked'], 1)
        restored = self.target/'data/main.sqlite3'
        self.assertEqual(restored.read_bytes(), original)
        self.assertEqual(self.db.read_bytes(), original)
        self.assertEqual((self.target/'data/maps/map.json').read_text(),'{}')
        self.assertEqual(restored.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.target.stat().st_mode & 0o777,0o700)
        self.assertTrue(json.loads((self.target/'RECOVERY-COMPLETE.json').read_text())['recovered'])
        with sqlite3.connect(restored) as conn:
            self.assertEqual(conn.execute('SELECT note FROM records').fetchone(),('sample',))
        conn.close()

    def test_confirmation_and_existing_destination(self):
        report = verify(self.archive)
        with self.assertRaisesRegex(ValueError,'Explicit'):
            recover(self.archive,self.target,expected_review=report['review_id'])
        self.target.mkdir()
        (self.target/'keep').write_text('original')
        with self.assertRaises(FileExistsError):
            self.restore(report)
        self.assertEqual((self.target/'keep').read_text(),'original')

    def test_checksum_tamper(self):
        self.rewrite(lambda entries, manifest: entries.update({'data/maps/map.json':b'[]'}))
        with self.assertRaisesRegex(ValueError,'checksum'):
            verify(self.archive)
        self.assertFalse(self.target.exists())

    def test_extra_entry(self):
        self.rewrite(lambda entries, manifest: entries.update({'data/secret.key':b'x'}))
        with self.assertRaises(ValueError):
            verify(self.archive)

    def test_path_traversal(self):
        def mutate(entries, manifest):
            row = next(r for r in manifest['members'] if r['group']=='maps')
            name = 'data/maps/../../escape.json'
            entries[name] = entries.pop(row['name'])
            row['name'] = name
        self.rewrite(mutate)
        with self.assertRaisesRegex(ValueError,'Unsafe member path'):
            verify(self.archive)
        self.assertFalse((self.base/'escape.json').exists())

    def test_wrong_group(self):
        def mutate(entries, manifest):
            row = next(r for r in manifest['members'] if r['group']=='maps')
            row['group']='records'
        self.rewrite(mutate)
        with self.assertRaisesRegex(ValueError,'category'):
            verify(self.archive)

    def test_corrupt_sqlite_even_with_matching_hash(self):
        def mutate(entries, manifest):
            row = next(r for r in manifest['members'] if r['group']=='records')
            blob = b'X'*row['bytes']
            entries[row['name']] = blob
            row['sha256'] = hashlib.sha256(blob).hexdigest()
        self.rewrite(mutate)
        report = verify(self.archive)
        with self.assertRaises((sqlite3.DatabaseError, ValueError)):
            self.restore(report)
        self.assertFalse(self.target.exists())

    def test_changed_manifest_after_review(self):
        report = verify(self.archive)
        self.rewrite(lambda entries, manifest: manifest.update({'version':'0.3.0'}))
        with self.assertRaisesRegex(ValueError,'changed since review'):
            self.restore(report)
        self.assertFalse(self.target.exists())

    def test_failed_write_cleanup(self):
        report = verify(self.archive)
        with patch('openrf.local_recovery._write_member',side_effect=OSError('fixture')):
            with self.assertRaises(OSError):
                self.restore(report)
        self.assertFalse(self.target.exists())

    def test_unsafe_destination_and_capacity(self):
        report = verify(self.archive)
        other = self.base/'public'
        other.mkdir(mode=0o755)
        with self.assertRaisesRegex(ValueError,'private'):
            recover(self.archive,other/'new',confirmation=CONFIRMATION,expected_review=report['review_id'])
        with patch('openrf.local_recovery.os.fstatvfs') as free:
            free.return_value.f_bavail=0
            free.return_value.f_frsize=4096
            with self.assertRaisesRegex(ValueError,'space'):
                self.restore(report)
        self.assertFalse(self.target.exists())

    def test_symlink_archive_and_destination(self):
        link = self.base/'linked.zip'
        link.symlink_to(self.archive)
        with self.assertRaises(OSError):
            verify(link)
        self.target.symlink_to(self.data,target_is_directory=True)
        with self.assertRaises(FileExistsError):
            self.restore()
        self.assertTrue(self.target.is_symlink())

    def test_symlink_zip_member(self):
        with zipfile.ZipFile(self.archive) as z:
            manifest = z.read('manifest.json')
            entries = {n:z.read(n) for n in z.namelist() if n!='manifest.json'}
        with zipfile.ZipFile(self.archive,'w') as z:
            for name, data in entries.items():
                info = zipfile.ZipInfo(name)
                info.create_system=3
                info.external_attr=0o120777 << 16
                z.writestr(info,data)
            z.writestr('manifest.json',manifest)
        with self.assertRaisesRegex(ValueError,'unsafe ZIP'):
            verify(self.archive)

    def test_case_collisions(self):
        def mutate(entries, manifest):
            row = next(r for r in manifest['members'] if r['group']=='maps')
            other = dict(row, name='data/maps/MAP.json')
            entries[other['name']] = entries[row['name']]
            manifest['members'].append(other)
            manifest['files'] += 1
            manifest['logical_bytes'] += other['bytes']
            manifest['categories']['maps']['files'] += 1
            manifest['categories']['maps']['bytes'] += other['bytes']
        self.rewrite(mutate)
        with self.assertRaises(ValueError):
            verify(self.archive)

    def test_duplicate_manifest_key(self):
        with zipfile.ZipFile(self.archive) as z:
            entries = {name:z.read(name) for name in z.namelist()}
        entries['manifest.json'] = entries['manifest.json'].replace(b'{', b'{"format":"bad",',1)
        with zipfile.ZipFile(self.archive,'w') as z:
            for name, data in entries.items():
                z.writestr(name,data)
        with self.assertRaisesRegex(ValueError,'Duplicate manifest key'):
            verify(self.archive)

    def test_duplicate_zip_member(self):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            with zipfile.ZipFile(self.archive,'a') as z:
                z.writestr('data/maps/map.json',b'{}')
        with self.assertRaisesRegex(ValueError,'duplicate'):
            verify(self.archive)

    def test_private_nested_directories(self):
        original_umask = os.umask(0)
        try:
            self.restore()
        finally:
            os.umask(original_umask)
        self.assertEqual((self.target/'data').stat().st_mode & 0o777,0o700)
        self.assertEqual((self.target/'data/maps').stat().st_mode & 0o777,0o700)

    def test_oversize_manifest_refusal(self):
        with patch('openrf.local_recovery.MANIFEST_LIMIT',1):
            with self.assertRaisesRegex(ValueError,'oversized manifest'):
                verify(self.archive)

    def test_zip64_end_records(self):
        other = self.base/'zip64.zip'
        with patch('zipfile.ZIP64_LIMIT', 100):
            create(self.db,other,('records','maps'),confirmation='CREATE PRIVATE BACKUP')
        self.assertTrue(verify(other)['verified'])

    def test_central_directory_preflight(self):
        with patch('openrf.local_recovery.CENTRAL_LIMIT', 1), patch('openrf.local_recovery.zipfile.ZipFile') as opening:
            with self.assertRaisesRegex(ValueError, 'central directory'):
                verify(self.archive)
            opening.assert_not_called()
