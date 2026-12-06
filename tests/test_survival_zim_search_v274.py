import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from openrf import survival_ai as ai
from openrf.survival_library import Library
from openrf.survival_kiwix import KiwixReader

FAKE = '''#!/usr/bin/env python3
import sys
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit,parse_qs
book=Path(sys.argv[3]).stem
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/search?'):
            q=parse_qs(urlsplit(self.path).query)
            if q.get('content')!=[book] or q.get('pattern')!=['water']:
                self.send_error(400);return
            raw=f'<a href="/content/{book}/A/Water">Water {book}</a><a href="/content/{book}/A/Redirect">Redirect</a><a href="https://evil.invalid/">Bad</a>'.encode()
        elif self.path==f'/content/{book}/A/Water':
            raw=f'<html><head>hidden</head><p>Water reference {book}</p><script>water evil</script><img src="https://evil.invalid/a"></html>'.encode()
        elif self.path==f'/content/{book}/A/Redirect':
            self.send_response(302);self.send_header('Location','https://evil.invalid');self.end_headers();return
        else:raw=b'fixture'
        self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(raw)
HTTPServer(('127.0.0.1',int(sys.argv[2].split('=')[1])),Handler).serve_forever()
'''
class ZimSearchTests(TestCase):
    def setUp(self):
        # Test-only trusted Python executable; kernel enforcement tested separately.
        from unittest.mock import patch as test_patch
        policy = test_patch('openrf.survival_kiwix.isolation_mode', return_value='trusted-local')
        policy.start(); self.addCleanup(policy.stop)
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup);self.base=Path(temp.name)
        self.root=self.base/'media';self.root.mkdir()
        for name in ('alpha','beta','private'):(self.root/(name+'.zim')).write_bytes(b'ZIM\x04fixture')
        self.lib=Library(self.base/'library.db');self.lib.set_root(self.root);self.lib.scan()
        fake=self.base/'kiwix-serve';fake.write_text(FAKE);fake.chmod(0o700)
        self.patch=mock.patch('openrf.survival_kiwix.shutil.which',return_value=str(fake));self.patch.start();self.addCleanup(self.patch.stop)
    def body(self,*names):
        rows={r['relative_path']:r for r in self.lib.resources()}
        return {'confirm':True,'question':'water','handbook':False,'files':[{'file':n+'.zim','revision':rows[n+'.zim']['revision']} for n in names]}
    def test_two_archives_inert_sources_and_main_reader_unchanged(self):
        reader=KiwixReader(self.lib);self.addCleanup(reader.close);before=reader.start('private.zim')
        with mock.patch.object(ai,'ollama') as model:
            result=ai.search(self.lib,self.body('alpha','beta'));model.assert_not_called()
        self.assertEqual({s['archive'] for s in result['sources']},{'alpha.zim','beta.zim'})
        self.assertNotIn('evil',str(result));self.assertNotIn('private',str(result))
        self.assertTrue(all('1 unreadable' in n for n in result['notices']))
        self.assertEqual(before,reader.status());self.assertEqual(reader.reading.list()['history'],[])
        entry={k:result['sources'][0][k] for k in ('archive','root','fingerprint','path','title')}
        self.assertEqual(reader.location_action('open',entry)['path'],entry['path'])
    def test_ai_context_includes_archive_and_path(self):
        with mock.patch.object(ai,'ollama',side_effect=[{'models':[{'name':'small','size':1,'digest':'x'}]},{'message':{'content':'Water [S1]'}}]) as service:
            result=ai.ask(self.lib,{**self.body('alpha'),'model':'small'})
            self.assertFalse(result['citation_warning']);self.assertEqual(result['sources'][0]['kind'],'zim')
            context=json.loads(service.call_args.args[1]['messages'][1]['content'])['sources'][0]
            self.assertEqual(context['archive'],'alpha.zim');self.assertEqual(context['path'],'/content/alpha/A/Water')
    def test_stale_and_missing_dependency(self):
        body=self.body('alpha');(self.root/'alpha.zim').write_bytes(b'ZIM\x04changed')
        with self.assertRaises(ValueError):ai.search(self.lib,body)
        with mock.patch('openrf.survival_kiwix.shutil.which',return_value=None),self.assertRaisesRegex(ValueError,'not installed'):
            ai.search(self.lib,self.body('beta'))
    def test_article_path_isolation(self):
        reader=KiwixReader(self.lib);self.addCleanup(reader.close);reader.start('alpha.zim');root,rev=reader.fingerprint('alpha.zim')
        for path in ('/','/content/beta/A/Water','https://evil.invalid','/content/alpha/A/Redirect','/content/alpha/%2e%2e/a'):
            with self.subTest(path=path),self.assertRaises(ValueError):reader.article_html(path,root,rev)

    def test_hardened_launch_blocks_zim_retrieval(self):
        with mock.patch.dict('os.environ', {'OPENRF_DISABLE_NATIVE_KIWIX':'1'}), \
             mock.patch('openrf.survival_kiwix.subprocess.Popen') as launch:
            with self.assertRaisesRegex(ValueError,'disabled by hardened launch policy'):
                ai.search(self.lib,self.body('alpha'))
            launch.assert_not_called()
