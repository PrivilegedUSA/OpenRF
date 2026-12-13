"""Synthetic Medical ID disclosure and separate listener regression tests."""
from base64 import b64encode
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.parse import urlsplit
from openrf import medical_id as m
from openrf.request_errors import RequestValidationError
from openrf.storage import Repository
from openrf.server import create_server


class MedicalIDTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'db.sqlite3'; self.repo = Repository(self.path)

    def change(self, action='save', **kwargs):
        return m.change(self.repo, {'action': action, 'confirmed': True,
                                   'revision': m.listing(self.repo)['revision'], **kwargs})

    def test_default_and_selection(self):
        self.assertEqual(m.listing(self.repo), {'revision': 0, 'enabled': False, 'fields': {}})
        self.assertIsNone(m.document(self.repo, public=True))
        self.change(fields={'name': 'Synthetic', 'allergies': '  ', 'other': 'Example'}, enabled=False)
        self.assertIsNone(m.document(self.repo, public=True))
        self.assertIn(b'Synthetic', m.document(self.repo, public=False))
        self.assertNotIn(b'Allergies', m.document(self.repo, public=False))
        self.change(fields={'contact': 'Synthetic contact'}, enabled=True)
        self.assertIn(b'Synthetic contact', m.document(self.repo, public=True))
        self.assertNotIn(b'Synthetic</dd>', m.document(self.repo, public=True))

    def test_restart_disable_delete(self):
        self.change(fields={'name': 'Synthetic'}, enabled=True)
        self.repo = Repository(self.path)
        self.assertTrue(m.listing(self.repo)['enabled'])
        self.change('disable')
        self.assertIsNone(m.document(self.repo, public=True))
        self.assertIn(b'Synthetic', m.document(self.repo, public=False))
        self.change('delete')
        self.assertEqual(m.listing(self.repo)['fields'], {})
        self.assertIsNone(m.document(self.repo, public=False))

    def test_invalid_fields_and_consent(self):
        for body in ({'fields': {}, 'enabled': True}, {'fields': {'vault': 'private'}, 'enabled': True},
                     {'fields': {'name': 'x'*101}, 'enabled': False}, {'fields': {'name': 9}, 'enabled': False},
                     {'fields': {'name': '\x00'}, 'enabled': False}, {'fields': {'name': '\ud800'}, 'enabled': False},
                     {'fields': {'name': 'x'}, 'enabled': 1}, {'fields': {'name': 'x'}, 'enabled': True, 'confirmed': 1},
                     {'fields': {'name': 'x'}, 'enabled': True, 'revision': True}):
            with self.subTest(body=body), self.assertRaises(RequestValidationError): self.change(**body)
        self.assertEqual(m.listing(self.repo)['revision'], 0)

    def test_stale_write_and_html_escape(self):
        self.change(fields={'other': '<script>alert(1)</script>\n"test" & <img src=x>'}, enabled=True)
        with self.assertRaises(RequestValidationError): self.change('disable', revision=0)
        raw = m.document(self.repo, public=True)
        self.assertNotIn(b'<script>', raw); self.assertNotIn(b'<img', raw)
        self.assertIn(b'&lt;script&gt;', raw); self.assertIn(b'&amp;', raw)
        self.assertNotIn(b'revision', raw)

    def test_backup_recovery(self):
        from openrf.local_backup import create
        from openrf.local_recovery import verify, recover, CONFIRMATION
        self.change(fields={'name':'Synthetic'}, enabled=False)
        output = TemporaryDirectory(); self.addCleanup(output.cleanup)
        archive = Path(output.name)/'backup.zip'; create(self.path, archive, confirmation='CREATE PRIVATE BACKUP')
        report = verify(archive); dest = Path(output.name)/'recovered'
        recover(archive, dest, confirmation=CONFIRMATION, expected_review=report['review_id'])
        self.assertEqual(m.listing(Repository(dest/'data'/self.path.name)), m.listing(self.repo))

    def test_http_and_guest_isolation(self):
        server = create_server(self.repo, port=0)
        thread = Thread(target=server.serve_forever, daemon=True); thread.start()
        def call(method, path, *, auth=None, body=None, headers=None, port=None):
            c = HTTPConnection('127.0.0.1', port or server.server_port, timeout=5)
            try:
                h = {'Content-Type':'application/json', **(headers or {})}
                if auth: h['Authorization'] = auth
                c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
                r = c.getresponse(); return r.status, dict(r.getheaders()), r.read()
            finally: c.close()
        auth = 'Bearer '+server.admin_token
        api = '/api/field/medical-id'
        body = {'action':'save','confirmed':True,'revision':0,'fields':{'name':'Synthetic disclosure'},'enabled':True}
        try:
            self.assertEqual(call('GET','/medical-id')[0],404)
            self.assertEqual(call('GET',api)[0],401)
            self.assertEqual(call('POST',api,body=body)[0],401)
            self.assertEqual(call('GET',api+'/print')[0],401)
            self.assertEqual(call('POST',api,auth=auth,body=body,headers={'Origin':'https://example.test'})[0],403)
            self.assertEqual(call('POST',api,auth=auth,body=body)[0],200)
            status, headers, raw = call('GET','/medical-id')
            self.assertEqual(status,200); self.assertIn(b'Synthetic disclosure',raw)
            self.assertEqual(headers['Cache-Control'],'no-store'); self.assertEqual(headers['X-Frame-Options'],'DENY')
            self.assertIn("default-src 'none'",headers['Content-Security-Policy'])
            self.assertNotIn('WWW-Authenticate',headers)
            for path, h in [('/medical-id?x=1',{}),('/medical-id',{'Sec-Fetch-Site':'cross-site'}),('/medical-id',{'Sec-Fetch-Dest':'iframe'}),('/medical-id',{'Host':'example.test'})]:
                self.assertEqual(call('GET',path,headers=h)[0],403)
            self.assertEqual(call('GET','/medical-id/')[0],404)
            self.assertEqual(call('POST','/medical-id',body=body)[0],401)
            self.assertEqual(call('GET',api+'/print',auth=auth)[0],200)
            self.assertEqual(call('GET',api,auth=auth)[0],200)
            root=self.path.parent/'guest'; root.mkdir(); (root/'guide.txt').write_text('Guest fixture')
            library=server.survival_library; library.set_root(root); library.scan(); item=library.resources()[0]
            sharing=server.survival_sharing
            info=sharing.start('127.0.0.1',[{'file':item['relative_path'],'revision':item['revision']}],15,'http',confirm_cleartext=True)
            try:
                guest='Basic '+b64encode(('openrf:'+info['password']).encode()).decode(); port=urlsplit(info['url']).port
                for path in ('/medical-id',api,api+'/print'):
                    status,_,raw=call('GET',path,auth=guest,port=port)
                    self.assertEqual(status,404); self.assertNotIn(b'Synthetic disclosure',raw)
            finally: sharing.stop()
            self.assertEqual(call('POST',api,auth=auth,body={'action':'disable','confirmed':True,'revision':1})[0],200)
            self.assertEqual(call('GET','/medical-id')[0],404)
            self.assertEqual(call('GET',api+'/print',auth=auth)[0],200)
        finally:
            server.shutdown(); server.server_close(); thread.join(5)
