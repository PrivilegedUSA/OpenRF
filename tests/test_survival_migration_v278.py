import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from openrf.survival_library import Library
from openrf import survival_documents as docs, survival_portable
from openrf.survival_migration import Migration, CHUNK

class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.src=self.base/'source';self.dst=self.base/'destination';self.src.mkdir();self.dst.mkdir()
        (self.src/'nested').mkdir();(self.src/'nested'/'guide.txt').write_bytes(b'Water and fire\n'*(CHUNK//8));(self.src/'book.zim').write_bytes(b'archive fixture')
        self.lib=Library(self.base/'db.sqlite');self.lib.set_root(self.src);self.lib.scan()
        row=next(r for r in self.lib.resources() if r['format']=='text');docs.set_metadata(self.lib,row['relative_path'],'Guide','Emergency','PRIVATE',row['revision'])
        self.manager=Migration(self.lib);self.addCleanup(self.manager.close)
    def preview(self):return self.manager.preview(str(self.dst),[],True)
    def start(self):return self.manager.start(str(self.dst),[],True,self.preview()['token'])
    def wait(self):
        self.manager.worker.join(15);self.assertFalse(self.manager.worker.is_alive());return self.manager.status()
    def test_copy_and_manifest_metadata(self):
        self.start();job=self.wait();self.assertEqual(job['state'],'complete',job);self.assertEqual(job['completed'],2)
        for f in self.manager.job['files']:
            self.assertEqual((self.dst/f['file']).read_bytes(),(self.src/f['file']).read_bytes());self.assertEqual(f['sha256'],hashlib.sha256((self.dst/f['file']).read_bytes()).hexdigest())
        manifest=json.loads((self.dst/job['manifests'][0]).read_text());self.assertNotIn('PRIVATE',str(manifest))
        other=Library(self.base/'other.sqlite');other.set_root(self.dst);other.scan();survival_portable.restore(other,manifest)
        self.assertEqual(next(r for r in other.resources() if r['format']=='text')['title'],'Guide')
        self.lib.set_root(self.dst);self.lib.scan();self.assertEqual(next(r for r in self.lib.resources() if r['format']=='text')['title'],'Guide')
    def test_identical_and_same_size_conflict(self):
        (self.dst/'book.zim').write_bytes(b'archive fixture');self.assertEqual(self.preview()['possible_matches'],1)
        self.start();job=self.wait();self.assertEqual(job['state'],'complete',job);self.assertEqual(job['identical'],1)
        (self.dst/'book.zim').write_bytes(b'wrong!! fixture');self.assertEqual(self.preview()['possible_matches'],2)
        self.start();job=self.wait();self.assertEqual(job['state'],'failed',job);self.assertEqual((self.dst/'book.zim').read_bytes(),b'wrong!! fixture')
    def test_pause_and_restart_resume(self):
        advance=self.manager._advance
        def pause(n,phase):
            advance(n,phase)
            if phase=='copying' and n>=CHUNK:self.manager.stop_event.set()
        with patch.object(self.manager,'_advance',side_effect=pause):self.start();job=self.wait()
        self.assertEqual(job['state'],'paused',job);self.assertEqual(job['completed'],1)
        parts=list(self.dst.rglob('*.part'));self.assertEqual(len(parts),1);self.assertGreater(parts[0].stat().st_size,0)
        self.manager.close();self.manager=Migration(self.lib);self.addCleanup(self.manager.close);self.manager.resume();job=self.wait();self.assertEqual(job['state'],'complete',job);self.assertFalse(list(self.dst.rglob('*.part')))
    def test_tampered_partial_refused(self):
        advance=self.manager._advance
        def pause(n,phase):
            advance(n,phase)
            if phase=='copying' and n>=CHUNK:self.manager.stop_event.set()
        with patch.object(self.manager,'_advance',side_effect=pause):self.start();self.wait()
        part=next(self.dst.rglob('*.part'))
        with part.open('r+b') as stream:stream.write(b'bad')
        self.manager.resume();job=self.wait();self.assertEqual(job['state'],'failed',job);self.assertIn('Partial content differs',job['error']);self.assertFalse((self.dst/'nested'/'guide.txt').exists())
    def test_stale_preview_and_conflicts(self):
        p=self.preview();(self.src/'new.txt').write_text('new');self.lib.scan()
        with self.assertRaisesRegex(ValueError,'Preview changed'):self.manager.start(str(self.dst),[],True,p['token'])
        (self.dst/'book.zim').write_bytes(b'x');self.assertEqual(self.preview()['conflict_count'],1)
        with self.assertRaises(ValueError):self.start()
    def test_symlink_and_nested_rejected(self):
        (self.dst/'nested').symlink_to(self.src/'nested',target_is_directory=True);self.assertEqual(self.preview()['conflict_count'],1)
        with self.assertRaises(ValueError):self.manager.preview(str(self.src/'nested'),[],True)
        link=self.base/'link';link.symlink_to(self.dst,target_is_directory=True)
        with self.assertRaises(ValueError):self.manager.preview(str(link),[],True)
    def test_destination_replaced_after_pause(self):
        advance=self.manager._advance
        def pause(n,phase):
            advance(n,phase)
            if phase=='copying' and n>=CHUNK:self.manager.stop_event.set()
        with patch.object(self.manager,'_advance',side_effect=pause):self.start();self.wait()
        self.dst.rename(self.base/'old');self.dst.mkdir();self.manager.resume();job=self.wait();self.assertEqual(job['state'],'failed',job);self.assertEqual(list(self.dst.iterdir()),[])
    def test_selected_and_capacity(self):
        row=next(r for r in self.lib.resources() if r['format']=='zim');selection=[{'file':row['relative_path'],'revision':row['revision']}]
        with patch('openrf.survival_migration.shutil.disk_usage',return_value=type('Disk',(),{'free':0,'total':0})()):
            p=self.manager.preview(str(self.dst),selection,False);self.assertFalse(p['fits'])
        p=self.manager.preview(str(self.dst),selection,False);self.manager.start(str(self.dst),selection,False,p['token']);self.assertEqual(self.wait()['state'],'complete');self.assertFalse((self.dst/'nested').exists())
