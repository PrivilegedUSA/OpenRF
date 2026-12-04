import hashlib, io, json, tempfile, time, unittest
from urllib.error import HTTPError
from openrf.survival_downloads import metalink_hash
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
        self.calls.append((url,headers));self.assertTrue(url.startswith(('https://mirror.download.kiwix.org/zim/','https://lb.download.kiwix.org/zim/','https://lbo.download.kiwix.org/zim/','https://download.kiwix.org/zim/')))
        if url.endswith('.meta4'):raise HTTPError(url,404,'Not Found',{},None)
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

    def test_missing_mirror_checksum(self):
        original=self.manager.opener
        def open_(url,headers=None):
            if url.endswith('.sha256'):
                if 'mirror.download.' in url:raise HTTPError(url,404,'Not Found',{},None)
                self.assertIn('lb.download.',url);return Reply(hashlib.sha256(DATA).hexdigest().encode())
            return original(url,headers)
        self.manager.opener=open_;self.start();self.assertEqual(self.wait()['state'],'complete')
    def test_metalink_fallback_existing_job(self):
        original=self.manager.opener
        def open_(url,headers=None):
            if url.endswith('.sha256'):raise HTTPError(url,404,'Not Found',{},None)
            if url.endswith('.meta4'):
                return Reply(f'<metalink xmlns="urn:ietf:params:xml:ns:metalink"><file name="{self.item["filename"]}"><size>{len(DATA)}</size><hash type="sha-256">{hashlib.sha256(DATA).hexdigest()}</hash></file></metalink>'.encode())
            return original(url,headers)
        self.mode='short';self.start();job=self.wait();self.assertEqual(job['received'],5)
        self.mode='normal';self.manager.opener=open_;self.manager.action('resume',job['id']);self.assertEqual(self.wait()['state'],'complete')
    def test_missing_checksum_is_explicit(self):
        def missing(url,headers=None):
            self.assertTrue(url.endswith(('.sha256','.meta4')));raise HTTPError(url,404,'Not Found',{},None)
        self.manager.opener=missing;self.start();job=self.wait();self.assertIn('Publisher checksum not found',job['error']);self.assertEqual(job['received'],0);self.assertFalse((self.root/job['filename']).exists())
    def test_archive_404(self):
        original=self.manager.opener
        def open_(url,headers=None):
            if url.endswith('.sha256'):return original(url,headers)
            if 'mirror.download.' in url:raise HTTPError(url,404,'Not Found',{},None)
            self.assertIn('lb.download.',url);return Reply(DATA,headers={'Content-Length':str(len(DATA))})
        self.manager.opener=open_;self.start();self.assertEqual(self.wait()['state'],'complete')
    def test_metalink_strict(self):
        digest=hashlib.sha256(DATA).hexdigest();raw=f'<metalink xmlns="urn:ietf:params:xml:ns:metalink"><file name="x.zim"><size>4</size><hash type="sha-256">{digest}</hash></file></metalink>'.encode()
        self.assertEqual(metalink_hash(raw,'x.zim',4),digest)
        for bad in [raw.replace(b'x.zim',b'y.zim'),raw.replace(b'>4<',b'>5<'),raw.replace(b'sha-256',b'sha-1'),b'<!DOCTYPE x>'+raw]:
            with self.assertRaises(ValueError):metalink_hash(bad,'x.zim',4)

    def test_wrong_mirror_length_uses_alternate(self):
        original=self.manager.opener
        def open_(url,headers=None):
            if url.endswith('.sha256'):return original(url,headers)
            if 'mirror.download.' in url:return Reply(b'wrong',headers={'Content-Length':'5'})
            return original(url,headers)
        self.manager.opener=open_;self.start();self.assertEqual(self.wait()['state'],'complete')

    def test_wrong_mirror_html_uses_alternate(self):
        original=self.manager.opener
        def open_(url,headers=None):
            if url.endswith('.sha256'):return original(url,headers)
            if 'mirror.download.' in url:return Reply(b'x'*len(DATA),headers={'Content-Length':str(len(DATA)), 'Content-Type':'text/html; charset=utf-8'})
            return original(url,headers)
        self.manager.opener=open_;self.start();self.assertEqual(self.wait()['state'],'complete')

    def test_catalog_length_corrected_by_matching_metadata(self):
        original=self.manager.opener
        def open_(url,headers=None):
            if url.endswith('.meta4'):
                return Reply(f'<metalink xmlns="urn:ietf:params:xml:ns:metalink"><file name="{self.item["filename"]}"><size>{len(DATA)}</size><hash type="sha-256">{hashlib.sha256(DATA).hexdigest()}</hash></file></metalink>'.encode())
            return original(url,headers)
        self.item['size_bytes']=len(DATA)+100
        with self.lib.connect() as db:db.execute('UPDATE catalog_cache SET payload=? WHERE id=1',(json.dumps([self.item]),))
        self.manager.opener=open_;self.start();job=self.wait();self.assertEqual(job['state'],'complete',job);self.assertEqual(job['size_bytes'],len(DATA));self.assertEqual(job['catalog_size_bytes'],len(DATA)+100)

    def test_mismatch_without_metadata_stays_failed(self):
        original=self.manager.opener
        def open_(url,headers=None):
            if url.endswith(('.sha256','.meta4')):return original(url,headers)
            return Reply(b'wrong',headers={'Content-Length':'5'})
        self.manager.opener=open_;self.start();job=self.wait();self.assertEqual(job['state'],'error');self.assertIn('expected',job['error']);self.assertFalse((self.root/job['filename']).exists())

    def test_corrected_size_requires_matching_digest(self):
        original=self.manager.opener
        def open_(url,headers=None):
            if url.endswith('.meta4'):
                incorrect_digest = '0' * 64
                return Reply(f'<metalink xmlns="urn:ietf:params:xml:ns:metalink"><file name="{self.item["filename"]}"><size>{len(DATA)+1}</size><hash type="sha-256">{incorrect_digest}</hash></file></metalink>'.encode())
            if url.endswith('.sha256'):return original(url,headers)
            return Reply(b'wrong',headers={'Content-Length':'5'})
        self.manager.opener=open_;self.start();job=self.wait();self.assertEqual(job['state'],'error');self.assertIn('checksum changed',job['error']);self.assertEqual(job['size_bytes'],len(DATA))

    def test_dns_failure_and_publisher_mirror_resume(self):
        from urllib.error import URLError
        original=self.manager.opener
        filename=self.item['filename']; digest=hashlib.sha256(DATA).hexdigest()
        external='https://mirror.example.org/kiwix/zim/other/'+filename
        self.mode='short';self.start();job=self.wait();self.assertEqual(job['received'],5)
        def open_(url,headers=None):
            if url.endswith('.sha256'):
                if 'mirror.download.' in url:raise URLError('Name or service not known')
                return Reply(digest.encode())
            if url.endswith('.meta4'):
                if 'lb.download.' in url:raise URLError('Temporary DNS failure')
                return Reply(f'<metalink xmlns="urn:ietf:params:xml:ns:metalink"><file name="{filename}"><size>{len(DATA)}</size><hash type="sha-256">{digest}</hash><url>{external}</url></file></metalink>'.encode())
            if url==external:
                self.assertEqual(headers,{'Range':'bytes=5-'})
                return Reply(DATA[5:],206,{'Content-Range':f'bytes 5-{len(DATA)-1}/{len(DATA)}','Content-Length':str(len(DATA)-5)})
            if 'mirror.download.' in url: return Reply(b'bad',headers={'Content-Length':'3'})
            if 'lb.download.' in url:raise URLError('Name or service not known')
            raise ValueError('Non-official redirect refused')
        self.manager.opener=open_;self.manager.action('resume',job['id']);job=self.wait()
        self.assertEqual(job['state'],'complete',job);self.assertEqual((self.root/filename).read_bytes(),DATA)

    def test_metalink_mirrors_restrict_exact_filename_and_https(self):
        from openrf.survival_downloads import metalink_mirrors
        urls=['https://mirror.example.org/zim/x.zim','http://mirror.example.org/zim/x.zim','https://127.0.0.1/x.zim','https://localhost/x.zim','https://server.local/x.zim','https://mirror.example.org/zim/y.zim','https://user@mirror.example.org/x.zim','https://mirror.example.org/x.zim?q=1','https://mirror.example.org/../x.zim']
        raw=('<metalink xmlns="urn:ietf:params:xml:ns:metalink"><file name="x.zim"><size>4</size><hash type="sha-256">'+'0'*64+'</hash>'+''.join(f'<url>{u}</url>' for u in urls)+'</file></metalink>').encode()
        self.assertEqual(metalink_mirrors(raw,'x.zim'),urls[:1])

    def test_all_dns_errors_report_hosts(self):
        from urllib.error import URLError
        def offline(url,headers=None):raise URLError('Name or service not known')
        self.manager.opener=offline;self.start();job=self.wait();self.assertEqual(job['state'],'error')
        for host in ('mirror.download.kiwix.org','lb.download.kiwix.org','download.kiwix.org'):self.assertIn(host,job['error'])
        self.assertNotIn('lbo.download.kiwix.org',job['error']);self.assertEqual(job['received'],0)
