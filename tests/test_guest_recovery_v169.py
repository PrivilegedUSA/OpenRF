"""C3 loopback HTTPS recovery, trust export, and stopped-only rotation."""
import hashlib
from http.client import HTTPSConnection, HTTPConnection
import json
import ssl
import unittest
from unittest.mock import patch
from urllib.parse import urlencode
from threading import Thread

from openrf.survival_tls import available
import test_guest_security_v168 as fixture


@unittest.skipUnless(available(), 'OpenSSL required')
class GuestRecoveryTests(unittest.TestCase):
    setUp = fixture.GuestSecurityTests.setUp
    start = fixture.GuestSecurityTests.start
    request = fixture.GuestSecurityTests.request
    invite = fixture.GuestSecurityTests.invite
    pair = fixture.GuestSecurityTests.pair
    me = fixture.GuestSecurityTests.me
    joined = fixture.GuestSecurityTests.joined
    action = fixture.GuestSecurityTests.action
    login = fixture.GuestSecurityTests.login

    def test_recover_key_keeps_identity_and_invalidates_old_browser(self):
        self.start(); a=self.joined('Alice'); b=self.joined('Bob')
        ident=a['participant']['id']; key=a['key']; cookie=self.login(key)
        state=self.action('pair_recover',ident)
        self.assertTrue(state['invitation']['recovery'])
        self.assertTrue(next(r for r in state['participants'] if r['id']==ident)['recovery_required'])
        self.assertEqual(self.me(key)[0],401); self.assertEqual(self.me(b['key'])[0],200)
        self.assertNotIn(b'Signed in as',self.request(self.session.path,headers={'Cookie':cookie})[1])
        with self.assertRaises(ValueError): self.action('pair_resume',ident)
        code=state['invitation']['code']
        status,raw,_=self.pair(code); self.assertEqual(status,201)
        recovered=json.loads(raw); self.assertEqual(recovered['participant']['id'],ident)
        self.assertNotEqual(recovered['key'],key); self.assertEqual(self.pair(code)[0],401)
        self.sharing.stop(); self.start()
        self.assertEqual(self.me(recovered['key'])[0],200); self.assertEqual(self.me(key)[0],401)

    def test_cancel_expiry_restart_and_revocation_fail_closed(self):
        self.start(); a=self.joined(); ident=a['participant']['id']
        code=self.action('pair_recover',ident)['invitation']['code']
        self.action('pair_cancel'); self.assertEqual(self.pair(code)[0],401)
        code=self.action('pair_recover',ident)['invitation']['code']
        with patch.object(self.session,'clock',return_value=self.session.invite[2]+1):
            self.assertEqual(self.pair(code)[0],401)
        self.sharing.stop(); self.start(); self.assertEqual(self.me(a['key'])[0],401)
        with self.assertRaises(ValueError): self.action('pair_resume',ident)
        code=self.action('pair_recover',ident)['invitation']['code']
        self.action('pair_revoke',ident); self.assertEqual(self.pair(code)[0],401)
        with self.assertRaises(ValueError): self.action('pair_recover',ident)

    def test_browser_recovery_form(self):
        self.start(); a=self.joined(); ident=a['participant']['id']
        code=self.action('pair_recover',ident)['invitation']['code']
        path=self.session.path
        self.assertIn(b'lost-key recovery',self.request(path)[1])
        headers={'Content-Type':'application/x-www-form-urlencoded','Origin':self.origin}
        status,body,response=self.request(path+'pair','POST',urlencode({'code':code}),headers)
        self.assertEqual(status,200); self.assertIn(b'only once',body)
        cookie=response['Set-Cookie'].split(';')[0]
        self.assertIn(b'Signed in as',self.request(path,headers={'Cookie':cookie})[1])
        self.assertEqual(self.pair(code)[0],401); self.assertEqual(self.me(a['key'])[0],401)
        self.assertEqual(self.request('/api/guest/v1/me',headers={'Cookie':cookie})[0],401)

    def test_export_and_stopped_rotation(self):
        self.start(); a=self.joined(); status=self.status
        pem=status['certificate_public_pem']; self.assertNotIn('PRIVATE KEY',pem)
        self.assertEqual(hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest(),status['certificate_sha256'].replace(':','').lower())
        ctx=ssl.create_default_context(cadata=pem)
        def connect():
            c=HTTPSConnection('127.0.0.1',self.port,context=ctx,timeout=3)
            try: c.request('GET','/'); return c.getresponse().status
            finally: c.close()
        self.assertEqual(connect(),303)
        with self.assertRaises(ValueError): self.sharing.recover_identity('127.0.0.1')
        identity=self.session.store.directory/'tls-127.0.0.1.pem'
        self.sharing.stop(); identity.write_text('broken')
        result=self.sharing.recover_identity('127.0.0.1')
        self.assertEqual(result['state'],'stopped'); self.assertIsNone(self.sharing.session)
        self.start(); self.assertEqual(self.status['certificate_sha256'],result['certificate_sha256'])
        self.assertNotEqual(self.status['certificate_sha256'],status['certificate_sha256'])
        with self.assertRaises(ssl.SSLCertVerificationError): connect()
        self.assertEqual(self.me(a['key'])[0],401)

    def test_rotation_failure_does_not_restore_keys(self):
        self.start(); a=self.joined(); self.sharing.stop()
        from openrf.request_errors import RequestValidationError
        with patch('openrf.survival_tls.session_context',side_effect=RequestValidationError('simulated failure')):
            with self.assertRaisesRegex(ValueError,'keys revoked'):
                self.sharing.recover_identity('127.0.0.1')
        self.assertIsNone(self.sharing.session)
        self.start(); self.assertEqual(self.me(a['key'])[0],401)

    def test_owner_recovery_route_confirmation(self):
        from openrf.server import create_server
        from openrf.storage import Repository
        server=create_server(Repository(self.base/'owner169.sqlite3'),port=0)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        def request(body, token=None):
            c=HTTPConnection('127.0.0.1',server.server_port,timeout=15)
            headers={'Content-Type':'application/json'}
            if token: headers['Authorization']='Bearer '+token
            try:
                c.request('POST','/api/emergency/survival-library/sharing/recover',json.dumps(body),headers)
                r=c.getresponse();return r.status,r.read()
            finally:c.close()
        try:
            body={'confirm':True,'address':'127.0.0.1'}
            self.assertEqual(request(body)[0],401)
            self.assertEqual(request(body,'x'*43)[0],401)
            self.assertEqual(request({**body,'confirm':False},server.admin_token)[0],400)
            code,raw=request(body,server.admin_token);self.assertEqual(code,200,raw)
            self.assertTrue(json.loads(raw)['recovery_complete'])
        finally:server.shutdown();thread.join(5);server.server_close()
