import tempfile
import unittest
from pathlib import Path
from openrf.survival_library import Library

class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / 'media'
        self.root.mkdir()
        self.db = self.base / 'state' / 'library.sqlite'
        self.library = Library(self.db)
    def test_unconfigured(self):
        self.assertEqual(self.library.status()['storage'], 'not_configured')
        self.assertEqual(self.library.resources(), [])
    def test_scan_and_persistence(self):
        self.library.set_root(self.root)
        (self.root/'Guide.PDF').write_bytes(b'fixture')
        (self.root/'archive.zim').write_bytes(b'fixture')
        (self.root/'unfinished.zim.part').write_bytes(b'fixture')
        self.assertEqual(self.library.scan()['indexed'], 2)
        again = Library(self.db)
        self.assertEqual(len(again.resources()), 2)
        self.assertEqual(again.resources('guide')[0]['format'], 'pdf')
    def test_missing_media(self):
        self.library.set_root(self.root)
        (self.root/'guide.pdf').write_bytes(b'fixture')
        self.library.scan()
        self.root.rename(self.base/'disconnected')
        self.assertEqual(self.library.scan()['state'], 'storage_unavailable')
        self.assertEqual(self.library.resources()[0]['availability'], 'storage_unavailable')
        (self.base/'disconnected').rename(self.root)
        self.assertEqual(self.library.resources()[0]['availability'], 'present')
    def test_deleted_and_changed(self):
        self.library.set_root(self.root)
        path = self.root/'guide.pdf'
        path.write_bytes(b'fixture')
        self.library.scan()
        path.write_bytes(b'changed size')
        self.assertEqual(self.library.resources()[0]['availability'], 'changed_since_scan')
        path.unlink()
        self.library.scan()
        self.assertEqual(self.library.resources()[0]['availability'], 'missing')
    def test_symlink_exclusion(self):
        self.library.set_root(self.root)
        outside = self.base/'outside.pdf'
        outside.write_bytes(b'fixture')
        (self.root/'linked.pdf').symlink_to(outside)
        self.assertEqual(self.library.scan()['indexed'], 0)
    def test_root_switch(self):
        self.library.set_root(self.root)
        (self.root/'guide.pdf').write_bytes(b'fixture')
        self.library.scan()
        other = self.base/'other'; other.mkdir()
        self.library.set_root(other)
        self.assertEqual(self.library.resources(), [])
        self.library.set_root(self.root)
        self.assertEqual(len(self.library.resources()), 1)
    def test_replaced_directory_requires_confirmation(self):
        self.library.set_root(self.root)
        (self.root/'guide.pdf').write_bytes(b'fixture')
        self.library.scan()
        self.root.rename(self.base/'disconnected')
        self.root.mkdir()
        self.assertEqual(self.library.status()['storage'], 'directory_changed')
        self.assertEqual(self.library.resources()[0]['availability'], 'storage_unavailable')
        self.library.set_root(self.root)
        self.assertEqual(self.library.resources()[0]['availability'], 'unknown')
        self.library.scan()
        self.assertEqual(self.library.resources()[0]['availability'], 'missing')
    def test_pagination(self):
        self.library.set_root(self.root)
        for n in range(120):
            (self.root/f'{n:03}.txt').write_text('fixture')
        self.library.scan()
        self.assertEqual(len(self.library.resources(limit=101)), 101)
        self.assertEqual(len(self.library.resources(limit=101, offset=100)), 20)
        self.assertEqual(len(self.library.resources('01', limit=2)), 2)
    def test_invalid_root(self):
        with self.assertRaises(ValueError): self.library.set_root('/')
        with self.assertRaises(FileNotFoundError): self.library.set_root(self.base/'absent')

if __name__ == '__main__': unittest.main()
