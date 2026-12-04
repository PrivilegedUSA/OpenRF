from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from http.client import HTTPConnection
from threading import Thread
import json
from openrf import survival_ai as ai
from openrf.survival_library import Library
from openrf.server import create_server
from openrf.storage import Repository

TAG = {'models':[{'name':'small:latest','size':123,'digest':'digest'}, {'name':'large-cloud','size':123,'digest':'digest'}, {'name':'remote:latest','size':123,'digest':'digest','remote_host':'example.org'}, {'name':'invalid','size':0,'digest':'x'}]}

class LocalAITests(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.root=self.base/'library';self.root.mkdir()
        (self.root/'guide.txt').write_text('Alternator troubleshooting: inspect the belt first.')
        (self.root/'secret.txt').write_text('Alternator secret never selected.')
        (self.root/'guide.html').write_text('<p>Alternator fuse reference</p><script>Alternator secret script</script>')
        (self.root/'other.pdf').write_bytes(b'%PDF-fixture')
        self.library=Library(self.base/'db.sqlite');self.library.set_root(self.root);self.library.scan()
    def select(self,name):
        row=next(r for r in self.library.resources() if r['relative_path']==name)
        return {'file':name,'revision':row['revision']}
    def body(self,**extra):
        return {'confirm':True,'model':'small:latest','question':'Alternator troubleshooting','files':[self.select('guide.txt')],'handbook':False,**extra}
    def test_handbook_available_without_storage(self):
        self.assertEqual(len(list(ai.handbook())),12)
        s=ai.retrieve(None,'boil water',[],True)
        self.assertIn('Water: clarify and boil',s[0]['title']);self.assertTrue(s[0]['reference'].startswith('https://'))
    def test_selected_sources_only(self):
        s=ai.retrieve(self.library,'Alternator',[self.select('guide.txt'),self.select('guide.html')],False)
        self.assertEqual({r['title'] for r in s},{'guide.txt','guide.html'});self.assertNotIn('secret',str(s))
    def test_bad_file_selections(self):
        for files in ([self.select('other.pdf')],[{'file':'../private','revision':'a'*64}],[self.select('guide.txt')]*2,[self.select('guide.txt')]*5):
            with self.assertRaises((ValueError,OSError)):ai.retrieve(self.library,'Alternator',files,False)
        choice=self.select('guide.txt');(self.root/'guide.txt').write_text('replaced')
        with self.assertRaises(ValueError):ai.retrieve(self.library,'Alternator',[choice],False)
    @mock.patch.object(ai,'ollama',return_value=TAG)
    def test_inventory_filters_cloud(self,call):
        self.assertEqual(ai.models(),[{'name':'small:latest','size_bytes':123}])
        with self.assertRaises(ValueError):ai.ask(self.library,self.body(model='large-cloud'))
    @mock.patch.object(ai,'ollama')
    def test_no_sources_no_generation_and_confirmation(self,call):
        self.assertEqual(ai.ask(self.library,self.body(question='xyzzzx'))['state'],'no_sources')
        with self.assertRaises(ValueError):ai.ask(self.library,self.body(confirm=False))
        call.assert_not_called()
    @mock.patch.object(ai,'ollama')
    def test_source_ids_and_local_payload(self,call):
        call.side_effect=[TAG,{'message':{'content':'Inspect the belt [S1].'}}]
        result=ai.ask(self.library,self.body());self.assertFalse(result['citation_warning'])
        self.assertEqual(result['sources'][0]['title'],'guide.txt')
        path,payload=call.call_args.args;self.assertEqual(path,'/api/chat');self.assertFalse(payload['stream']);self.assertNotIn('secret',str(payload));self.assertEqual(payload['keep_alive'],0)
        call.side_effect=[TAG,{'message':{'content':'Bad reference [S99].'}}]
        self.assertTrue(ai.ask(self.library,self.body())['citation_warning'])
    def test_busy_and_release_after_failure(self):
        ai.LOCK.acquire()
        try:
            with self.assertRaises(ValueError):ai.ask(self.library,self.body())
        finally:ai.LOCK.release()
        with mock.patch.object(ai,'ollama',side_effect=OSError):
            with self.assertRaises(OSError):ai.ask(self.library,self.body())
        self.assertFalse(ai.LOCK.locked())
    @mock.patch.object(ai,'HTTPConnection')
    def test_fixed_loopback_no_redirect(self,conn):
        client=conn.return_value;client.getresponse.return_value.status=302
        with self.assertRaises(OSError):ai.ollama('/api/tags')
        conn.assert_called_once_with('127.0.0.1',11434,timeout=3);client.close.assert_called_once()
        with self.assertRaises(ValueError):ai.ollama('https://evil.example')
    def test_http_endpoints(self):
        server=create_server(Repository(self.base/'openrf.sqlite3'),port=0, require_auth=False)
        worker=Thread(target=server.serve_forever,daemon=True);worker.start()
        def req(path,body=None,headers=None):
            conn=HTTPConnection('127.0.0.1',server.server_port,timeout=10)
            try:
                conn.request('GET' if body is None else 'POST',path,body=None if body is None else json.dumps(body),headers={'Content-Type':'application/json',**(headers or {})})
                r=conn.getresponse();return r.status,r.read()
            finally:conn.close()
        prefix='/api/emergency/survival-library/ai'
        try:
            self.assertEqual(req(prefix+'/ask',{})[0],400)
            self.assertEqual(req(prefix+'/ask',{}, {'Origin':'https://evil.example'})[0],403)
            self.assertEqual(req(prefix+'/status',headers={'Sec-Fetch-Site':'cross-site'})[0],403)
            with mock.patch.object(ai,'status',return_value={'ollama':'unavailable'}):self.assertEqual(req(prefix+'/status')[0],200)
            self.assertEqual(req('/static/survival-ai.js')[0],200)
        finally:server.shutdown();server.server_close();worker.join(3)
