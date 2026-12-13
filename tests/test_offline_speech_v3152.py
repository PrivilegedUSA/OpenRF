import base64
import http.client
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from openrf import offline_speech as speech
from openrf.server import create_server
from openrf.storage import Repository


class SpeechTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.binary = self.root / 'fixture-cli'
        self.model = self.root / 'fixture-model.bin'; self.model.write_bytes(b'fixture only')
        self.binary.write_text('#!/usr/bin/env python3\nimport sys,wave,pathlib\na=sys.argv\np=pathlib.Path(a[a.index("-f")+1]); assert p.parent.stat().st_mode & 0o077 == 0\nwith wave.open(str(p)) as w:\n assert (w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes())==(16000,1,2,4000)\npathlib.Path(a[a.index("-of")+1]+".txt").write_text("Synthetic transcript only")\n')
        self.binary.chmod(0o700)
        env = patch.dict(os.environ, {'OPENRF_WHISPER_CLI':str(self.binary),'OPENRF_WHISPER_MODEL':str(self.model)})
        env.start(); self.addCleanup(env.stop)
        self.body = {'consent':True,'pcm16_base64':base64.b64encode(b'\x01\x00'*4000).decode()}

    def test_real_subprocess_fixture(self):
        self.assertEqual(speech.status()['state'],'configured')
        before=set(Path(tempfile.gettempdir()).glob('openrf-speech-*'))
        code,result=speech.transcribe(self.body)
        self.assertEqual(code,200);self.assertEqual(result['text'],'Synthetic transcript only');self.assertTrue(result['review_required'])
        self.assertEqual(set(Path(tempfile.gettempdir()).glob('openrf-speech-*')),before)
        self.assertEqual(speech.status()['state'],'configured')

    def test_reject_bad_input(self):
        for body in [dict(self.body,consent=1),dict(self.body,model='x'),dict(self.body,pcm16_base64='!'),dict(self.body,pcm16_base64='A'*600000),dict(self.body,pcm16_base64='AAAA'),dict(self.body,pcm16_base64=base64.b64encode(b'\x00'*8000).decode()),dict(self.body,pcm16_base64=base64.b64encode(b'\x01'*8001).decode())]:
            with self.subTest(body=str(body)[:80]),self.assertRaises(ValueError):speech.decode_pcm(body)
        self.assertEqual(len(speech.decode_pcm(dict(self.body,pcm16_base64=base64.b64encode(b'\x01'*speech.MAX_PCM).decode()))),speech.MAX_PCM)

    def test_unavailable_busy_timeout_failure(self):
        with patch.dict(os.environ,{'OPENRF_WHISPER_MODEL':'relative.bin'}):
            self.assertEqual(speech.status()['state'],'unavailable');self.assertEqual(speech.transcribe(self.body)[0],503)
        with speech._LOCK:
            self.assertEqual(speech.status()['state'],'busy');self.assertEqual(speech.transcribe(self.body)[0],409)
        with patch.object(speech.subprocess,'run',side_effect=subprocess.TimeoutExpired('fixture',1)):
            self.assertEqual(speech.transcribe(self.body)[0],504)
        with patch.object(speech.subprocess,'run',return_value=subprocess.CompletedProcess([],1)):
            self.assertEqual(speech.transcribe(self.body)[0],502)
        self.assertFalse(speech._LOCK.locked())

    def test_output_limit(self):
        def oversized(args, **kw):
            Path(args[-1]+'.txt').write_bytes(b'x'*(speech.MAX_TEXT+1))
            return subprocess.CompletedProcess(args,0)
        with patch.object(speech.subprocess,'run',side_effect=oversized):
            self.assertEqual(speech.transcribe(self.body)[0],502)

    def test_http_private(self):
        server=create_server(Repository(self.root/'data.sqlite3'),port=0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def request(method,path,body=None,auth=False,headers=None):
            h={'Content-Type':'application/json',**(headers or {})}
            if auth:h['Authorization']='Bearer '+server.admin_token
            c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
            try:
                c.request(method,path,None if body is None else json.dumps(body),h);r=c.getresponse();return r.status,r.read()
            finally:c.close()
        try:
            path='/api/device/offline-speech'
            self.assertEqual(request('GET',path)[0],401)
            self.assertEqual(request('POST',path,self.body)[0],401)
            self.assertEqual(request('GET',path,auth=True)[0],200)
            self.assertEqual(request('POST',path,self.body,True,{'Origin':'https://example.invalid'})[0],403)
            self.assertEqual(request('POST',path+'?x=1',self.body,True)[0],400)
            self.assertEqual(request('POST',path,dict(self.body,consent=False),True)[0],400)
            self.assertEqual(json.loads(request('POST',path,self.body,True)[1])['text'],'Synthetic transcript only')
        finally:server.shutdown();server.server_close();thread.join(5)
