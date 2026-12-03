import hashlib, io, json, tempfile, time, unittest
from pathlib import Path
from threading import Event
from openrf.survival_library import Library
from openrf.survival_catalog import Catalog, parse_feed
from openrf.survival_downloads import Downloads, archive_url
from test_survival_catalog_v266 import FEED

DATA=b'ZIM fixture bytes, not a real ZIM archive'
class Reply(io.BytesIO):
    def __init__(self,data,status=200,headers=None):
        super().__init__(data);self.status=status;self.headers=headers or {}

class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        base=Path(self.temp.name);self.root=base/'media';self.root.mkdir()
        self.lib=Library(base/'index.sqlite3');self.lib.set_root(self.root);Catalog(self.lib)
        items=parse_feed(FEED);items[0]['size_bytes']=len(DATA);self.item=items[0]
        with self.lib.connect() as db:db.execute('INSERT INTO catalog_cache VALUES(1,?,?)',('fixture',json.dumps(items)))
        self.calls=[];self.bad_hash=False;self.mode='normal';self.manager=Downloads(self.lib,self.open);self.addCleanup(self.manager.close)
    def open(self,url,headers=None):
        self.calls.append((url,headers));self.assertTrue(url.startswith('https://mirror.download.kiwix.org/zim/'))
        if url.endswith('.sha256'):return Reply((('0'*64 if self.bad_hash else hashlib.sha256(DATA).hexdigest())+'\n').encode())
        if self.mode=='short': return Reply(DATA[:5],headers={'Content-Length':str(len(DATA))})
        if self.mode=='ignored-range':return Reply(DATA)
        if headers and 'Range' in headers:
            off=int(headers['Range'][6:-1]);return Reply(DATA[off:],206,{'Content-Range':f'bytes {off}-{len(DATA)-1}/{len(DATA)}','Content-Length':str(len(DATA)-off)})
        return Reply(DATA,headers={'Content-Length':str(len(DATA))})
    def wait(self, manager=None):
        manager=manager or self.manager
        deadline=time.monotonic()+5
        while manager.active and time.monotonic()<deadline:time.sleep(.01)
        self.assertIsNone(manager.active);return manager.jobs()[0]
    def start(self):return self.manager.start(self.item['id'])
    def test_complete_and_index(self):
        self.start();job=self.wait();self.assertEqual(job['state'],'complete',job);self.assertEqual((self.root/job['filename']).read_bytes(),DATA);self.assertEqual(self.lib.resources()[0]['format'],'zim');self.assertFalse(list(self.root.glob('*.part')))
        with self.assertRaises(ValueError):self.start()
    def test_partial_restart_range(self):
        self.mode='short';self.start();job=self.wait();self.assertEqual(job['state'],'error');self.assertEqual((self.root/self.manager._partial(job)).stat().st_size,5)
        self.manager.close();self.mode='normal';other=Downloads(self.lib,self.open);self.addCleanup(other.close);other.action('resume',job['id']);job=self.wait(other);self.assertEqual(job['state'],'complete',job);self.assertIn({'Range':'bytes=5-'},[h for _,h in self.calls])
    def test_bad_hash_and_cancel(self):
        self.bad_hash=True;self.start();job=self.wait();self.assertEqual(job['state'],'error');self.assertIn('SHA-256 mismatch',job['error']);self.assertFalse((self.root/job['filename']).exists());self.manager.action('cancel',job['id']);self.assertFalse(list(self.root.glob('*.part')))
    def test_ignored_range_retains_partial(self):
        self.mode='short';self.start();job=self.wait();self.mode='ignored-range';self.manager.action('resume',job['id']);job=self.wait();self.assertIn('refused range',job['error']);self.assertEqual((self.root/self.manager._partial(job)).read_bytes(),DATA[:5])
    def test_existing_destination_preserved(self):
        (self.root/self.item['filename']).write_bytes(b'original');self.assertRaises(ValueError,self.start);self.assertEqual((self.root/self.item['filename']).read_bytes(),b'original')
    def test_storage_change(self):
        self.mode='short';self.start();job=self.wait();other=self.root.parent/'other';other.mkdir();self.lib.set_root(other);self.assertRaises(ValueError,self.manager.action,'resume',job['id']);self.assertEqual(list(other.iterdir()),[])
    def test_pause_active(self):
        gate=Event();entered=Event();original=self.manager.opener
        def blocking(url,headers=None):
            if url.endswith('.sha256'):entered.set();gate.wait(3)
            return original(url,headers)
        self.manager.opener=blocking;job=self.start();self.assertTrue(entered.wait(2));self.manager.action('pause',job['id']);gate.set();job=self.wait();self.assertEqual(job['state'],'paused');self.manager.action('resume',job['id']);self.assertEqual(self.wait()['state'],'complete')
    def test_interrupted_state_reset(self):
        self.mode='short';self.start();job=self.wait();self.manager._save(job,state='downloading');other=Downloads(self.lib,self.open);self.addCleanup(other.close);self.assertEqual(other.jobs()[0]['state'],'paused');self.assertIsNone(other.active)
    def test_invalid_id_and_url(self):
        self.assertRaises(ValueError,self.manager.start,'https://evil.test/file.zim');self.assertRaises(ValueError,archive_url,{**self.item,'acquisition_url':'https://download.kiwix.org/zim/../'+self.item['filename']})
    def test_update_hint(self):
        (self.root/'ifixit_en_2026-09.zim').write_bytes(b'old');self.lib.scan()
        resource=Catalog(self.lib).browse('ifixit')['resources'][0]
        self.assertEqual(resource['possible_older_editions'],['ifixit_en_2026-09.zim'])
    def test_handbook_is_static(self):
        html=(Path(__file__).parents[1]/'openrf/static/index.html').read_text();self.assertEqual(html.count('data-handbook-entry'),12);self.assertIn('ALWAYS OFFLINE',html);self.assertIn('6,500 ft',html)
