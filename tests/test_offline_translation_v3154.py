import http.client
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from openrf import offline_translation as translation
from openrf.server import create_server
from openrf.storage import Repository


class TranslationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.binary = self.root / 'fixture-cli'
        self.binary.write_text('''#!/usr/bin/env python3
import os,sys
assert sys.argv[1:]==['--from-lang','en','--to-lang','es']
assert os.environ['ARGOS_MODEL_PROVIDER']=='OPENNMT'
assert os.environ['ARGOS_CHUNK_TYPE']=='NONE'
assert 'OPENAI_API_KEY' not in os.environ
assert sys.stdin.read()=='Hello'
print('Hola (fixture only)')
''')
        self.binary.chmod(0o700)
        env = patch.dict(os.environ, {'OPENRF_ARGOS_CLI':str(self.binary),'OPENAI_API_KEY':'fixture'})
        env.start(); self.addCleanup(env.stop)
        self.body = {'consent':True,'source':'en','target':'es','text':'Hello'}

    def test_subprocess(self):
        self.assertEqual(translation.status()['state'],'configured')
        self.assertFalse(translation.status()['models_verified'])
        before=set(Path(tempfile.gettempdir()).glob('openrf-translation-*'))
        code,result=translation.translate(self.body)
        self.assertEqual(code,200);self.assertEqual(result['text'],'Hola (fixture only)');self.assertTrue(result['review_required'])
        self.assertEqual(set(Path(tempfile.gettempdir()).glob('openrf-translation-*')),before)

    def test_invalid(self):
        for body in [None,dict(self.body,consent=1),dict(self.body,target='en'),dict(self.body,source=['en']),dict(self.body,target='--help'),dict(self.body,text=' '),dict(self.body,text='x'*2001),dict(self.body,text='a\0'),dict(self.body,text='\ud800'),dict(self.body,model='x')]:
            with self.subTest(body=str(body)[:80]),self.assertRaises(ValueError):translation.validate(body)

    def test_busy_missing_timeout_failure(self):
        with patch.dict(os.environ,{'OPENRF_ARGOS_CLI':'relative'}):
            self.assertEqual(translation.translate(self.body)[0],503)
        with translation._LOCK:
            self.assertEqual(translation.translate(self.body)[0],409)
        with patch.object(translation.subprocess,'run',side_effect=subprocess.TimeoutExpired('fixture',1)):
            self.assertEqual(translation.translate(self.body)[0],504)
        with patch.object(translation.subprocess,'run',return_value=subprocess.CompletedProcess([],1)):
            self.assertEqual(translation.translate(self.body)[0],502)
        self.assertFalse(translation._LOCK.locked())

    def test_output_limit(self):
        def oversized(args, **kw):
            kw['stdout'].write(b'x'*(translation.MAX_OUTPUT+1))
            return subprocess.CompletedProcess(args,0)
        with patch.object(translation.subprocess,'run',side_effect=oversized):
            self.assertEqual(translation.translate(self.body)[0],502)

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
            path='/api/device/offline-translation'
            self.assertEqual(request('GET',path)[0],401)
            self.assertEqual(request('POST',path,self.body)[0],401)
            self.assertEqual(request('GET',path,auth=True)[0],200)
            self.assertEqual(request('POST',path,self.body,True,{'Origin':'https://example.invalid'})[0],403)
            self.assertEqual(request('POST',path+'?x=1',self.body,True)[0],400)
            self.assertEqual(request('POST',path,dict(self.body,consent=False),True)[0],400)
            self.assertEqual(json.loads(request('POST',path,self.body,True)[1])['text'],'Hola (fixture only)')
        finally:server.shutdown();server.server_close();thread.join(5)
