import base64
from http.client import HTTPConnection
import os
from pathlib import Path
import tempfile
import unittest
from urllib.parse import urlsplit
from openrf.survival_library import Library
from openrf.survival_sharing import Sharing,private_address
from openrf import survival_portable,survival_documents

class SharingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.root=self.base/'library';self.root.mkdir()
        (self.root/'a.txt').write_text('Water and shelter')
        (self.root/'secret.txt').write_text('Private')
        (self.root/'book.zim').write_bytes(b'ZIM fixture')
        (self.root/'unsafe.html').write_text('<p>Guide</p><script>alert(1)</script>')
        self.library=Library(self.base/'db.sqlite');self.library.set_root(self.root);self.library.scan()
        self.sharing=Sharing(self.library);self.addCleanup(self.sharing.stop)
    def choose(self,*names):
        return [{'file':r['relative_path'],'revision':r['revision']} for r in self.library.resources() if r['relative_path'] in names]
    def start(self,*names):
        self.status=self.sharing.start('127.0.0.1',self.choose(*names),15,'http',confirm_cleartext=True)
        self.port=urlsplit(self.status['url']).port
        self.auth='Basic '+base64.b64encode(('openrf:'+self.status['password']).encode()).decode()
    def request(self,path='/',auth=True,method='GET',headers=None):
        c=HTTPConnection('127.0.0.1',self.port,timeout=3)
        try:
            c.request(method,path,headers={**({'Authorization':self.auth} if auth else {}),**(headers or {})});r=c.getresponse();return r.status,r.read(),dict(r.getheaders())
        finally:c.close()
    def test_connection_qr_lifecycle(self):
        from unittest.mock import patch
        from openrf.survival_qr import connection_qr
        with patch('openrf.survival_sharing.connection_qr', wraps=connection_qr) as generate:
            self.start('a.txt')
            generate.assert_called_once_with(self.status['url'])
            self.assertEqual(self.status['qr_png'],connection_qr(self.status['url']))
            self.assertEqual(self.sharing.status()['qr_png'],self.status['qr_png'])
            self.assertEqual(generate.call_count,1)
            self.assertEqual(self.request(auth=False)[0],401)
            self.assertNotIn(b'data:image/png',self.request()[1])
            self.sharing.session.deadline=0
            self.assertNotIn('qr_png',self.sharing.status())
            self.sharing.stop()
            self.assertNotIn('qr_png',self.sharing.status())
    def test_private_only(self):
        for address in ('0.0.0.0','8.8.8.8','169.254.1.1','::1','foo'):
            with self.assertRaises(ValueError):private_address(address)
        self.assertEqual(private_address('192.168.4.1'),'192.168.4.1')
    def test_authenticated_selected_only_and_range(self):
        self.start('a.txt','book.zim')
        self.assertEqual(self.request(auth=False)[0],401)
        self.assertEqual(self.request(headers={'Authorization':'Basic incorrect'})[0],401)
        status,body,headers=self.request();self.assertEqual(status,200);self.assertIn(b'a.txt',body);self.assertNotIn(b'secret.txt',body)
        self.assertEqual(self.request('/api/emergency/library')[0],404)
        self.assertEqual(self.request('/file/2')[0],404)
        self.assertEqual(self.request('/file/0',headers={'Range':'bytes=0-4'})[:2],(206,b'Water'))
        self.assertEqual(self.request('/file/1')[:2],(200,b'ZIM fixture'))
        self.assertIn('attachment',self.request('/file/1')[2]['Content-Disposition'])
        self.assertEqual(self.request('/read/0')[:2],(200,b'Water and shelter'))
        self.assertEqual(self.request(method='POST')[0],405)
        self.assertEqual(self.request(headers={'Host':'evil.test'})[0],403)
        self.assertEqual(self.request(headers={'Sec-Fetch-Site':'cross-site'})[0],403)
    def test_guest_header_isolation_and_restarted_credentials(self):
        self.start('a.txt')
        self.assertEqual(self.request(headers={'Sec-Fetch-Site':'same-site'})[0],403)
        self.assertEqual(self.request(headers={'Origin':'null'})[0],403)
        self.assertEqual(self.request(headers={'Sec-Fetch-Site':'same-origin'})[0],200)
        self.assertEqual(self.request()[2]['Cross-Origin-Resource-Policy'],'same-origin')
        for name,values,expected,path in (
            ('Host', [f'127.0.0.1:{self.port}', 'evil.test'],403,'/'),
            ('Origin', [self.status['url'].rstrip('/'), 'null'],403,'/'),
            ('Sec-Fetch-Site', ['same-origin','cross-site'],403,'/'),
            ('Authorization', [self.auth,self.auth],401,'/'),
            ('Range', ['bytes=0-1','bytes=2-3'],416,'/file/0'),
        ):
            with self.subTest(header=name):
                c=HTTPConnection('127.0.0.1',self.port,timeout=3)
                try:
                    c.putrequest('GET',path,skip_host=name=='Host')
                    if name!='Authorization':c.putheader('Authorization',self.auth)
                    for value in values:c.putheader(name,value)
                    c.endheaders();r=c.getresponse();self.assertEqual(r.status,expected);r.read()
                finally:c.close()
        old=self.auth
        self.sharing.stop()
        self.start('a.txt')
        self.assertNotEqual(old,self.auth)
        self.assertEqual(self.request(headers={'Authorization':old})[0],401)
        self.assertEqual(self.request()[0],200)

    def test_html_and_changed_files(self):
        self.start('unsafe.html');self.assertEqual(self.request('/read/0')[:2],(200,b'Guide'))
        (self.root/'unsafe.html').write_text('Changed')
        self.assertEqual(self.request('/file/0')[0],409)
    def test_expire_stop_and_storage_change(self):
        self.start('a.txt');self.sharing.session.deadline=0
        self.assertEqual(self.sharing.status()['state'],'stopped');self.sharing.stop()
        self.start('a.txt');new=self.base/'other';new.mkdir();self.library.set_root(new)
        self.assertEqual(self.sharing.status()['state'],'stopped');self.assertEqual(self.request()[0],410)
        self.sharing.stop();self.assertEqual(self.sharing.status()['state'],'stopped')
    def test_invalid_revision_and_symlink(self):
        with self.assertRaises(ValueError):self.sharing.start('127.0.0.1',[{'file':'a.txt','revision':'stale'}],15,'http',confirm_cleartext=True)
        selection=self.choose('a.txt');(self.root/'a.txt').unlink();(self.root/'a.txt').symlink_to(self.root/'secret.txt')
        with self.assertRaises((ValueError,OSError)):self.sharing.start('127.0.0.1',selection,15,'http',confirm_cleartext=True)
    def test_portable_restore_no_overwrite(self):
        choice=self.choose('a.txt')[0];survival_documents.set_metadata(self.library,'a.txt','Water guide','Emergency','PRIVATE',choice['revision'])
        manifest=survival_portable.export(self.library,[choice]);self.assertNotIn('PRIVATE',str(manifest))
        new=self.base/'other';new.mkdir();import shutil;shutil.copy2(self.root/'a.txt',new/'a.txt')
        self.library.set_root(new);self.library.scan();result=survival_portable.restore(self.library,manifest)
        self.assertEqual(result['files'][0]['state'],'metadata_added_or_existing_kept');self.assertEqual(self.library.resources()[0]['title'],'Water guide')
        manifest['files'][0]['title']='Overwritten';survival_portable.restore(self.library,manifest);self.assertEqual(self.library.resources()[0]['title'],'Water guide')
        (new/'a.txt').write_text('Changed');self.assertEqual(survival_portable.restore(self.library,manifest)['files'][0]['state'],'not_indexed_or_changed')
        manifest['files'][0]['file']='../outside';self.assertRaises(ValueError,survival_portable.restore,self.library,manifest)
