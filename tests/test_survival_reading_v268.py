import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.client import HTTPConnection
import unittest
from unittest.mock import patch
from openrf.survival_library import Library
from openrf.survival_kiwix import KiwixReader
from openrf.survival_reading import SearchHTML, article_path, book_name, search_location
from openrf.server import create_server
from openrf.storage import Repository

FAKE = '''#!/usr/bin/env python3
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit,parse_qs
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/search?'):
            q=parse_qs(urlsplit(self.path).query)
            if q.get('content')!=['sample_archive'] or q.get('pattern')!=['water & fire']:
                self.send_error(400);return
            raw=b'<html><ul><li><a href="/content/sample_archive/A/Water%20Filter">Water <b>Filter</b></a></li><li><a href="/content/other/A/test">Other</a></li><li><a href="https://bad.example/a">Bad</a></li></ul></html>'
        else:raw=b'fixture'
        self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(raw)
HTTPServer(('127.0.0.1', int(sys.argv[2].split('=')[1])),Handler).serve_forever()
'''

class ReadingTests(unittest.TestCase):
    def setUp(self):
        # Test-only trusted Python executable; kernel enforcement tested separately.
        from unittest.mock import patch as test_patch
        policy = test_patch('openrf.survival_kiwix.isolation_mode', return_value='trusted-local')
        policy.start(); self.addCleanup(policy.stop)
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup);self.base=Path(temp.name)
        self.media=self.base/'media';self.media.mkdir();self.archive=self.media/'Sample Archive.zim';self.archive.write_bytes(b'ZIM\x04fixture')
        self.library=Library(self.base/'library.sqlite3');self.library.set_root(self.media);self.library.scan()
        self.reader=KiwixReader(self.library);self.addCleanup(self.reader.close)
        fake=self.base/'kiwix-serve';fake.write_text(FAKE);fake.chmod(0o700)
        mock=patch('openrf.survival_kiwix.shutil.which',return_value=str(fake));mock.start();self.addCleanup(mock.stop)
    def test_book_paths(self):
        self.assertEqual(book_name('Café +.zim'),'cafe_plus')
        name=self.archive.name
        for location in ['https://bad.example/content/sample_archive/x','//evil/content/sample_archive/x','/api/emergency','/content/other/x','/content/sample_archive/%2e%2e/x','/content/sample_archive/%5cfoo','/content/sample_archive/x?url=http://evil','/content/sample_archive/%00x']:
            with self.subTest(location=location),self.assertRaises(ValueError):article_path(location,name)
        self.assertEqual(article_path('/viewer#sample_archive/A/Water%20Filter',name),'/content/sample_archive/A/Water%20Filter')
        self.assertEqual(article_path('/sample_archive/A/Water%20Filter',name),'/sample_archive/A/Water%20Filter')
    def test_query_validation(self):
        self.assertIn('pattern=water+%26+fire',search_location(self.archive.name,'water & fire'))
        for q,offset in [('',0),('x'*201,0),('x',-1),('x',True)]:
            with self.assertRaises(ValueError):search_location(self.archive.name,q,offset)
    def test_search_and_persist(self):
        with self.assertRaisesRegex(ValueError,'Open a local'):self.reader.search('water')
        self.reader.start(self.archive.name);data=self.reader.search('water & fire')
        self.assertEqual(data['results'],[{'path':'/content/sample_archive/A/Water%20Filter','title':'Water Filter'}])
        entry={k:data[k] for k in ('archive','root','fingerprint')};entry.update(data['results'][0]);self.reader.location_action('bookmark',entry)
        self.reader.location_action('open',entry);self.assertEqual(len(self.reader.reading.list()['history']),1)
        old_session=self.reader.status()['session'];self.reader.stop();new=KiwixReader(Library(self.library.db_path));self.addCleanup(new.close)
        self.assertEqual(len(new.reading.list()['bookmarks']),1)
        response=new.location_action('open',entry);self.assertNotEqual(response['reader']['session'],old_session);self.assertEqual(response['path'],entry['path'])
        new.reading.settings(enabled=False,clear=True);new.location_action('open',entry)
        self.assertEqual(new.reading.list()['history'],[]);self.assertEqual(len(new.reading.list()['bookmarks']),1)
        new.location_action('remove',entry);self.assertEqual(new.reading.list()['bookmarks'],[])
    def test_archive_favorite_changed(self):
        entry=self.reader.archive_entry(self.archive.name);self.reader.location_action('bookmark',entry)
        self.archive.write_bytes(b'ZIM\x04new edition');self.library.scan()
        with self.assertRaisesRegex(ValueError,'changed'):self.reader.location_action('open',entry)
        self.reader.location_action('remove',entry);self.assertEqual(self.reader.reading.list()['bookmarks'],[])
    def test_parser_rejects_external_absolute(self):
        p=SearchHTML(self.archive.name,'http://127.0.0.1:1234');p.feed('<a href="http://127.0.0.1:5678/content/sample_archive/a">Bad</a><a href="http://127.0.0.1:1234/content/sample_archive/a">Good</a>');self.assertEqual([r['title'] for r in p.results],['Good'])
    def test_http_endpoints(self):
        server=create_server(Repository(self.base/'openrf.sqlite3'),port=0, require_auth=False);worker=Thread(target=server.serve_forever,daemon=True);worker.start()
        prefix='/api/emergency/survival-library/reader/'
        def req(path,body=None,headers=None):
            conn=HTTPConnection('127.0.0.1',server.server_port,timeout=10)
            try:
                conn.request('GET' if body is None else 'POST',prefix+path,body=None if body is None else json.dumps(body),headers={'Content-Type':'application/json',**(headers or {})})
                r=conn.getresponse();return r.status,json.loads(r.read())
            finally:conn.close()
        try:
            server.survival_library.set_root(self.media);server.survival_library.scan()
            self.assertEqual(req('saved')[1]['bookmarks'],[])
            self.assertEqual(req('search',{'query':'x','offset':0})[0],400)
            self.assertEqual(req('favorite',{'confirm':True,'archive':self.archive.name},{'Origin':'https://evil.example'})[0],403)
            self.assertEqual(req('start',{'confirm':True,'archive':self.archive.name})[0],200)
            self.assertEqual(len(req('saved')[1]['history']),1)
            status,data=req('search',{'confirm':True,'query':'water & fire','offset':0});self.assertEqual(status,200)
            entry={k:data[k] for k in ('archive','root','fingerprint')};entry.update(data['results'][0]);self.assertEqual(req('bookmark',{'confirm':True,'entry':entry})[0],200)
            self.assertEqual(req('open',{'confirm':True,'entry':entry})[0],200)
            self.assertEqual(req('history',{'confirm':True,'enabled':False,'clear':True})[1]['history'],[])
            self.assertEqual(len(req('saved')[1]['bookmarks']),1)
        finally:server.shutdown();server.server_close();worker.join(3)
