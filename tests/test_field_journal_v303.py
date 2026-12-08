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


    def test_sort_and_exact_tag_across_pages(self):
        created = [journal.create(self.repo, payload(title=f'Note {i:02d}', tags=['Café'] if i % 2 else ['Caféteria'])) for i in reversed(range(25))]
        self.assertEqual(journal.list_entries(self.repo)['entries'][0]['id'], created[-1]['id'])
        self.assertEqual(journal.list_entries(self.repo, sort='oldest')['entries'][0]['id'], created[0]['id'])
        for sort, expected in [('title_asc', sorted(created, key=lambda e:e['title'].casefold())), ('title_desc', sorted(created, key=lambda e:e['title'].casefold(), reverse=True))]:
            actual = journal.list_entries(self.repo, sort=sort)['entries'] + journal.list_entries(self.repo, sort=sort, page=2)['entries']
            self.assertEqual(actual, expected)
        first = created[0]
        with self.repo._connect() as db:
            db.execute("UPDATE field_journal SET updated_at_utc='2099-01-01T00:00:00+00:00' WHERE id=?", (first['id'],))
        self.assertEqual(journal.list_entries(self.repo, sort='updated')['entries'][0]['id'], first['id'])
        result = journal.list_entries(self.repo, query='Note', category='Radio', tag='CAFÉ', sort='title_asc')['entries']
        self.assertEqual([e['title'] for e in result], [f'Note {i:02d}' for i in range(1,25,2)])
        self.assertEqual(journal.list_entries(self.repo, tag='Caf')['entries'], [])
        for bad in ('', 'id DESC; DROP TABLE field_journal', None):
            with self.assertRaises(RequestValidationError):journal.list_entries(self.repo, sort=bad)
        with self.assertRaises(RequestValidationError):journal.list_entries(self.repo, tag='a'*33)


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
        self.assertEqual(self.call('GET',base+'?tag=CAF%C3%89&sort=title_asc')[2]['entries'],[saved])
        self.assertEqual(self.call('GET',base+'?tag=CAF')[2]['entries'],[])
        self.assertEqual(self.call('POST',base+'/update',{'id':ident,'revision':1,**payload(title='Changed')})[0],200)
        self.assertEqual(self.call('POST',base+'/delete',{'id':ident,'revision':1})[0],409)
        self.assertEqual(self.call('POST',base+'/delete',{'id':ident,'revision':2})[0],200)
        self.assertEqual(self.call('GET',base)[2]['entries'],[])
        for q in ('?page=0','?page=501','?page=1&page=2','?unexpected=1','?sort=invalid','?sort=newest&sort=oldest','?tag='+'a'*33):
            self.assertEqual(self.call('GET',base+q)[0],400)
        self.assertEqual(self.call('POST',base,[])[0],400)
        self.assertEqual(self.call('POST',base,payload(note='😀'*8000))[0],201)
        self.assertEqual(self.call('POST',base,payload(note='x'*140000))[0],400)
        self.assertIn(b'page-field-journal',self.call('GET','/')[2])
        self.assertEqual(self.call('GET','/static/field-journal.js')[0],200)


class JournalLocationTests(unittest.TestCase):
    setUp = JournalStorageTests.setUp
    def test_location_migration_and_manual_update(self):
        with self.repo._connect() as db:
            db.execute('ALTER TABLE field_journal DROP COLUMN location')
            db.execute("INSERT INTO field_journal(title,note,category,tags,created_at_utc,updated_at_utc,revision) VALUES('old','old note','General','[]','2026-01-01T00:00:00+00:00','2026-01-01T00:00:00+00:00',3)")
        self.repo = Repository(self.path)
        old = journal.list_entries(self.repo)['entries'][0]
        self.assertEqual(old['title'], 'old')
        self.assertEqual(old['revision'], 3)
        self.assertIsNone(old['location'])
        manual = {'source':'manual','latitude':0,'longitude':-180}
        code, result = journal.change(self.repo, {'id':old['id'],'revision':3,**payload(location=manual)})
        self.assertEqual(code, 200)
        location = result['entry']['location']
        self.assertEqual(location['latitude'], 0)
        self.assertEqual(location['longitude'], -180)
        self.assertEqual(location['source'], 'manual')
        for key in ('accuracy_m','source_device','fix_at_utc','fix_age_s'):
            self.assertIsNone(location[key])
        self.assertTrue(location['captured_at_utc'].endswith('+00:00'))
        self.repo = Repository(self.path)
        self.assertEqual(journal.list_entries(self.repo)['entries'][0]['location'], location)
        code, result = journal.change(self.repo, {'id':old['id'],'revision':4,**payload(title='text only')})
        self.assertEqual(code, 200)
        self.assertEqual(result['entry']['location'], location)
        self.assertEqual(journal.change(self.repo, {'id':old['id'],'revision':4,**payload(location=None)})[0],409)
        code, result = journal.change(self.repo, {'id':old['id'],'revision':5,**payload(location=None)})
        self.assertEqual(code, 200)
        self.assertIsNone(result['entry']['location'])

    def test_bad_manual_and_forged_gps_values(self):
        for bad in (True, [], {}, {'source':'manual','latitude':1},
                    {'source':'manual','latitude':91,'longitude':0},
                    {'source':'manual','latitude':0,'longitude':181},
                    {'source':'manual','latitude':True,'longitude':0},
                    {'source':'manual','latitude':'1','longitude':0},
                    {'source':'manual','latitude':float('nan'),'longitude':0},
                    {'source':'manual','latitude':0,'longitude':float('inf')},
                    {'source':'manual','latitude':0,'longitude':0,'accuracy_m':1},
                    {'source':'gpsd','latitude':0,'longitude':0,'accuracy_m':1},
                    {'source':'gpsd','token':'!!!!.deadbeef'},
                    {'source':'gpsd','token':'é'}, {'source':'gpsd','token':'a'*4097}):
            with self.subTest(bad=bad), self.assertRaises(RequestValidationError):
                journal.create(self.repo, payload(location=bad), capture_key=b'fixture')
        self.assertEqual(journal.list_entries(self.repo)['entries'],[])

    def test_capture_freshness_proof_and_historical_retention(self):
        from datetime import datetime, timezone, timedelta
        import base64
        now = datetime(2026,1,1,tzinfo=timezone.utc)
        report = {'status':'fix','source':'gpsd','latitude':0.0,'longitude':-120.0,
                  'accuracy_m':12.5,'source_device':'ttyUSB0','utc_timestamp':now.isoformat()}
        key = b'fixture-key'
        for delta in (-16,4):
            self.assertIsNone(journal.gps_capture({**report,'utc_timestamp':(now+timedelta(seconds=delta)).isoformat()}, key, now=now))
        for changes in ({'status':'no_accuracy'},{'accuracy_m':None},{'latitude':False},
                        {'source_device':''},{'utc_timestamp':'2026-01-01T00:00:00'},{'source':'other'}):
            self.assertIsNone(journal.gps_capture({**report,**changes}, key, now=now))
        capture = journal.gps_capture(report,key,now=now)
        token = capture['token']
        request = {'source':'gpsd','token':token}
        raw, proof = token.split('.')
        modified = json.loads(base64.urlsafe_b64decode(raw))
        modified['latitude'] = 50
        forged = base64.urlsafe_b64encode(json.dumps(modified).encode()).decode()+'.'+proof
        for wrong, bad_key in (({'source':'gpsd','token':forged},key),(request,b'rotated-key')):
            with self.assertRaises(RequestValidationError):journal.create(self.repo,payload(location=wrong),capture_key=bad_key)
        saved = journal.create(self.repo,payload(location=request),capture_key=key)
        self.assertEqual(saved['location'],capture['snapshot'])
        self.assertNotIn('token',saved['location'])
        self.assertEqual(saved['location']['fix_age_s'],0)
        self.repo = Repository(self.path)
        self.assertEqual(journal.list_entries(self.repo)['entries'][0],saved)
        code,result = journal.change(self.repo,{'id':saved['id'],'revision':1,**payload(title='Later edit')},capture_key=b'rotated-key')
        self.assertEqual(code,200)
        self.assertEqual(result['entry']['location'],capture['snapshot'])


class JournalLocationHTTPTests(unittest.TestCase):
    setUp = JournalHTTPTests.setUp
    call = JournalHTTPTests.call
    def test_consent_and_location_api(self):
        from datetime import datetime, timezone, timedelta
        from unittest.mock import patch
        path = '/api/navigation/gnss'
        base = '/api/journal/entries'
        consent = {'X-OpenRF-GNSS-Consent':'field-journal'}
        report = {'status':'fix','source':'gpsd','latitude':38.0,'longitude':-120.0,'accuracy_m':8.5,
                  'source_device':'fixture','utc_timestamp':datetime.now(timezone.utc).isoformat()}
        with patch('openrf.gnss.read_local_gpsd',return_value=report) as read:
            self.assertEqual(self.call('GET',base)[2]['entries'],[])
            self.assertEqual(self.call('GET',path)[0],403)
            self.assertEqual(self.call('GET',path,auth=False,headers=consent)[0],401)
            self.assertEqual(self.call('GET',path,headers={**consent,'Origin':'https://hostile.example'})[0],403)
            self.assertEqual(self.call('GET',path+'?q=1',headers=consent)[0],400)
            read.assert_not_called()
            other = self.call('GET',path,headers={'X-OpenRF-GNSS-Consent':'field-toolkit'})[2]
            self.assertNotIn('journal_capture',other)
            code,cache,result = self.call('GET',path,headers=consent)
            self.assertEqual(code,200);self.assertEqual(cache,'no-store')
            captured = result['journal_capture']
            self.assertEqual(captured['snapshot']['latitude'],38)
            self.assertEqual(self.call('GET',base)[2]['entries'],[])
            loc = {'source':'gpsd','token':captured['token']}
            code,_,result = self.call('POST',base,payload(location=loc))
            self.assertEqual(code,201)
            saved = result['entry']
            self.assertEqual(saved['location'],captured['snapshot'])
            self.assertNotIn('token',json.dumps(saved))
            self.assertEqual(self.call('GET',base)[2]['entries'],[saved])
            self.assertEqual(self.call('POST',base+'/update',{'id':saved['id'],'revision':1,**payload(location=None)})[0],200)
            self.assertIsNone(self.call('GET',base)[2]['entries'][0]['location'])
            read.assert_called();self.assertEqual(read.call_count,2)
        with patch('openrf.gnss.read_local_gpsd',return_value={**report,'utc_timestamp':(datetime.now(timezone.utc)-timedelta(seconds=30)).isoformat()}):
            self.assertIsNone(self.call('GET',path,headers=consent)[2]['journal_capture'])
