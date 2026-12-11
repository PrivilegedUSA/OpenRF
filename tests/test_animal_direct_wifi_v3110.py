"""RoamRF v0.1.25 protocol vectors and local TLS bench; no physical device."""
import hashlib
import hmac
import shutil
import socket
import ssl
import struct
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from openrf.animal_tracking import direct_wifi as wifi, profiles, positions
from openrf.request_errors import RequestValidationError
from openrf.storage import Repository

DEVICE = uuid.UUID(int=2)
KEY = bytes(range(1,33))  # public reference fixture only
NONCE = bytes(range(16))
STAMP = 1_800_000_000
NOW = (STAMP+10)*1000
VECTOR = '5252463100000000000000000000000000000002000102030405060708090a0b0c0d0e0f0000000000000000000000000000000300000000000dbba016e36000b81de680570fb4a05962f5a67366afee75901f63a28c29baf2f4cecf8dadd45cff8413fc87d57f'


def frame(nonce=NONCE, event=3, fix=(STAMP+1)*1000, lat=384000000, lon=-1206000000, battery=87, mv=4020):
    raw=b'RRF1'+DEVICE.bytes+nonce+uuid.UUID(int=event).bytes+struct.pack('>qiiBH',fix,lat,lon,battery,mv)
    return raw+hmac.digest(KEY,raw,'sha256')


class DirectTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.repo=Repository(Path(tmp.name)/'db')
        self.profile_body=dict(action='create',confirm=True,name='Dog',species='Dog',notes='',receiver_scope='direct-wifi',collar_id=str(DEVICE))
        with patch('openrf.animal_tracking.profiles.now_iso',return_value=datetime.fromtimestamp(STAMP,timezone.utc).isoformat()):
            self.animal=profiles.change(self.repo,self.profile_body)['profiles'][0]
        self.body=dict(action='poll',confirm=True,animal_id=self.animal['id'],assignment_id=self.animal['assignment_id'],revision=1,address='192.168.1.20',port=4443,key=KEY.hex(),certificate='fixture',fingerprint='a'*64)

    def call(self, raw=None, receipt=NOW, **kw):
        report=wifi.verify_frame(frame() if raw is None else raw,DEVICE,NONCE,KEY,receipt)
        with patch.object(wifi,'_tls_context',return_value=(None,b'')), patch.object(wifi,'_poll',return_value=(report,receipt)):
            return wifi.operate(self.repo,self.body|kw)

    def snap(self):
        with self.repo._connect() as db:
            return positions.snapshot(db,self.animal['assignment_id'],now_ms=NOW)

    def test_wire_vector_and_tamper(self):
        raw=bytes.fromhex(VECTOR)
        self.assertEqual(frame(fix=900000),raw)
        value=wifi.verify_frame(raw,DEVICE,NONCE,KEY,1000000)
        self.assertEqual((value['latitude'],value['longitude'],value['battery_mv']),(38.4,-120.6,4020))
        for i in range(len(raw)):
            changed=bytearray(raw);changed[i]^=1
            with self.assertRaises(RequestValidationError): wifi.verify_frame(changed,DEVICE,NONCE,KEY,1000000)
        for bad in (raw[:-1],raw+b'\x00',frame(fix=NOW+1),frame(event=0),frame(lat=900000001),frame(battery=101),frame(lat=0,lon=0)):
            with self.assertRaises(RequestValidationError): wifi.verify_frame(bad,DEVICE,NONCE,KEY,NOW)
        with self.assertRaises(RequestValidationError): wifi.verify_frame(raw,DEVICE,b'X'*16,KEY,NOW)
        req=wifi.request_frame(DEVICE,b'S'*16,NONCE,KEY)
        self.assertEqual(len(req),84);self.assertEqual(req[:52],b'RRP1'+DEVICE.bytes+b'S'*16+NONCE)
        self.assertEqual(req[52:],hmac.digest(KEY,req[:52],'sha256'))

    def test_persistent_replay_and_conflict(self):
        self.assertEqual(self.call()['status'],'ACCEPTED'); original=self.snap()
        self.repo=Repository(self.repo.path)
        self.assertEqual(self.call(receipt=NOW+1000)['status'],'DUPLICATE');self.assertEqual(self.snap(),original)
        self.assertEqual(self.call(frame(fix=(STAMP+2)*1000))['status'],'EVENT_CONFLICT');self.assertIsNone(self.snap()['latitude'])
        self.assertEqual(self.call(frame(event=4,fix=(STAMP+3)*1000))['status'],'ACCEPTED')
        self.assertEqual(self.call(frame(event=5,fix=(STAMP+2)*1000))['status'],'OLDER')
        self.assertEqual(self.call(frame(event=6,fix=STAMP*1000))['status'],'BEFORE_ASSIGNMENT')
        self.assertEqual(self.snap()['fix_utc_ms'],(STAMP+3)*1000)
        with self.repo._connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM animal_latest_telemetry').fetchone()[0],0)

    def test_endpoint_and_assignment(self):
        for values in ({'address':'127.0.0.1'},{'address':'8.8.8.8'},{'address':'169.254.1.1'},{'address':'host.local'},{'port':True},{'key':'0'*64},{'confirm':False},{'assignment_id':999}):
            with self.assertRaises(RequestValidationError): self.call(**values)
        self.assertIsNone(self.snap())
        with self.assertRaises(RequestValidationError): profiles.change(self.repo,self.profile_body)
        with self.assertRaises(RequestValidationError): profiles.change(self.repo,self.profile_body|{'collar_id':'!12345678'})
        self.call()
        profiles.change(self.repo,self.profile_body|dict(action='update',id=self.animal['id'],revision=1,receiver_scope='',collar_id=''))
        with self.assertRaises(RequestValidationError): self.call()
        with self.repo._connect() as db: self.assertEqual(db.execute('SELECT count(*) FROM animal_direct_events').fetchone()[0],0)

    def test_recheck_after_network(self):
        def poll(*args):
            profiles.change(self.repo,self.profile_body|dict(action='update',id=self.animal['id'],revision=1,name='Changed'))
            return wifi.verify_frame(frame(),DEVICE,NONCE,KEY,NOW),NOW
        with patch.object(wifi,'_tls_context',return_value=(None,b'')),patch.object(wifi,'_poll',side_effect=poll):
            with self.assertRaises(RequestValidationError): wifi.operate(self.repo,self.body)
        self.assertIsNone(self.snap())

    def test_authenticated_endpoint(self):
        import http.client
        import json
        from openrf.server import create_server
        server=create_server(self.repo,port=0,require_auth=True)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        def req(auth=True,cross=False,query='',payload=self.body):
            headers={'Content-Type':'application/json'}
            if auth: headers['Authorization']='Bearer '+server.admin_token
            if cross: headers['Sec-Fetch-Site']='cross-site'
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                conn.request('POST','/api/animals/direct-wifi'+query,json.dumps(payload),headers)
                r=conn.getresponse();r.read();return r.status
            finally: conn.close()
        try:
            with patch.object(wifi,'_tls_context',return_value=(None,b'')),patch.object(wifi,'_poll',return_value=(wifi.verify_frame(frame(),DEVICE,NONCE,KEY,NOW),NOW)) as poll:
                self.assertEqual(req(auth=False),401)
                self.assertEqual(req(cross=True),403)
                self.assertEqual(req(query='?x=1'),400)
                self.assertEqual(req(payload=[]),400)
                self.assertEqual(poll.call_count,0)
                self.assertEqual(req(),200)
                self.assertEqual(poll.call_count,1)
        finally: server.shutdown();server.server_close();worker.join(5)

    @unittest.skipUnless(shutil.which('openssl'),'OpenSSL executable unavailable for TLS fixture')
    def test_actual_local_tls_transport(self):
        # Local synthetic fixture only. _poll is internal; operate rejects loopback endpoints.
        with tempfile.TemporaryDirectory() as td:
            cert,key=Path(td)/'cert.pem',Path(td)/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(key),'-out',str(cert),'-days','1','-subj','/CN=fixture'],check=True,capture_output=True,timeout=10)
            pem=cert.read_text();der=ssl.PEM_cert_to_DER_cert(pem);pin=hashlib.sha256(der).hexdigest()
            ctx,expected=wifi._tls_context(pem,pin)
            with self.assertRaises(RequestValidationError): wifi._tls_context(pem,'0'*64)
            server_ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);server_ctx.load_cert_chain(cert,key)
            for trailing in (False,True):
                errors=[]
                with socket.socket() as listener:
                    listener.bind(('127.0.0.1',0));listener.listen(1);listener.settimeout(5)
                    def serve():
                        try:
                            with listener.accept()[0] as tcp,server_ctx.wrap_socket(tcp,server_side=True) as conn:
                                conn.settimeout(5);conn.sendall(b'S'*16)
                                req=wifi._read(conn,84,time.monotonic()+5)
                                self.assertEqual(req,wifi.request_frame(DEVICE,b'S'*16,req[36:52],KEY))
                                conn.sendall(frame(nonce=req[36:52],fix=int(time.time()*1000)-1000)+(b'x' if trailing else b''))
                        except BaseException as exc: errors.append(exc)
                    worker=threading.Thread(target=serve,daemon=True);worker.start()
                    if trailing:
                        with self.assertRaises(RequestValidationError): wifi._poll('127.0.0.1',listener.getsockname()[1],DEVICE,KEY,ctx,expected)
                    else:
                        report,_=wifi._poll('127.0.0.1',listener.getsockname()[1],DEVICE,KEY,ctx,expected);self.assertEqual(report['battery_percent'],87)
                    worker.join(6);self.assertFalse(worker.is_alive());self.assertEqual(errors,[])
