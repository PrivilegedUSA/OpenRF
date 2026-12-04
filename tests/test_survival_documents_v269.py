import io,json,os,unittest,zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlencode
from http.client import HTTPConnection
from openrf.survival_library import Library
from openrf import survival_documents as d
from openrf.server import create_server
from openrf.storage import Repository

class PersonalDocuments(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.root=self.base/'files';self.root.mkdir()
        self.lib=Library(self.base/'library.db');self.lib.set_root(self.root)
    def put(self,name,data):
        p=self.root/name;p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(data);self.lib.scan();return p
    def test_html_is_inert(self):
        self.put('manual.html',b'<h1>Water</h1><script>bad()</script><img src="https://example.com"><p>Boil &amp; cool</p>')
        self.assertEqual(d.preview(self.lib,'manual.html')['text'],'Water\nBoil & cool')
    def test_epub_spine(self):
        p=self.root/'book.epub'
        with zipfile.ZipFile(p,'w') as z:
            z.writestr('META-INF/container.xml','<container><rootfiles><rootfile full-path="OEBPS/book.opf"/></rootfiles></container>')
            z.writestr('OEBPS/book.opf','<package><manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/><item id="b" href="b.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="b"/><itemref idref="a"/></spine></package>')
            z.writestr('OEBPS/a.xhtml','<p>Second</p>');z.writestr('OEBPS/b.xhtml','<p>First</p>')
        self.lib.scan();self.assertEqual(d.preview(self.lib,'book.epub')['text'],'First');self.assertEqual(d.preview(self.lib,'book.epub',1)['text'],'Second')
        with self.assertRaises(ValueError):d.preview(self.lib,'book.epub',2)
    def test_import_and_metadata(self):
        d.import_file(self.lib,'guide.txt',4,io.BytesIO(b'test'))
        self.assertEqual(d.preview(self.lib,'guide.txt')['text'],'test')
        with self.assertRaises(ValueError):d.import_file(self.lib,'guide.txt',3,io.BytesIO(b'new'))
        with self.assertRaises(ValueError):d.import_file(self.lib,'other.txt',5,io.BytesIO(b'bad'))
        self.assertEqual(list(self.root.iterdir()),[self.root/'guide.txt'])
        d.set_metadata(self.lib,'guide.txt','Water guide','Emergency','Boiling')
        self.lib.scan();again=Library(self.lib.db_path)
        self.assertEqual(again.resources('boiling',category='Emergency',format_filter='text')[0]['title'],'Water guide')
        self.assertEqual(again.resources(category='Repair'),[])
    def test_traversal_symlink_changed_revision(self):
        p=self.put('nested/guide.txt',b'abc');rev=self.lib.resources()[0]['revision']
        for path in ('../secret.txt','/etc/passwd','nested/../guide.txt'):
            with self.assertRaises(ValueError):d.preview(self.lib,path)
        p.write_bytes(b'defg')
        with self.assertRaises(ValueError):d.preview(self.lib,'nested/guide.txt')
        self.lib.scan()
        with self.assertRaises(ValueError):d.preview(self.lib,'nested/guide.txt',revision=rev)
        p.unlink();outside=self.base/'outside.txt';outside.write_text('secret');p.symlink_to(outside)
        with self.assertRaises(OSError):d.preview(self.lib,'nested/guide.txt')
    def test_format_and_range(self):
        self.put('track.mp3',b'0123456789');self.assertEqual(d.preview(self.lib,'track.mp3')['mode'],'audio')
        self.put('fake.pdf',b'<html>');self.assertRaises(ValueError,d.preview,self.lib,'fake.pdf')
        for header,expected in [('bytes=2-4',(2,4)),('bytes=-3',(7,9)),('bytes=8-',(8,9)),(None,(0,9))]:self.assertEqual(d.byte_range(header,10),expected)
        for header in ['bytes=-0','bytes=10-','bytes=4-2','bytes=1-2,4-5']:self.assertRaises(ValueError,d.byte_range,header,10)
    def test_http_import_stream_and_security(self):
        server=create_server(Repository(self.base/'main.db'),port=0, require_auth=False);t=Thread(target=server.serve_forever,daemon=True);t.start()
        prefix='/api/emergency/survival-library'
        def request(path,body=None,headers=None):
            conn=HTTPConnection('127.0.0.1',server.server_port,timeout=10)
            try:
                conn.request('POST' if body is not None else 'GET',prefix+path,body=body,headers=headers or {});r=conn.getresponse();return r.status,dict(r.getheaders()),r.read()
            finally:conn.close()
        try:
            server.survival_library.set_root(self.root)
            h={'Content-Type':'application/octet-stream','X-OpenRF-Import':'confirmed'}
            self.assertEqual(request('/document/import?name=movie.mp4',b'0123456789',h)[0],201)
            self.assertEqual(request('/document/import?name=movie.mp4',b'bad',h)[0],400)
            self.assertEqual(request('/document/import?name=evil.txt',b'bad',{**h,'Origin':'https://bad.example'})[0],403)
            rev=server.survival_library.resources()[0]['revision'];q='?'+urlencode({'file':'movie.mp4','revision':rev})
            status,headers,data=request('/document/media'+q,headers={'Range':'bytes=2-5'})
            self.assertEqual((status,data),(206,b'2345'));self.assertEqual(headers['Content-Range'],'bytes 2-5/10');self.assertEqual(headers['X-Content-Type-Options'],'nosniff')
            self.assertEqual(headers['Cross-Origin-Resource-Policy'],'same-origin')
            self.assertIn('sandbox;',headers['Content-Security-Policy'])
            self.assertIn("frame-src 'none'",headers['Content-Security-Policy'])
            self.assertEqual(request('/document/media'+q,headers={'Sec-Fetch-Site':'same-site'})[0],403)
            self.assertEqual(request('/document/media'+q,headers={'Range':'bytes=20-'})[0],416)
            self.assertEqual(request('/document?file=movie.mp4')[0],400)
            self.assertEqual(request('/document/media'+q+'&download=1')[1]['Content-Disposition'].split(';')[0],'attachment')
            body=json.dumps({'confirm':True,'file':'movie.mp4','revision':rev,'title':'Film','category':'Education','notes':'Fixture'})
            self.assertEqual(request('/document/metadata',body,{'Content-Type':'application/json'})[0],200)
            self.assertEqual(json.loads(request('?q=film&format=video&category=Education')[2])['resources'][0]['title'],'Film')
        finally:server.shutdown();server.server_close();t.join(3)
