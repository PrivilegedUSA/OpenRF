import hashlib
import shutil
import socket
import ssl
from http.client import HTTPSConnection
from unittest.mock import patch
from urllib.parse import urlsplit
from openrf.survival_qr import connection_qr
from openrf import survival_tls
import test_survival_sharing_v271 as fixture

# Reuse the fixture without collecting its inherited test methods twice.
import unittest
class TLSGuestTests(unittest.TestCase):
    setUp = fixture.SharingTests.setUp
    choose = fixture.SharingTests.choose

    def test_missing_dependency_fails_closed(self):
        with patch('openrf.survival_tls.shutil.which', return_value=None):
            self.assertFalse(self.sharing.status()['https_available'])
            with self.assertRaisesRegex(ValueError, 'No HTTP fallback'):
                self.sharing.start('127.0.0.1',self.choose('a.txt'),15,'https')
            self.assertEqual(self.sharing.status()['state'],'stopped')
        with self.assertRaises(ValueError):self.sharing.start('127.0.0.1',self.choose('a.txt'),15,'ftp')

    @unittest.skipUnless(shutil.which('openssl'), 'optional OpenSSL not installed')
    def test_actual_tls_guest(self):
        import base64
        status=self.sharing.start('127.0.0.1',self.choose('a.txt'),15,'https')
        self.assertEqual(status['transport'],'https')
        self.assertEqual(status['qr_png'],connection_qr(status['url']))
        port=urlsplit(status['url']).port
        # First prove a normal trust store rejects the unknown self-signed certificate.
        c=HTTPSConnection('127.0.0.1',port,timeout=4)
        try:
            with self.assertRaises(ssl.SSLCertVerificationError):c.connect()
        finally:c.close()
        # Test-only pinning: compare exact certificate before sending authentication.
        def request(path='/',headers=None):
            c=HTTPSConnection('127.0.0.1',port,timeout=4,context=ssl._create_unverified_context())
            try:
                c.connect();der=c.sock.getpeercert(binary_form=True)
                self.assertEqual(':'.join(f'{b:02X}' for b in hashlib.sha256(der).digest()),status['certificate_sha256'])
                self.assertIn(c.sock.version(),('TLSv1.2','TLSv1.3'))
                c.request('GET',path,headers=headers or {});r=c.getresponse();return r.status,r.read()
            finally:c.close()
        auth={'Authorization':'Basic '+base64.b64encode(('openrf:'+status['password']).encode()).decode()}
        self.assertEqual(request()[0],401)
        self.assertEqual(request('/read/0',auth),(200,b'Water and shelter'))
        self.assertIn(b'TLS',request('/',auth)[1]);self.assertEqual(request('/file/1',auth)[0],404)
        self.assertEqual(request('/',{**auth,'Origin':status['url'].rstrip('/')})[0],200)
        self.assertEqual(request('/',{**auth,'Origin':status['url'].replace('https:','http:').rstrip('/')})[0],403)
        # A client that never handshakes must not block other clients.
        stalled=socket.create_connection(('127.0.0.1',port),timeout=2)
        try:
            self.assertEqual(request('/file/0',{**auth,'Range':'bytes=0-4'}),(206,b'Water'))
        finally:stalled.close()
        self.sharing.stop();self.assertNotIn('certificate_sha256',self.sharing.status())
        other=self.sharing.start('127.0.0.1',self.choose('a.txt'),15,'https')
        self.assertNotEqual(other['certificate_sha256'],status['certificate_sha256'])
