import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from openrf import smart_home as wr
from openrf import wireless_remote as shared
from openrf.remote_profiles import change
from openrf.storage import Repository
from openrf.request_errors import RequestValidationError
from openrf.drivers.serial_openrf import SerialSensorError

class SmartHomeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.repo=Repository(Path(tmp.name)/'db')
        p=change(self.repo,dict(action='create',confirm=True,name='Lamp',driver_key='smart_home',notes=''))['profiles'][0]
        self.body=dict(confirm=True,id=p['id'],revision=p['revision'],port='ttyUSB0',operation='on',hardware_id='bridge',device_id='lamp',transport='zigbee')

    def test_boundary(self):
        other=change(self.repo,dict(action='create',confirm=True,name='Other',driver_key='local_wireless_control',notes=''))['profiles'][0]
        self.assertEqual([p['name'] for p in wr.listing(self.repo)['profiles']],['Lamp'])
        with patch('openrf.serial_access.safe_serial_query') as rejected:
            with self.assertRaises(RequestValidationError):wr.operate(self.repo,None,{**self.body,'id':other['id']})
            rejected.assert_not_called()
        with patch('openrf.serial_access.safe_serial_query',return_value={'state':'unknown'}) as q:
            for extra in ({'confirm':False},{'id':True},{'revision':2},{'port':'/dev/ttyUSB0'},{'operation':'toggle'},{'transport':'http'},{'transport':'wifi'},{'hardware_id':'http://foo'},{'device_id':'a/b'},{'url':'http://localhost'}):
                with self.subTest(extra=extra), self.assertRaises(RequestValidationError):wr.operate(self.repo,None,{**self.body,**extra})
            q.assert_not_called()
            self.assertFalse(wr.operate(self.repo,None,self.body)['hardware_verified']);q.assert_called_once()
            change(self.repo,dict(action='update',confirm=True,id=self.body['id'],revision=1,name='Updated',driver_key='smart_home',notes=''))
            with self.assertRaises(RequestValidationError):wr.operate(self.repo,None,self.body)
            q.assert_called_once()

    def test_transport(self):
        def run(operation='on',transport='zigbee',hello_extra=None,result_extra=None,expected_calls=2):
            calls=[]
            target=dict(hardware_id='bridge',device_id='lamp',transport=transport,device_class='consumer_lamp')
            def reply(fd,raw):
                calls.append(raw)
                if len(calls)==1:
                    self.assertEqual(raw,b'OPENRF SMART HOME LAMP HELLO 1\n')
                    return dict(protocol=wr.PROTOCOL,type='hello',capabilities=list(wr.OPERATIONS),**target)|(hello_extra or {})
                req=json.loads(raw);self.assertEqual(req['operation'],operation);self.assertEqual(req['device_id'],'lamp')
                return {**req,'type':'result','outcome':'reported_ok','state':'on'}|(result_extra or {})
            with patch.object(shared.os,'open',return_value=9),patch.object(shared.os,'close') as close,patch.object(shared,'_configure'),patch.object(shared,'_exchange',side_effect=reply):
                try:return wr.exchange('ttyUSB0',['ttyUSB0'],operation,'bridge','lamp',transport)
                finally:close.assert_called_once_with(9);self.assertEqual(len(calls),expected_calls)
        for transport in wr.TRANSPORTS:
            for operation in wr.OPERATIONS:
                self.assertEqual(run(operation,transport)['operation'],operation)
        for extra in ({'protocol':shared.PROTOCOL},{'hardware_id':'other'},{'device_id':'other'},{'device_class':'lock'},{'transport':'other'},{'capabilities':['on']}):
            with self.subTest(extra=extra),self.assertRaises(SerialSensorError):run(hello_extra=extra,expected_calls=1)
        for extra in ({'nonce':'old'},{'device_id':'other'},{'operation':'off'},{'state':True},{'outcome':'success'},{'extra':0}):
            with self.subTest(extra=extra),self.assertRaises(SerialSensorError):run(result_extra=extra)

    def test_http(self):
        import http.client
        import threading
        from openrf.server import create_server
        server=create_server(self.repo,port=0,require_auth=True)
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        def req(method='GET',body=None,auth=True,cross=False,query=''):
            c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            h={'Content-Type':'application/json'}
            if auth:h['Authorization']='Bearer '+server.admin_token
            if cross:h['Sec-Fetch-Site']='cross-site'
            try:
                c.request(method,'/api/hardware/smart-home'+query,json.dumps(body) if body is not None else None,h)
                r=c.getresponse();r.read();return r.status,r.getheader('Cache-Control')
            finally:c.close()
        try:
            with patch('openrf.serial_access.safe_serial_query',return_value={'position':'unknown'}) as q:
                self.assertEqual(req(auth=False)[0],401)
                self.assertEqual(req('POST',self.body,auth=False)[0],401)
                self.assertEqual(req('POST',self.body,cross=True)[0],403)
                self.assertEqual(req('POST',self.body,query='?open=1')[0],400)
                self.assertEqual(req('POST',{**self.body,'operation':'open'})[0],400)
                q.assert_not_called()
                self.assertEqual(req(),(200,'no-store'))
                self.assertEqual(req('POST',self.body),(200,'no-store'));q.assert_called_once()
        finally:server.shutdown();server.server_close();t.join(5)
