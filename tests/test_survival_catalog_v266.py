import json
import tempfile, unittest, time
from pathlib import Path
from openrf.survival_library import Library
from openrf.survival_catalog import Catalog, parse_feed, acquisition

FEED=b'''<feed xmlns="http://www.w3.org/2005/Atom" xmlns:dc="http://purl.org/dc/terms/" xmlns:os="http://a9.com/-/spec/opensearch/1.1/">
<os:totalResults>2</os:totalResults>
<entry><id>urn:uuid:one</id><title>iFixit</title><summary>Illustrated repair</summary><updated>2026-10-01T00:00:00Z</updated><dc:language>eng</dc:language><category term="repair"/><author><name>iFixit</name></author><link rel="http://opds-spec.org/acquisition/open-access" href="https://lb.download.kiwix.org/zim/ifixit/ifixit_en_2026-10.zim.meta4" length="4"/></entry>
<entry><id>urn:uuid:two</id><title>Wikipedia</title><summary>General knowledge</summary><language>fra,eng</language><tags>_category:wikipedia;_pictures:yes</tags><link rel="http://opds-spec.org/acquisition" href="https://download.kiwix.org/zim/wikipedia/wiki.zim" length="200"/></entry></feed>'''

class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name); self.lib=Library(self.base/'index.sqlite3')
        self.catalog=Catalog(self.lib,fetch=lambda:FEED)
    def refresh(self):
        self.catalog.start()
        end=time.monotonic()+3
        while self.catalog.running and time.monotonic()<end:time.sleep(.01)
        self.assertFalse(self.catalog.running)
    def test_parse(self):
        a,b=parse_feed(FEED); self.assertEqual(a['filename'],'ifixit_en_2026-10.zim');self.assertEqual(a['size_bytes'],4);self.assertEqual(b['languages'],['eng','fra']);self.assertEqual(b['category'],'wikipedia')
    def test_links(self):
        for url in ['http://download.kiwix.org/zim/a.zim','https://download.kiwix.org.evil.com/zim/a.zim','https://download.kiwix.org/zim/a%2fb.zim','https://download.kiwix.org/zim/a.zim?bad','https://download.kiwix.org:81/zim/a.zim']:
            self.assertIsNone(acquisition(url))
    def test_bad_feed(self):
        for raw in [b'<foo/>',b'<!DOCTYPE x><x/>',FEED.replace(b'>2</os:',b'>3</os:'),FEED.replace(b'https://',b'http://')]:
            with self.assertRaises((ValueError,)):parse_feed(raw)
    def test_filters_and_restart(self):
        self.assertEqual(self.catalog.browse()['state'],'empty'); self.refresh()
        c=Catalog(self.lib,fetch=lambda: self.fail('unexpected network'))
        self.assertEqual(c.browse()['total'],2);self.assertEqual(c.browse('illustrated repair',language='eng',category='repair',max_bytes=4)['matches'],1)
        self.assertEqual(c.browse(language='fra')['matches'],1);self.assertEqual(c.browse(max_bytes=3)['matches'],0)
        self.assertEqual(c.browse(offset=2)['resources'],[])
        with self.assertRaises(ValueError):c.browse(offset=-1)
    def test_failure_retains_cache(self):
        self.refresh(); self.catalog.fetch=lambda:b'<invalid/>';self.refresh()
        result=self.catalog.browse();self.assertEqual(result['state'],'error');self.assertEqual(result['total'],2)
    def test_local_hint(self):
        self.refresh();root=self.base/'media';root.mkdir();self.lib.set_root(root);file=root/'ifixit_en_2026-10.zim';file.write_bytes(b'test');self.lib.scan()
        self.assertEqual(self.catalog.browse('ifixit')['resources'][0]['local_state'],'matching_filename_and_size')
        file.write_bytes(b'changed');self.assertEqual(self.catalog.browse('ifixit')['resources'][0]['local_state'],'indexed_unverified')
    def test_one_worker(self):
        from threading import Event
        gate=Event(); calls=[]
        def fetch():calls.append(1);gate.wait(2);return FEED
        self.catalog.fetch=fetch;self.catalog.start();self.catalog.start();gate.set()
        end=time.monotonic()+3
        while self.catalog.running and time.monotonic()<end:time.sleep(.01)
        self.assertFalse(self.catalog.running);self.assertEqual(len(calls),1)

    def test_english_only_cached_and_refresh(self):
        foreign={**parse_feed(FEED)[0], 'id':'foreign', 'languages':['ara'], 'title':'Arabic only', 'category':'foreign'}
        with self.lib.connect() as db:db.execute('INSERT INTO catalog_cache VALUES(1,?,?)',('old',json.dumps([*parse_feed(FEED),foreign])))
        result=self.catalog.browse();self.assertEqual(result['total'],2);self.assertNotIn('foreign',result['categories']);self.assertEqual(self.catalog.browse(language='ara')['matches'],0)
        self.catalog.fetch=lambda: FEED.replace(b'>2</os:',b'>3</os:').replace(b'</feed>',b'<entry><id>foreign</id><title>Arabic only</title><language>ara</language><link rel="http://opds-spec.org/acquisition" href="https://download.kiwix.org/zim/a.zim" length="10"/></entry></feed>')
        self.refresh()
        with self.lib.connect() as db:self.assertEqual(len(json.loads(db.execute('SELECT payload FROM catalog_cache').fetchone()[0])),2)
