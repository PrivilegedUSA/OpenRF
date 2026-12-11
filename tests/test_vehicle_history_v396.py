import http.client
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository
from openrf.vehicle_diagnostics import history, usb
from test_vehicle_scan_v394 import FakeAdapter


class VehicleHistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'db'
        self.repo = Repository(self.path)
        self.result = usb.scan_session(FakeAdapter(overrides={'03':'4300>', '07':'NO DATA>', '0A':'NO DATA>'}).exchange, protocol=6, kind='codes')

    def test_persistence_and_deletion(self):
        first = history.save(self.repo, self.result)
        second = history.save(self.repo, self.result)
        repo = Repository(self.path)
        self.assertEqual([r['id'] for r in history.listing(repo)['records']], [second, first])
        report = history.operate(repo, dict(action='read', id=first, confirm=True))
        self.assertTrue(report['historical'])
        self.assertFalse(report['vehicle_identity_verified'])
        self.assertEqual(report['result'], json.loads(json.dumps(self.result)))
        self.assertEqual(report['result']['captures'][0]['outcome'], 'valid')
        self.assertEqual(history.operate(repo, dict(action='delete', id=first, confirm=True)), {'deleted':first})
        with self.assertRaises(RequestValidationError): history.operate(repo, dict(action='read', id=first, confirm=True))
        self.assertGreater(history.save(repo, self.result), second)

    def test_limits_and_validation(self):
        for bad in (dict(action='read',id=True,confirm=True),dict(action='delete',id=1,confirm=1),dict(action='import',id=1,confirm=True),dict(action='read',id=1,confirm=True,payload={})):
            with self.assertRaises(RequestValidationError): history.operate(self.repo,bad)
        with self.assertRaises(RequestValidationError): history.save(self.repo, dict(self.result, source='DEMO'))
        with self.assertRaises(RequestValidationError): history.save(self.repo, dict(self.result, extra='x'*history.MAX_BYTES))
        with patch.object(history,'LIMIT',2):
            history.save(self.repo,self.result);history.save(self.repo,self.result)
            with self.assertRaises(RequestValidationError): history.save(self.repo,self.result)
            self.assertEqual(len(history.listing(self.repo)['records']),2)

    def test_http_opt_in_and_read_only_history(self):
        server=create_server(self.repo,port=0,require_auth=True)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        path='/api/hardware/vehicle-history'; scan='/api/hardware/vehicle-usb/scan'
        body=dict(confirm=True,port='ttyUSB0',baud=38400,protocol=6,scan='codes')
        def req(method,url,data=None,auth=True,cross=False):
            c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            h={'Content-Type':'application/json'}
            if auth:h['Authorization']='Bearer '+server.admin_token
            if cross:h['Sec-Fetch-Site']='cross-site'
            try:
                c.request(method,url,json.dumps(data) if data is not None else None,h)
                r=c.getresponse();raw=r.read();return r.status,json.loads(raw) if r.status==200 else None
            finally:c.close()
        try:
            with patch('openrf.hardware.enumerate_serial_ports',return_value=['ttyUSB0']),patch.object(usb,'query_usb_port',return_value=self.result) as query:
                self.assertEqual(req('GET',path,auth=False)[0],401)
                self.assertEqual(req('GET',path+'?x=1')[0],400)
                self.assertEqual(req('POST',scan,dict(body,record=1))[0],400)
                self.assertEqual(req('POST',scan,dict(body,record=True),cross=True)[0],403)
                self.assertFalse(query.called)
                self.assertNotIn('recording',req('POST',scan,body)[1])
                self.assertEqual(req('GET',path)[1]['records'],[])
                d=req('POST',scan,dict(body,record=True))[1];ident=d['recording']['id']
                self.assertTrue(d['recording']['saved'])
                self.assertEqual(len(req('GET',path)[1]['records']),1)
                read=dict(action='read',id=ident,confirm=True)
                self.assertEqual(req('POST',path,read,auth=False)[0],401)
                self.assertEqual(req('POST',path,read,cross=True)[0],403)
                self.assertEqual(req('POST',path,read)[1]['result'],json.loads(json.dumps(self.result)))
                self.assertEqual(query.call_count,2)
                with patch.object(history,'save',side_effect=sqlite3.OperationalError('locked')):
                    d=req('POST',scan,dict(body,record=True))[1]
                    self.assertFalse(d['recording']['saved']);self.assertIn('captures',d)
                self.assertEqual(query.call_count,3)
                self.assertEqual(req('POST',path,dict(read,action='delete'))[0],200)
                self.assertEqual(req('POST',path,read)[0],400)
                self.assertEqual(query.call_count,3)
        finally:server.shutdown();server.server_close();worker.join(5)
