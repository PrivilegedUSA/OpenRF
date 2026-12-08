"""Journal map projections and explicit export disclosure controls."""
import io
import json
import zipfile
import unittest
from unittest.mock import patch

from openrf import field_journal as journal, journal_export, journal_links
from openrf.request_errors import RequestValidationError
import test_field_journal_v303 as prior
from test_field_journal_v303 import payload
from test_field_journal_media_v306 import PNG, upload


def options(**changes):
    return {'filters':{}, 'include_location':False, 'include_media':False, 'include_links':False, **changes}


class JournalExportTests(unittest.TestCase):
    setUp = prior.JournalStorageTests.setUp

    def fixture(self):
        plain = journal.create(self.repo, payload(title='Plain', category='General'))
        located = journal.create(self.repo, payload(title='Located', location={'source':'manual','latitude':0,'longitude':-180}))
        self.assertEqual(journal.media_add(self.repo, upload(located))[0],201)
        observation = self.repo.add_observation({'label':'Historical RF','source':'MANUAL','latitude':38,'longitude':-120,'frequency_mhz':146.52})
        candidate = journal_links.candidates(self.repo,'observation')['records'][0]
        self.assertEqual(journal_links.add(self.repo, {'id':located['id'],'revision':2,'kind':'observation','source_id':observation['id'],'fingerprint':candidate['fingerprint']})[0],201)
        self.repo.delete_observation(observation['id'])
        return plain, located

    def test_projection_presence_filters_and_bounds(self):
        plain, located = self.fixture()
        points = journal_export.map_points(self.repo)
        self.assertEqual([p['id'] for p in points['points']],[located['id']])
        self.assertNotIn('note',points['points'][0]);self.assertEqual(points['points'][0]['location']['longitude'],-180)
        self.assertEqual(journal_export.get_entry(self.repo,located['id'])['revision'],3)
        self.assertIsNone(journal_export.get_entry(self.repo,999))
        for key in ('located','media','linked'):
            self.assertEqual([e['id'] for e in journal.list_entries(self.repo,**{key:'yes'})['entries']],[located['id']])
            self.assertEqual([e['id'] for e in journal.list_entries(self.repo,**{key:'no'})['entries']],[plain['id']])
            with self.assertRaises(RequestValidationError):journal.list_entries(self.repo,**{key:'invalid'})
        journal.create(self.repo,payload(location={'source':'manual','latitude':1,'longitude':2}))
        with patch.object(journal_export,'MAP_LIMIT',1):
            self.assertTrue(journal_export.map_points(self.repo)['truncated'])
            self.assertEqual(len(journal_export.map_points(self.repo)['points']),1)
        with patch.object(journal_export,'EXPORT_LIMIT',1):
            with self.assertRaises(RequestValidationError):journal_export.export(self.repo,options())

    def test_export_options_original_media_and_deleted_source(self):
        plain, located = self.fixture()
        for choice in (options(), options(include_links=True), options(include_location=True, include_media=True, include_links=True, filters={'located':'yes'})):
            with zipfile.ZipFile(io.BytesIO(journal_export.export(self.repo,choice))) as archive:
                self.assertIsNone(archive.testzip())
                manifest=json.loads(archive.read('journal.json'))
                record=manifest['entries'][0]
                self.assertEqual(record['id'],located['id'])
                self.assertEqual('location' in record,choice['include_location'])
                self.assertEqual('links' in record,choice['include_links'])
                self.assertEqual('attachments' in record,choice['include_media'])
                if choice['include_links']:
                    snapshot=record['links'][0]['snapshot']
                    self.assertEqual(snapshot['frequency_mhz'],146.52)
                    self.assertEqual('latitude' in snapshot,choice['include_location'])
                if choice['include_media']:
                    self.assertEqual(len(manifest['entries']),1)
                    self.assertEqual(archive.read(record['attachments'][0]['path']),PNG)
                    self.assertEqual(len(archive.namelist()),2)
                else:self.assertEqual(archive.namelist(),['journal.json'])
        for body in ({}, options(include_media='yes'), options(filters={'unknown':'x'}), options(filters={'sort':'bad'}), options(filters={'located':True})):
            with self.assertRaises(RequestValidationError):journal_export.export(self.repo,body)


class JournalExportHTTPTests(unittest.TestCase):
    setUp=prior.JournalHTTPTests.setUp
    call=prior.JournalHTTPTests.call

    def test_private_endpoints_and_zip(self):
        for method,path,body in [('GET','/api/journal/map',None),('GET','/api/journal/entry?id=1',None),('POST','/api/journal/export',options())]:
            self.assertEqual(self.call(method,path,body,auth=False)[0],401)
            self.assertEqual(self.call(method,path,body,headers={'Origin':'https://hostile.example'})[0],403)
        code,_,data=self.call('POST','/api/journal/entries',payload(location={'source':'manual','latitude':0,'longitude':0}))
        self.assertEqual(code,201); ident=data['entry']['id']
        self.assertEqual(self.call('GET','/api/journal/map')[2]['points'][0]['id'],ident)
        self.assertEqual(self.call('GET',f'/api/journal/entry?id={ident}')[2],data)
        self.assertEqual(self.call('GET','/api/journal/entry?id=999')[0],404)
        self.assertEqual(self.call('GET','/api/journal/map?unexpected=1')[0],400)
        self.assertEqual(self.call('GET','/api/journal/entries?located=yes')[2]['entries'],[data['entry']])
        code,cache,raw=self.call('POST','/api/journal/export',options())
        self.assertEqual((code,cache),(200,'no-store'))
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            self.assertNotIn('location',json.loads(archive.read('journal.json'))['entries'][0])
        self.assertEqual(self.call('POST','/api/journal/export',{})[0],400)
