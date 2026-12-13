from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
from openrf import tide_tables as t
from openrf.storage import Repository

STATION='9414290'
META={'stations':[{'id':STATION,'name':'Synthetic station','state':'CA','lat':37.8,'lng':-122.4}]}
HILO={'predictions':[{'t':'2027-01-01 03:00','v':'0.5','type':'L'},{'t':'2027-01-01 09:00','v':'2.1','type':'H'},{'t':'2027-12-31 22:00','v':'1.2','type':'H'}]}
BODY={'action':'download','confirmed':True,'station':STATION,'year':2027,'hourly':False}

class TideTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'test.db';self.repo=Repository(self.path)
    def download(self):
        with patch.object(t,'fetch',side_effect=[META,HILO]) as fetch:
            result=t.change(self.repo,BODY)
            self.assertIn('/mdapi/prod/webapi/stations/9414290.json',fetch.call_args_list[0].args[0])
            url=fetch.call_args_list[1].args[0]
            for part in ('product=predictions','datum=MLLW','time_zone=gmt','units=metric','interval=hilo','begin_date=20270101','end_date=20271231'):
                self.assertIn(part,url)
        return result
    def test_download_and_offline_restart(self):
        result=self.download();self.assertEqual(result['packs'][0]['event_count'],3)
        with patch.object(t,'fetch',side_effect=AssertionError('offline read made request')):
            repo=Repository(self.path);day=t.day(repo,STATION,2027,'2027-01-01')
            self.assertEqual(len(day['events']),2);self.assertEqual(day['hourly'],[])
            self.assertEqual(t.day(repo,STATION,2027,'2027-01-02')['events'],[])
            self.assertEqual(day['pack']['datum'],'MLLW')
    def test_failed_refresh_preserves_pack_and_favorite(self):
        self.download();t.change(self.repo,{'action':'favorite','confirmed':True,'station':STATION,'year':2027,'favorite':True})
        before=t.listing(self.repo)
        with patch.object(t,'fetch',side_effect=[META,HILO,t.Invalid('hourly unsupported')]):
            with self.assertRaises(t.Invalid):t.change(self.repo,{**BODY,'hourly':True})
        self.assertEqual(before,t.listing(self.repo));self.download();self.assertTrue(t.listing(self.repo)[0]['favorite'])
    def test_delete_and_invalid_confirmation(self):
        self.download()
        with self.assertRaises(t.Invalid):t.change(self.repo,{**BODY,'confirmed':False})
        t.change(self.repo,{'action':'delete','confirmed':True,'station':STATION,'year':2027});self.assertEqual(t.listing(self.repo),[])
    def test_reject_bad_inputs_without_network(self):
        with patch.object(t,'fetch') as fetch:
            for body in ({**BODY,'station':'../../x'},{**BODY,'year':True},{**BODY,'hourly':1},{**BODY,'url':'https://example.com'},{**BODY,'confirmed':1}):
                with self.assertRaises(t.Invalid):t.change(self.repo,body)
            fetch.assert_not_called()
        with self.assertRaises(t.Invalid):t.day(self.repo,STATION,2027,'2028-01-01')
    def test_reject_bad_metadata_and_events(self):
        for meta in ({'stations':[]},{'stations':[{**META['stations'][0],'id':'1234567'}]},{'stations':[{**META['stations'][0],'lat':'NaN'}]}):
            with self.assertRaises(t.Invalid):t.metadata(meta,STATION)
        for predictions in ([HILO['predictions'][0]]*2,[{'t':'2028-01-01 00:00','v':'1','type':'H'}],[{'t':'2027-01-01 00:00','v':'NaN','type':'L'}],[{'t':'2027-01-01 00:00','v':'1','type':'X'}]):
            with self.assertRaises(t.Invalid):t.rows({'predictions':predictions},2027)
    def test_hourly_year_and_gap_rejection(self):
        start=datetime(2028,1,1);raw=[{'t':(start+timedelta(hours=i)).strftime('%Y-%m-%d %H:%M'),'v':'1.5'} for i in range(8784)]
        self.assertEqual(len(t.rows({'predictions':raw},2028,True)),8784)
        for bad in (raw[1:],raw[:-1],raw[:20]+raw[21:]):
            with self.assertRaises(t.Invalid):t.rows({'predictions':bad},2028,True)
    def test_pack_cap(self):
        self.download()
        with patch.object(t,'MAX_PACKS',1),patch.object(t,'fetch') as fetch:
            with self.assertRaises(t.Invalid):t.change(self.repo,{**BODY,'year':2028})
            fetch.assert_not_called()
