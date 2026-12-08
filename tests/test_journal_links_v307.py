"""Historical journal links: real local records, revision checks and HTTP boundary."""
import json
import unittest
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from openrf import field_journal as j, journal_links as links
from openrf.breadcrumbs import BreadcrumbStore
from openrf.weather import WeatherStore
from openrf.storage import Repository
from openrf.server import create_server
from openrf.request_errors import RequestValidationError


def note():
    return {'title':'Fixture','note':'Local history','category':'General','tags':[]}


class LinkTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'db.sqlite3';self.repo=Repository(self.path)
        self.saved=j.create(self.repo,note())
        self.weather=WeatherStore(self.path);self.trips=BreadcrumbStore(self.path)
        station=self.weather.create_station({'name':'Local <station>'})
        self.weather.add_manual({'station_id':station['id'],'measurements':{'temperature_c':21.5}})
        self.session=self.repo.begin_session('Survey fixture')
        self.obs=self.repo.add_observation({'label':'Manual RF note','source':'MANUAL','frequency_mhz':146.52,'session_id':self.session['id']})
        self.trip=self.trips.start('Recorded walk')
        with self.repo._connect() as db:
            db.execute('''INSERT INTO survey_captures(sensor_id,interface,retrieved_at_utc,saved_at_utc,freshness,result_count,saved_count,session_id)
                          VALUES(?,?,?,?,?,?,?,?)''',('fixture','wlan0','2026-01-01T00:00:00Z','2026-01-01T00:00:01Z','FRESH',0,0,self.session['id']))

    def payload(self, kind, revision=1, entry=None):
        record=links.candidates(self.repo,kind)['records'][0]
        return {'id':(entry or self.saved)['id'],'revision':revision,'kind':kind,'source_id':record['snapshot']['id'],'fingerprint':record['fingerprint']}

    def test_all_kinds_migration_provenance_restart_and_cascade(self):
        with self.repo._connect() as db:db.execute('DROP TABLE field_journal_links')
        self.repo=Repository(self.path)
        self.assertEqual(j.list_entries(self.repo)['entries'],[self.saved])
        for revision,kind in enumerate(links.SOURCES,1):
            status,result=links.add(self.repo,self.payload(kind,revision))
            self.assertEqual(status,201);self.assertEqual(result['revision'],revision+1)
        self.repo=Repository(self.path)
        result=links.list_links(self.repo,self.saved['id'])[1]
        self.assertEqual(result['revision'],6)
        by_kind={r['kind']:r for r in result['links']}
        self.assertEqual(set(by_kind),set(links.SOURCES))
        self.assertEqual(by_kind['weather']['snapshot']['temperature_c'],21.5)
        self.assertEqual(by_kind['weather']['snapshot']['source_kind'],'MANUAL')
        self.assertEqual(by_kind['observation']['snapshot']['frequency_mhz'],146.52)
        self.assertEqual(by_kind['observation']['snapshot']['source'],'MANUAL')
        self.assertEqual(by_kind['survey']['snapshot']['result_count'],0)
        self.assertEqual(by_kind['trip']['snapshot']['point_count'],0)
        self.assertTrue(all(r['source_state']=='matches' for r in result['links']))
        self.repo.delete_observation(self.obs['id']);self.trips.stop(self.trip['id'])
        result=links.list_links(self.repo,self.saved['id'])[1]
        by_kind={r['kind']:r for r in result['links']}
        self.assertEqual(by_kind['observation']['source_state'],'missing')
        self.assertEqual(by_kind['observation']['snapshot']['frequency_mhz'],146.52)
        self.assertEqual(by_kind['trip']['source_state'],'changed')
        self.assertEqual(by_kind['trip']['snapshot']['state'],'RECORDING')
        self.assertEqual(j.change(self.repo,{'id':self.saved['id'],'revision':6},delete=True)[0],200)
        with self.repo._connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM field_journal_links').fetchone()[0],0)
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(),[])
        self.assertEqual(len(self.weather.stations()),1)

    def test_revision_scope_duplicate_change_and_limits(self):
        payload=self.payload('observation')
        invalid={**payload,'fingerprint':'0'*64}
        self.assertEqual(links.add(self.repo,invalid)[0],409)
        with self.assertRaises(RequestValidationError):links.add(self.repo,{**payload,'snapshot':{}})
        with self.assertRaises(RequestValidationError):links.add(self.repo,{**payload,'kind':'sqlite_master'})
        code,result=links.add(self.repo,payload);self.assertEqual(code,201)
        self.assertEqual(links.add(self.repo,payload)[0],409)
        self.assertEqual(links.add(self.repo,{**payload,'revision':2})[0],409)
        other=j.create(self.repo,note())
        self.assertEqual(links.remove(self.repo,{'id':other['id'],'revision':1,'link_id':result['link_id']})[0],404)
        with patch.object(links,'MAX_PER_ENTRY',1):
            with self.assertRaises(RequestValidationError):links.add(self.repo,self.payload('weather',2))
        with patch.object(links,'MAX_TOTAL',1):
            with self.assertRaises(RequestValidationError):links.add(self.repo,self.payload('weather',1,other))
        self.assertEqual(links.remove(self.repo,{'id':self.saved['id'],'revision':2,'link_id':result['link_id']})[0],200)
        self.assertIsNotNone(self.repo.get_observation(self.obs['id']))
        before=self.payload('trip',3);self.trips.stop(self.trip['id'])
        self.assertEqual(links.add(self.repo,before)[0],409)

    def test_candidate_paging_and_source_reuse(self):
        for i in range(35):self.repo.add_observation({'label':f'Fixture {i}'})
        first=links.candidates(self.repo,'observation');second=links.candidates(self.repo,'observation',first['next_before'])
        self.assertEqual(len(first['records']),30);self.assertEqual(len(second['records']),6)
        self.assertIsNone(second['next_before'])
        self.assertFalse({x['snapshot']['id'] for x in first['records']} & {x['snapshot']['id'] for x in second['records']})
        payload=self.payload('observation');self.assertEqual(links.add(self.repo,payload)[0],201)
        self.repo.delete_observation(payload['source_id'])
        new=self.repo.add_observation({'label':'Replacement with reused ID'})
        self.assertEqual(new['id'],payload['source_id'])
        self.assertEqual(links.list_links(self.repo,self.saved['id'])[1]['links'][0]['source_state'],'changed')

    def test_real_http_authentication_and_validation(self):
        server=create_server(self.repo,port=0)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        self.addCleanup(server.server_close);self.addCleanup(thread.join,5);self.addCleanup(server.shutdown)
        def call(method,path,body=None,auth=True,origin=None):
            conn=HTTPConnection('127.0.0.1',server.server_port,timeout=8)
            try:
                headers={'Content-Type':'application/json'}
                if auth:headers['Authorization']='Bearer '+server.admin_token
                if origin:headers['Origin']=origin
                conn.request(method,path,None if body is None else json.dumps(body),headers)
                response=conn.getresponse();raw=response.read();return response.status,json.loads(raw) if 'application/json' in response.getheader('Content-Type','') else raw,response.getheader('Cache-Control')
            finally:conn.close()
        base='/api/journal/links';candidate=base+'/candidates?kind=weather';query=base+'?id='+str(self.saved['id'])
        for method,path,body in [('GET',candidate,None),('GET',query,None),('POST',base,self.payload('weather')),('POST',base+'/remove',{})]:
            self.assertEqual(call(method,path,body,auth=False)[0],401)
            self.assertEqual(call(method,path,body,origin='https://hostile.example')[0],403)
        for bad in ('?kind=weather&kind=trip','?kind=bad','?kind=weather&before=-1','?kind=weather&extra=1'):
            self.assertEqual(call('GET',base+'/candidates'+bad)[0],400)
        self.assertEqual(call('GET',candidate)[2],'no-store')
        code,result,_=call('POST',base,self.payload('weather'));self.assertEqual(code,201)
        self.assertEqual(call('GET',query)[1]['links'][0]['kind'],'weather')
        self.assertEqual(call('POST',base+'/remove',{'id':self.saved['id'],'revision':2,'link_id':result['link_id']})[0],200)


if __name__=='__main__':unittest.main()
