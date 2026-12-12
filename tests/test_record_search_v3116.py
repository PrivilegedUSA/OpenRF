from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from openrf import record_search, field_journal
from openrf.storage import Repository
from openrf.request_errors import RequestValidationError
import test_field_journal_v303 as fixture
from test_field_journal_v303 import payload


class RecordSearchTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Repository(Path(tmp.name) / 'db.sqlite3')
        self.note = field_journal.create(self.repo, payload(title='Café <b>ridge</b>', note='secret-notes', tags=['secret-tag']))
        self.session = self.repo.begin_session('Ridge survey', site_label='secret-site')
        self.obs = self.repo.add_observation({'kind':'MANUAL','source':'MANUAL','label':'Ridge marker','identifier':'secret-id','notes':'secret-observation','latitude':1.234,'longitude':2.345})

    def search(self, query, scope='all'):
        return record_search.search(self.repo, {'query':query,'scope':scope})

    def test_scope_metadata_provenance_and_no_index(self):
        matches = self.search('ridge')['results']
        self.assertEqual({r['page'] for r in matches}, {'field-journal','sessions','discoveries'})
        self.assertEqual(self.search('CAFÉ','journal')['results'][0]['title'], 'Café <b>ridge</b>')
        self.assertEqual(self.search('ridge manual','observations')['results'][0]['detail'],'MANUAL · MANUAL')
        self.assertEqual(self.search('ridge','journal')['results'][0]['id'],self.note['id'])
        for query in ('secret','1.234','%_',"' OR 1=1 --"):
            self.assertEqual(self.search(query)['results'],[])
        self.assertEqual(set(matches[0]),{'scope','page','id','title','detail','timestamp'})
        self.repo.delete_observation(self.obs['id'])
        self.assertFalse(self.search('ridge','observations')['results'])
        self.repo.load_demo()
        self.assertTrue(all('DEMO' in r['detail'] for r in self.search('DEMO','observations')['results']))

    def test_bounds_and_validation(self):
        with patch.object(record_search,'SCAN_LIMIT',2), patch.object(record_search,'RESULT_LIMIT',1):
            for i in range(4):
                field_journal.create(self.repo,payload(title=f'Ridge {i}'))
            response=self.search('ridge','journal')
            self.assertEqual(response['limited_scopes'],['journal'])
            self.assertTrue(response['more_matches'])
            self.assertEqual(len(response['results']),1)
        for body in ({}, {'query':'a','scope':'all'}, {'query':'ab','scope':[]}, {'query':'ab','scope':'vault'}, {'query':'x'*121,'scope':'all'}, {'query':'\ud800','scope':'all'}, {'query':'ab','scope':'all','extra':1}):
            with self.assertRaises(RequestValidationError):record_search.search(self.repo,body)


class RecordSearchHTTPTests(unittest.TestCase):
    setUp = fixture.JournalHTTPTests.setUp
    call = fixture.JournalHTTPTests.call

    def test_auth_origin_cache_and_strict_request(self):
        path='/api/device/record-search'; body={'query':'ridge','scope':'all'}
        self.assertEqual(self.call('POST',path,body,auth=False)[0],401)
        self.assertEqual(self.call('POST',path,body,headers={'Origin':'https://hostile.example'})[0],403)
        self.call('POST','/api/journal/entries',payload(title='Ridge log'))
        status,cache,data=self.call('POST',path,body)
        self.assertEqual((status,cache),(200,'no-store'))
        self.assertEqual(data['results'][0]['title'],'Ridge log')
        self.assertEqual(self.call('POST',path+'?q=private',body)[0],400)
        self.assertEqual(self.call('POST',path,[])[0],400)
        self.assertEqual(self.call('POST',path,{'query':'x'*5000,'scope':'all'})[0],400)
