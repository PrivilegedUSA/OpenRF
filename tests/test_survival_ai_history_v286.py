import json
from tempfile import TemporaryDirectory
from pathlib import Path
from threading import Thread
from http.client import HTTPConnection
from unittest import TestCase, mock
from openrf.survival_library import Library
from openrf import survival_ai_history as history
from openrf.server import create_server
from openrf.storage import Repository

RESULT={'state':'answered','answer':'Example [S1]','sources':[{'id':'S1','title':'Water','text':'Example excerpt','kind':'handbook'}],'citation_warning':False}

class SavedAI(TestCase):
    def test_persistence_defaults_and_delete(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'library.sqlite3';lib=Library(path)
            self.assertEqual(history.listing(lib)['auto_save'],False)
            self.assertIsNone(history.auto_save(lib,'water','tiny',RESULT))
            self.assertEqual(history.listing(lib)['items'],[])
            body={'confirm':True,'question':'water','model':'tiny','result':RESULT}
            ident=history.action(lib,'save',body)['id']
            self.assertEqual(history.action(lib,'save',body)['id'],ident)
            lib=Library(path)
            self.assertEqual(len(history.listing(lib)['items']),1)
            self.assertEqual(history.action(lib,'open',{'confirm':True,'id':ident})['result'],RESULT)
            history.action(lib,'settings',{'confirm':True,'auto_save':True})
            lib=Library(path)
            self.assertTrue(history.listing(lib)['auto_save'])
            second=history.auto_save(lib,'different','tiny',RESULT)
            self.assertNotEqual(second,ident)
            history.action(lib,'settings',{'confirm':True,'auto_save':False})
            self.assertIsNone(history.auto_save(lib,'another','tiny',RESULT))
            self.assertEqual(len(history.listing(lib)['items']),2)
            history.action(lib,'delete',{'confirm':True,'id':ident})
            with self.assertRaises(ValueError):history.action(lib,'open',{'confirm':True,'id':ident})
            with self.assertRaises(ValueError):history.action(lib,'save',{**body,'confirm':False})
            with self.assertRaises(ValueError):history.action(lib,'save',{**body,'result':{'state':'no_sources'}})
            with mock.patch.object(history,'LIMIT',1):
                with self.assertRaisesRegex(ValueError,'limit'):history.action(lib,'save',body)
    def test_http_auto_save_and_origin(self):
        with TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'openrf.sqlite3'),port=0, require_auth=False)
            worker=Thread(target=server.serve_forever,daemon=True);worker.start()
            def req(path,body=None,headers=None):
                c=HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                try:
                    c.request('GET' if body is None else 'POST','/api/emergency/survival-library/ai/'+path,None if body is None else json.dumps(body),{'Content-Type':'application/json',**(headers or {})})
                    r=c.getresponse();return r.status,json.loads(r.read())
                finally:c.close()
            try:
                self.assertEqual(req('history')[1]['items'],[])
                self.assertEqual(req('history',headers={'Origin':'https://example.org'})[0],403)
                self.assertEqual(req('history/settings',{'confirm':True,'auto_save':True},{'Origin':'https://example.org'})[0],403)
                self.assertEqual(req('history/settings',{'confirm':True,'auto_save':True})[0],200)
                with mock.patch('openrf.survival_ai.ask',return_value=dict(RESULT)):
                    status,result=req('ask',{'confirm':True,'question':'water','model':'tiny','files':[],'handbook':True})
                    self.assertEqual(status,200);self.assertIn('saved_id',result)
                ident=result['saved_id'];self.assertEqual(req('history/open',{'confirm':True,'id':ident})[1]['result'],RESULT)
                self.assertEqual(req('history/delete',{'confirm':True,'id':ident})[0],200)
                self.assertEqual(req('history')[1]['items'],[])
                with mock.patch('openrf.survival_ai.ask',return_value=dict(RESULT)),mock.patch('openrf.survival_ai_history.auto_save',side_effect=ValueError('full')):
                    status,result=req('ask',{'question':'water','model':'tiny'});self.assertEqual(status,200);self.assertIn('save_error',result);self.assertEqual(result['answer'],RESULT['answer'])
            finally:server.shutdown();server.server_close();worker.join(3)
