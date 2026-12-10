import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from openrf import garage_gate as gg
from openrf.remote_profiles import change
from openrf.storage import Repository
from openrf.request_errors import RequestValidationError
from openrf.drivers.serial_openrf import SerialSensorError


class GarageStatusTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.repo=Repository(Path(tmp.name)/'db')
        self.profile=change(self.repo,dict(action='create',confirm=True,name='Garage',driver_key='garage_gate',notes=''))['profiles'][0]
        self.body=dict(confirm=True,id=self.profile['id'],revision=1,port='ttyUSB0')

    def test_read_boundary(self):
        self.assertEqual(gg.listing(self.repo)['profiles'][0]['name'],'Garage')
        with patch('openrf.serial_access.safe_serial_query',return_value={'position':'unknown'}) as q:
            for extra in ({'confirm':False},{'id':True},{'revision':2},{'port':'/dev/ttyUSB0'},{'action':'open'}):
                with self.assertRaises(RequestValidationError):gg.read(self.repo,None,{**self.body,**extra})
            q.assert_not_called()
            data=gg.read(self.repo,None,self.body)
            self.assertFalse(data['control_authorized']); self.assertFalse(data['safety_verified']);q.assert_called_once()
        def race(*args):
            change(self.repo,dict(action='update',confirm=True,id=self.profile['id'],revision=1,name='New',driver_key='garage_gate',notes=''))
            return {}
        with patch('openrf.serial_access.safe_serial_query',side_effect=race),self.assertRaises(RequestValidationError):gg.read(self.repo,None,self.body)

    def test_transport(self):
        def run(extra=None,hello_extra=None):
            calls=[]
            def reply(fd,raw):
                calls.append(raw)
                if len(calls)==1:
                    self.assertEqual(raw,b'OPENRF GARAGE STATUS HELLO 1\n')
                    return dict(protocol=gg.PROTOCOL,type='hello',hardware_id='bridge',capabilities=['read_status']) | (hello_extra or {})
                req=json.loads(raw);self.assertEqual(set(req),{'protocol','type','nonce'});self.assertEqual(req['type'],'read_status')
                return dict(protocol=gg.PROTOCOL,type='status',nonce=req['nonce'],hardware_id='bridge',position='closed',fault='none_reported',captured_at_utc=None) | (extra or {})
            with patch.object(gg.os,'open',return_value=9),patch.object(gg.os,'close') as close,patch.object(gg,'_configure'),patch.object(gg,'_exchange',side_effect=reply):
                try:return gg.exchange('ttyUSB0',['ttyUSB0'])
                finally:close.assert_called_once_with(9)
        self.assertEqual(run()['freshness'],'TIME_UNKNOWN')
        self.assertEqual(run({'captured_at_utc':'2000-01-01T00:00:00Z'})['freshness'],'STALE')
        self.assertEqual(run({'captured_at_utc':'2099-01-01T00:00:00Z'})['freshness'],'CLOCK_SKEW')
        for extra in ({'nonce':'old'},{'hardware_id':'other'},{'position':'safe'},{'fault':False},{'captured_at_utc':'bad'},{'command':'open'}):
            with self.subTest(extra=extra),self.assertRaises(SerialSensorError):run(extra)
        with self.assertRaises(SerialSensorError):run(hello_extra={'capabilities':['open']})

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
                c.request(method,'/api/hardware/garage-status'+query,json.dumps(body) if body is not None else None,h)
                r=c.getresponse();r.read();return r.status,r.getheader('Cache-Control')
            finally:c.close()
        try:
            with patch('openrf.serial_access.safe_serial_query',return_value={'position':'unknown'}) as q:
                self.assertEqual(req(auth=False)[0],401)
                self.assertEqual(req('POST',self.body,auth=False)[0],401)
                self.assertEqual(req('POST',self.body,cross=True)[0],403)
                self.assertEqual(req('POST',self.body,query='?open=1')[0],400)
                self.assertEqual(req('POST',{**self.body,'action':'open'})[0],400)
                q.assert_not_called()
                self.assertEqual(req(),(200,'no-store'))
                self.assertEqual(req('POST',self.body),(200,'no-store'));q.assert_called_once()
        finally:server.shutdown();server.server_close();t.join(5)
