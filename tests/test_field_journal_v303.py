from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from openrf import field_journal as journal
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


def payload(**changes):
    return {'title':'Field note', 'note':'Literal <script>text</script> and 100%',
            'category':'Radio', 'tags':['Trail','trail','Café'], **changes}


class JournalStorageTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'openrf.sqlite3'
        self.repo = Repository(self.path)

    def test_additive_migration_restart_and_revision(self):
        with self.repo._connect() as db:
            db.execute('DROP TABLE field_journal')
            db.execute("INSERT INTO navigation_destinations(name,latitude,longitude,created_at_utc) VALUES('saved',1,2,'old')")
        self.repo = Repository(self.path)
        saved = journal.create(self.repo, payload())
        self.assertEqual(saved['tags'], ['Trail','Café'])
        self.assertTrue(saved['created_at_utc'].endswith('+00:00'))
        self.assertEqual(saved['revision'],1)
        self.repo = Repository(self.path)
        self.assertEqual(journal.list_entries(self.repo)['entries'],[saved])
        with self.repo._connect() as db:
            self.assertEqual(db.execute('SELECT name FROM navigation_destinations').fetchone()[0],'saved')
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        edit = {'id':saved['id'],'revision':1,**payload(title='Edited')}
        code, result = journal.change(self.repo, edit)
        self.assertEqual(code,200)
        self.assertEqual(result['entry']['revision'],2)
        self.assertEqual(result['entry']['created_at_utc'],saved['created_at_utc'])
        self.assertEqual(journal.change(self.repo, edit)[0],409)
        self.assertEqual(journal.change(self.repo, {'id':saved['id'],'revision':1},delete=True)[0],409)
        self.assertEqual(journal.change(self.repo, {'id':saved['id'],'revision':2},delete=True)[0],200)
        self.assertEqual(journal.change(self.repo, {'id':saved['id'],'revision':2},delete=True)[0],404)
        self.assertGreater(journal.create(self.repo,payload())['id'],saved['id'])

    def test_search_literal_unicode_and_pagination(self):
        for i in range(21):
            journal.create(self.repo,payload(title=f'Note {i}',category='Radio' if i%2 else 'General'))
        self.assertEqual(len(journal.list_entries(self.repo,query='CAFÉ')['entries']),20)
        self.assertEqual(len(journal.list_entries(self.repo,query='100%',page=2)['entries']),1)
        self.assertTrue(journal.list_entries(self.repo)['has_more'])
        self.assertFalse(journal.list_entries(self.repo,page=2)['has_more'])
        self.assertEqual(len(journal.list_entries(self.repo,category='Radio')['entries']),10)
        for query in ('%_','%\' OR 1=1 --','no such text'):
            self.assertEqual(journal.list_entries(self.repo,query=query)['entries'],[])
        for changes in ({'title':''},{'note':'a'*8001},{'category':'invalid'},{'tags':[1]},
                        {'tags':['a,b']},{'tags':['x']*13},{'title':'\ud800'},{'note':'x\0y'},{'latitude':2}):
            with self.assertRaises(RequestValidationError):journal.create(self.repo,payload(**changes))


class JournalHTTPTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.server = create_server(Repository(Path(tmp.name)/'db.sqlite3'),port=0)
        thread = Thread(target=self.server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join,5)
        self.addCleanup(self.server.shutdown)

    def call(self,method,path,body=None,auth=True,headers=None):
        conn=HTTPConnection('127.0.0.1',self.server.server_port,timeout=10)
        try:
            h={'Content-Type':'application/json'}
            if auth:h['Authorization']='Bearer '+self.server.admin_token
            h.update(headers or {})
            conn.request(method,path,None if body is None else json.dumps(body),h)
            res=conn.getresponse()
            raw=res.read()
            return res.status, res.getheader('Cache-Control'), json.loads(raw) if 'application/json' in (res.getheader('Content-Type') or '') else raw
        finally:conn.close()

    def test_private_crud_and_static(self):
        base='/api/journal/entries'
        for method,path,body in [('GET',base,None),('POST',base,payload()),('POST',base+'/update',{}),('POST',base+'/delete',{})]:
            self.assertEqual(self.call(method,path,body,auth=False)[0],401)
            self.assertEqual(self.call(method,path,body,headers={'Origin':'https://hostile.example'})[0],403)
        self.assertEqual(self.call('GET',base)[2]['entries'],[])
        code, cache, result=self.call('POST',base,payload())
        self.assertEqual(code,201); self.assertEqual(cache,'no-store')
        saved=result['entry']; ident=saved['id']
        self.assertEqual(self.call('GET',base+'?q=CAF%C3%89')[2]['entries'],[saved])
        self.assertEqual(self.call('POST',base+'/update',{'id':ident,'revision':1,**payload(title='Changed')})[0],200)
        self.assertEqual(self.call('POST',base+'/delete',{'id':ident,'revision':1})[0],409)
        self.assertEqual(self.call('POST',base+'/delete',{'id':ident,'revision':2})[0],200)
        self.assertEqual(self.call('GET',base)[2]['entries'],[])
        for q in ('?page=0','?page=501','?page=1&page=2','?unexpected=1'):
            self.assertEqual(self.call('GET',base+q)[0],400)
        self.assertEqual(self.call('POST',base,[])[0],400)
        self.assertEqual(self.call('POST',base,payload(note='😀'*8000))[0],201)
        self.assertEqual(self.call('POST',base,payload(note='x'*140000))[0],400)
        self.assertIn(b'page-field-journal',self.call('GET','/')[2])
        self.assertEqual(self.call('GET','/static/field-journal.js')[0],200)
