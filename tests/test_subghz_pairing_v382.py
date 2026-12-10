import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from openrf import subghz_pairing as sg
from openrf.remote_profiles import change as profile_change
from openrf.storage import Repository
from openrf.request_errors import RequestValidationError
from openrf.drivers.serial_openrf import SerialSensorError


class EnrollmentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.repo = Repository(Path(tmp.name)/'db')
        self.server = SimpleNamespace(messaging_port_lock=threading.RLock())
        self.profile = self.create('subghz_remote')
        self.body = dict(confirm=True,operation='record',id=self.profile['id'],revision=1,port='ttyUSB0')
        self.result = dict(hardware_id='bridge', enrollment_id='slot-1')

    def create(self, key):
        return profile_change(self.repo,dict(action='create',confirm=True,name='Device',driver_key=key,notes=''))['profiles'][0]

    def test_lifecycle(self):
        with patch('openrf.serial_access.safe_serial_query',return_value=self.result) as query:
            data=sg.change(self.repo,self.server,self.body)
            receipt=data['receipts'][0]
            self.assertFalse(data['hardware_verified']); self.assertFalse(data['performs_transmission'])
            self.assertEqual(sg.listing(Repository(self.repo.path))['receipts'],[receipt])
            with self.assertRaises(RequestValidationError):sg.change(self.repo,self.server,self.body)
            query.assert_called_once()
            forget={k:v for k,v in self.body.items() if k!='port'};forget.update(operation='forget',token=receipt['token'])
            self.assertEqual(sg.change(self.repo,self.server,forget)['outcome'],'forgotten_local_only')
            query.assert_called_once()
            new=sg.change(self.repo,self.server,self.body)['receipts'][0]
            self.assertNotEqual(new['token'],receipt['token'])
            with self.assertRaises(RequestValidationError):sg.change(self.repo,self.server,forget)
            other=self.create('subghz_remote')
            with self.assertRaises(RequestValidationError):sg.change(self.repo,self.server,{**self.body,'id':other['id']})
        profile_change(self.repo,dict(action='update',confirm=True,id=self.profile['id'],revision=1,name='New',driver_key='subghz_remote',notes=''))
        self.assertEqual(sg.listing(self.repo)['receipts'],[])
        with patch('openrf.serial_access.safe_serial_query',return_value=self.result):
            sg.change(self.repo,self.server,{**self.body,'revision':2})
        profile_change(self.repo,dict(action='delete',confirm=True,id=self.profile['id'],revision=2))
        self.assertEqual(sg.listing(self.repo)['receipts'],[])

    def test_invalid_requests_and_access_profiles(self):
        garage=self.create('garage_gate')
        with patch('openrf.serial_access.safe_serial_query') as query:
            for update in ({'confirm':1},{'operation':'send'},{'operation':[]},{'id':True},{'revision':2},{'port':'/dev/ttyUSB0'},{'raw':'x'},{'id':garage['id']}):
                with self.subTest(update=update),self.assertRaises(RequestValidationError):sg.change(self.repo,self.server,{**self.body,**update})
            query.assert_not_called()

    def test_race_and_failed_read(self):
        with patch('openrf.serial_access.safe_serial_query',side_effect=SerialSensorError('failed')):
            with self.assertRaises(SerialSensorError):sg.change(self.repo,self.server,self.body)
        def race(*args):
            profile_change(self.repo,dict(action='update',confirm=True,id=self.profile['id'],revision=1,name='New',driver_key='subghz_remote',notes=''))
            return self.result
        with patch('openrf.serial_access.safe_serial_query',side_effect=race):
            with self.assertRaises(RequestValidationError):sg.change(self.repo,self.server,self.body)
        self.assertEqual(sg.listing(self.repo)['receipts'],[])

    def test_transport(self):
        hello=dict(protocol=sg.PROTOCOL,type='hello',hardware_id='bridge',capabilities=['read_enrollment'])
        def run(bad=None, bad_hello=None):
            calls=[]
            def reply(fd,raw,*args):
                calls.append(raw)
                if len(calls)==1:
                    self.assertEqual(raw,b'OPENRF SUBGHZ ENROLLMENT HELLO 1\n')
                    return {**hello,**(bad_hello or {})}
                packet=json.loads(raw);self.assertEqual(set(packet),{'protocol','type','nonce'});self.assertEqual(packet['type'],'read_enrollment')
                result=dict(protocol=sg.PROTOCOL,type='enrollment',nonce=packet['nonce'],hardware_id='bridge',state='paired',enrollment_id='slot-1',device_class='consumer_non_access')
                return {**result,**(bad or {})}
            with patch('openrf.subghz_pairing.os.open',return_value=9),patch('openrf.subghz_pairing.os.close') as close,patch('openrf.subghz_pairing._configure'),patch('openrf.subghz_pairing._exchange',side_effect=reply):
                try:return sg.exchange('ttyUSB0',['ttyUSB0'])
                finally:close.assert_called_once_with(9)
        self.assertEqual(run(),self.result)
        for bad in ({'nonce':'old'},{'hardware_id':'other'},{'state':'unpaired'},{'device_class':'garage'},{'enrollment_id':'x'*65},{'enrollment_id':False},{'raw':'x'}):
            with self.subTest(bad=bad),self.assertRaises(SerialSensorError):run(bad)
        with self.assertRaises(SerialSensorError):run(bad_hello={'capabilities':['send']})

    def test_http_boundary(self):
        import http.client
        from openrf.server import create_server
        server=create_server(self.repo,port=0,require_auth=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def req(method='GET',body=None,auth=True,cross=False,query=''):
            c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            h={'Content-Type':'application/json'}
            if auth:h['Authorization']='Bearer '+server.admin_token
            if cross:h['Sec-Fetch-Site']='cross-site'
            try:
                c.request(method,'/api/hardware/subghz-enrollment'+query,json.dumps(body) if body is not None else None,h)
                r=c.getresponse(); raw=r.read();return r.status,r.getheader('Cache-Control'),json.loads(raw) if r.status==200 else None
            finally:c.close()
        try:
            with patch('openrf.serial_access.safe_serial_query',return_value=self.result) as query:
                self.assertEqual(req(auth=False)[0],401)
                self.assertEqual(req('POST',self.body,auth=False)[0],401)
                self.assertEqual(req('POST',self.body,cross=True)[0],403)
                self.assertEqual(req('POST',self.body,query='?send=1')[0],400)
                self.assertEqual(req('POST',{**self.body,'extra':'x'*5000})[0],400)
                query.assert_not_called()
                status,cache,data=req('POST',self.body);self.assertEqual((status,cache),(200,'no-store'))
                self.assertEqual(data['outcome'],'recorded_unverified')
                query.assert_called_once()
        finally:server.shutdown();server.server_close();thread.join(5)
