import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from openrf import network_history as history
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


class NetworkHistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'local.sqlite3'
        self.repo = Repository(self.path)

    def test_persistence_filters_retention_and_limit(self):
        self.assertEqual(history.listing(self.repo)['total'], 0)
        self.assertTrue(history.save(self.repo, 'ping', {'target':'192.0.2.1','packet_loss_percent':25})['history_saved'])
        history.save(self.repo, 'scan', {'channels':[{'frequency_mhz':2412,'access_points':2}]})
        self.repo = Repository(self.path)
        result=history.listing(self.repo,sort='oldest')
        self.assertEqual([r['kind'] for r in result['records']], ['ping','scan'])
        self.assertEqual(history.listing(self.repo,'ping','192.0.2.1')['matched'],1)
        self.assertEqual(history.listing(self.repo,q="%' OR 1=1 --")['matched'],0)
        with self.repo._connect() as db:
            db.execute("UPDATE network_history SET saved_at_utc='2000-01-01T00:00:00+00:00' WHERE kind='ping'")
        with self.assertRaises(RequestValidationError):history.remove(self.repo,{'all':True})
        self.assertEqual(history.remove(self.repo,{'older_than_days':7,'confirmed':True})['deleted'],1)
        with patch.object(history,'LIMIT',1):
            self.assertEqual(history.save(self.repo,'dns',{})['history_status'],'capacity_reached')
        self.assertEqual(history.listing(self.repo)['total'],1)
        self.assertEqual(history.save(self.repo,'dns',{'x':'a'*(history.MAX_BYTES+1)})['history_status'],'snapshot_too_large')
        self.assertEqual(history.remove(self.repo,{'id':result['records'][1]['id'],'confirmed':True})['deleted'],1)
        self.assertEqual(history.listing(self.repo)['total'],0)
        for i in range(21):history.save(self.repo,'dns',{'target':str(i)})
        self.assertEqual(len(history.listing(self.repo)['records']),20)
        self.assertEqual(len(history.listing(self.repo,page=2)['records']),1)
        self.assertEqual(history.remove(self.repo,{'all':True,'confirmed':True})['deleted'],21)

    def test_storage_failure_does_not_erase_measurement(self):
        import sqlite3
        report={'status':'reply_observed','packet_loss_percent':0}
        with patch.object(self.repo,'_connect',side_effect=sqlite3.OperationalError('private')):
            result=history.save(self.repo,'ping',report)
        self.assertEqual(result,{**report,'history_saved':False,'history_status':'storage_unavailable'})
        self.assertEqual(history.listing(self.repo)['total'],0)

    def test_http_opt_in_auth_and_no_arbitrary_payload(self):
        server=create_server(self.repo,port=0)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        auth={'Authorization':'Bearer '+server.admin_token}
        def call(method,path,body=None,headers=auth):
            conn=HTTPConnection('127.0.0.1',server.server_port,timeout=8)
            try:
                conn.request(method,path,json.dumps(body) if body is not None else None,{'Content-Type':'application/json',**headers})
                r=conn.getresponse();raw=r.read();return r.status,json.loads(raw) if r.getheader('Content-Type','').startswith('application/json') else {},r.getheader('Cache-Control')
            finally:conn.close()
        try:
            path='/api/network/diagnostic';body={'kind':'ping','target':'127.0.0.1','authorized':True}
            with patch('openrf.network_diagnostics._ping',return_value={'status':'reply_observed','packet_loss_percent':0}) as probe:
                self.assertEqual(call('POST',path,{**body,'save_history':True},{} )[0],401)
                self.assertEqual(call('POST',path,{**body,'save_history':True},{**auth,'Origin':'https://evil.example'})[0],403)
                self.assertEqual(call('POST',path,{**body,'save_history':1})[0],400)
                self.assertEqual(call('POST',path,{**body,'authorized':False,'save_history':True})[0],400)
                self.assertEqual(call('POST',path,{**body,'report':{},'save_history':True})[0],400)
                probe.assert_not_called()
                self.assertFalse(call('POST',path,body)[1]['history_saved'])
                self.assertTrue(call('POST',path,{**body,'save_history':True})[1]['history_saved'])
            with patch('openrf.network_inventory.snapshot',return_value={'kind':'PASSIVE_NETWORK_SNAPSHOT'}) as inventory:
                self.assertEqual(call('POST','/api/network/inventory',{'save_history':False})[0],400)
                inventory.assert_not_called()
                call('GET','/api/network/inventory')
                self.assertEqual(history.listing(self.repo)['total'],1)
                self.assertTrue(call('POST','/api/network/inventory',{'save_history':True})[1]['history_saved'])
            with patch('openrf.wireless_channels.report',return_value={'status':'reported','channels':[]}) as measure:
                self.assertTrue(call('POST','/api/network/wireless-channels',{'mode':'scan','authorized':True,'save_history':True})[1]['history_saved'])
                self.assertEqual(call('POST','/api/network/wireless-channels',{'mode':'scan','authorized':True,'save_history':True})[0],429)
                measure.assert_called_once()
            self.assertEqual(call('GET','/api/network/history',headers={})[0],401)
            self.assertEqual(call('GET','/api/network/history?page=1&page=2')[0],400)
            code,data,cache=call('GET','/api/network/history?sort=oldest')
            self.assertEqual((code,cache),(200,'no-store'));self.assertEqual(data['total'],3)
            self.assertEqual(call('POST','/api/network/history/remove',{'all':True})[0],400)
            self.assertEqual(call('POST','/api/network/history/remove',{'all':True,'confirmed':True})[1]['deleted'],3)
        finally:
            server.shutdown();server.server_close();thread.join(5)
