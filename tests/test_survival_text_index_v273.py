import json
import shutil
import zipfile
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase, mock, skipUnless
from openrf import survival_ai as ai, survival_text_index as idx
from openrf.survival_library import Library
from openrf.server import create_server
from openrf.storage import Repository


def pdf_fixture():
    # Two-page synthetic text PDF; no optional Python PDF dependency.
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 7 0 R >>',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    for text in (b'First page reference',b'Alternator belt inspection'):
        data=b'BT /F1 12 Tf 50 700 Td ('+text+b') Tj ET'
        objects.append(b'<< /Length '+str(len(data)).encode()+b' >>\nstream\n'+data+b'\nendstream')
    out=bytearray(b'%PDF-1.4\n');offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(out));out.extend(f'{i} 0 obj\n'.encode()+obj+b'\nendobj\n')
    xref=len(out);out.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:out.extend(f'{offset:010d} 00000 n \n'.encode())
    out.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    return bytes(out)


class TextIndexTests(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.root=self.base/'library';self.root.mkdir()
        with zipfile.ZipFile(self.root/'manual.epub','w') as z:
            z.writestr('META-INF/container.xml','<container><rootfiles><rootfile full-path="book.opf"/></rootfiles></container>')
            z.writestr('book.opf','<package><manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/><item id="b" href="b.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="b"/><itemref idref="a"/></spine></package>')
            z.writestr('a.xhtml','<p>Alternator fuse inspection</p><script>secret</script>');z.writestr('b.xhtml','<p>First chapter</p>')
        (self.root/'manual.pdf').write_bytes(pdf_fixture())
        (self.root/'private.txt').write_text('Alternator secret never selected')
        self.lib=Library(self.base/'library.db');self.lib.set_root(self.root);self.lib.scan()
    def selection(self,name,lib=None):
        row=next(r for r in (lib or self.lib).resources() if r['relative_path']==name)
        return {'file':name,'revision':row['revision']}
    def body(self,name):
        return {'confirm':True,'question':'Alternator','files':[self.selection(name)],'handbook':False}
    def test_epub_search_and_cache_reopen(self):
        with mock.patch.object(ai,'ollama') as service:
            result=ai.search(self.lib,self.body('manual.epub'));service.assert_not_called()
        self.assertEqual(result['sources'][0]['chapter'],1)
        self.assertIn('fuse',result['sources'][0]['text']);self.assertNotIn('secret',str(result))
        reopened=Library(self.lib.db_path)
        with mock.patch.object(idx,'epub_sections',side_effect=AssertionError('unexpected extraction')):
            self.assertEqual(ai.search(reopened,self.body('manual.epub')),result)
        self.assertEqual(ai.clear_index(reopened,{'confirm':True}),{'cleared':1})
        self.assertTrue((self.root/'manual.epub').exists())
    @skipUnless(shutil.which('pdftotext'),'optional Poppler unavailable')
    def test_actual_pdf_pages_and_ai(self):
        body=self.body('manual.pdf');source=ai.search(self.lib,body)['sources'][0]
        self.assertEqual(source['page'],2);self.assertIn('belt',source['text'])
        with mock.patch.object(ai,'ollama',side_effect=[{'models':[{'name':'small','size':1,'digest':'x'}]},{'message':{'content':'Belt [S1]'}}]) as service:
            reply=ai.ask(self.lib,{**body,'model':'small'});self.assertFalse(reply['citation_warning'])
            self.assertEqual(json.loads(service.call_args.args[1]['messages'][1]['content'])['sources'][0]['page'],2)
    def test_pdf_missing_dependency_and_invalid_confirmation(self):
        with mock.patch.object(idx.shutil,'which',return_value=None):
            with self.assertRaisesRegex(ValueError,'poppler-utils'):ai.search(self.lib,self.body('manual.pdf'))
        with self.assertRaises(ValueError):ai.search(self.lib,{**self.body('manual.epub'),'confirm':False})
        with self.assertRaises(ValueError):ai.clear_index(self.lib,{'confirm':False})
    def test_stale_file_does_not_reuse_cache(self):
        body=self.body('manual.epub');ai.search(self.lib,body)
        (self.root/'manual.epub').write_bytes(b'replaced')
        with self.assertRaises(ValueError):ai.search(self.lib,body)
        self.lib.scan()
        with self.assertRaises(ValueError):ai.search(self.lib,body)
    def test_cache_limit(self):
        with mock.patch.object(idx,'MAX_FILES',0):
            ai.search(self.lib,self.body('manual.epub'))
        self.assertEqual(ai.clear_index(self.lib,{'confirm':True})['cleared'],0)
    def test_http_search_and_clear(self):
        server=create_server(Repository(self.base/'main.db'),port=0, require_auth=False)
        server.survival_library.set_root(self.root);server.survival_library.scan()
        t=Thread(target=server.serve_forever,daemon=True);t.start()
        def request(action,body,headers=None):
            c=HTTPConnection('127.0.0.1',server.server_port,timeout=15)
            try:
                c.request('POST','/api/emergency/survival-library/ai/'+action,json.dumps(body),{'Content-Type':'application/json',**(headers or {})})
                r=c.getresponse();return r.status,json.loads(r.read())
            finally:c.close()
        try:
            body={**self.body('manual.epub'),'files':[self.selection('manual.epub',server.survival_library)]}
            self.assertEqual(request('search',body,{'Sec-Fetch-Site':'same-site'})[0],403)
            self.assertEqual(request('search',body)[1]['sources'][0]['chapter'],1)
            self.assertEqual(request('clear-index',{'confirm':True})[1]['cleared'],1)
        finally:server.shutdown();server.server_close();t.join(3)
