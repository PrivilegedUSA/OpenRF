from unittest import mock, TestCase
from urllib.parse import urlencode
import test_survival_sharing_v271 as base
from test_survival_zim_search_v274 import FAKE
from openrf.survival_kiwix import KiwixReader

class GuestZimTests(TestCase):
    choose=base.SharingTests.choose
    start=base.SharingTests.start
    request=base.SharingTests.request
    def setUp(self):
        # Test-only trusted Python executable; kernel enforcement tested separately.
        from unittest.mock import patch as test_patch
        policy = test_patch('openrf.survival_kiwix.isolation_mode', return_value='trusted-local')
        policy.start(); self.addCleanup(policy.stop)
        base.SharingTests.setUp(self)
        from openrf.survival_kiwix import native_kiwix_enabled
        gate = mock.patch('openrf.survival_sharing.guest_kiwix_enabled', side_effect=native_kiwix_enabled)
        gate.start(); self.addCleanup(gate.stop)
        factory = mock.patch('openrf.survival_guest_zim.KiwixReader',
                             side_effect=lambda library, **kwargs: KiwixReader(library))
        factory.start(); self.addCleanup(factory.stop)
        for name in ('alpha','beta','private'):
            (self.root/(name+'.zim')).write_bytes(b'ZIM\x04fixture')
        self.library.scan()
        fake=self.base/'kiwix-serve'
        fake.write_text(FAKE.replace('Water reference {book}</p>', 'Water reference {book}</p><a href="Other">Other article</a><a href="/content/private/A/Secret">Private link</a><a href="https://evil.invalid/">External link</a>'))
        fake.chmod(0o700)
        patch=mock.patch('openrf.survival_kiwix.shutil.which',return_value=str(fake))
        patch.start();self.addCleanup(patch.stop)
    def browse(self,index=0,**params):
        return self.request(f'/zim/{index}?'+urlencode(params))
    def test_browsing_auth_search_links_and_process_cleanup(self):
        host=KiwixReader(self.library);self.addCleanup(host.close);before=host.start('private.zim')
        self.start('alpha.zim','beta.zim')
        self.assertIn(b'Browse archive',self.request()[1]);self.assertEqual(self.request('/zim/0?q=water',auth=False)[0],401)
        status,body,headers=self.request('/zim/0');self.assertEqual(status,200);self.assertIn(b'<form',body);self.assertIn("form-action 'self'",headers['Content-Security-Policy'])
        status,body,_=self.browse(q='water');self.assertEqual(status,200);self.assertIn(b'Water alpha',body);self.assertNotIn(b'evil.invalid',body)
        status,body,_=self.browse(article='/content/alpha/A/Water');self.assertEqual(status,200);self.assertIn(b'Water reference alpha',body);self.assertIn(b'article=%2Fcontent%2Falpha%2FA%2FOther',body);self.assertNotIn(b'<script',body);self.assertNotIn(b'evil.invalid',body);self.assertNotIn(b'Private link</a>',body)
        self.assertEqual(self.browse(1,q='water')[0],200);self.assertEqual(host.status(),before);self.assertEqual(host.reading.list()['history'],[])
        proc=self.sharing.session.zim.reader.process;self.sharing.stop();self.assertIsNotNone(proc.poll())
    def test_browsing_rejects_other_books_and_external_paths(self):
        self.start('alpha.zim','a.txt'); alpha=next(i for i,f in enumerate(self.sharing.session.files) if f['file']=='alpha.zim'); other=1-alpha
        for path in ('/content/private/A/Secret','https://evil.invalid/','/content/alpha/%2e%2e/Secret','/api/emergency/library','/content/alpha/A/Redirect'):
            with self.subTest(path=path):self.assertEqual(self.browse(alpha,article=path)[0],409)
        self.assertEqual(self.browse(other,q='water')[0],404);self.assertEqual(self.browse(2,q='water')[0],404)
        self.assertEqual(self.request(f'/zim/{alpha}?q=water&q=other')[0],409);self.assertEqual(self.request('/zim/0?q=water',headers={'Host':'evil.invalid'})[0],403)
    def test_changed_archive_and_missing_kiwix(self):
        self.start('alpha.zim')
        with mock.patch('openrf.survival_kiwix.shutil.which',return_value=None):self.assertEqual(self.browse(q='water')[0],409)
        self.assertEqual(self.browse(q='water')[0],200)
        (self.root/'alpha.zim').write_bytes(b'ZIM\x04changed')
        self.assertEqual(self.browse(q='water')[0],409)

    def test_hardened_launch_blocks_guest_zim_but_not_file_download(self):
        self.start('alpha.zim')
        with mock.patch.dict('os.environ', {'OPENRF_DISABLE_NATIVE_KIWIX':'1'}), \
             mock.patch('openrf.survival_kiwix.subprocess.Popen') as launch:
            self.assertEqual(self.browse(q='water')[0],409)
            self.assertEqual(self.request('/zim/0')[0],409)
            status,body,_=self.request()
            self.assertEqual(status,200);self.assertNotIn(b'Browse archive',body)
            self.assertIn(b'disabled by the host security policy',body)
            self.assertEqual(self.request('/file/0')[0],200)
            launch.assert_not_called()

    def test_guest_browsing_default_policy_keeps_downloads(self):
        from openrf.survival_kiwix import guest_kiwix_enabled
        self.start('alpha.zim')
        with mock.patch('openrf.survival_sharing.guest_kiwix_enabled', side_effect=guest_kiwix_enabled), \
             mock.patch.dict('os.environ', {'OPENRF_ENABLE_GUEST_KIWIX':'0'}), \
             mock.patch('openrf.survival_guest_zim.KiwixReader') as launch:
            status, body, _ = self.request()
            self.assertEqual(status, 200)
            self.assertNotIn(b'Browse archive', body)
            self.assertEqual(self.browse(q='water')[0], 409)
            self.assertEqual(self.request('/file/0')[0], 200)
            launch.assert_not_called()
