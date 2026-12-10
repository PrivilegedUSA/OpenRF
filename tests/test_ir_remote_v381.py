import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from openrf import ir_remote as ir
from openrf.remote_profiles import change as profile_change
from openrf.storage import Repository
from openrf.request_errors import RequestValidationError
from openrf.drivers.serial_openrf import SerialSensorError


class IRTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.repo = Repository(Path(tmp.name)/'db')
        self.server = SimpleNamespace(messaging_port_lock=threading.RLock())
        self.profile = profile_change(self.repo, dict(action='create',confirm=True,name='TV',driver_key='ir_remote',notes=''))['profiles'][0]
        self.body = dict(confirm=True,operation='learn',id=self.profile['id'],revision=1,action='power',port='ttyUSB0')

    def test_lifecycle(self):
        with patch('openrf.serial_access.safe_serial_query', return_value=dict(hardware_id='bridge',address=12,command=34)) as query:
            data=ir.change(self.repo,self.server,self.body)
            b=data['bindings'][0]; self.assertNotIn('address',b)
            self.assertEqual(ir.listing(Repository(self.repo.path))['bindings'],[b])
            with self.assertRaises(RequestValidationError): ir.change(self.repo,self.server,self.body)
            send={**self.body,'operation':'send','token':b['token']}
            self.assertEqual(ir.change(self.repo,self.server,send)['outcome'],'bridge_reported_sent')
            self.assertEqual(query.call_count,2)
            forget={k:v for k,v in send.items() if k!='port'};forget['operation']='forget'
            self.assertEqual(ir.change(self.repo,self.server,forget)['bindings'],[])
            with self.assertRaises(RequestValidationError): ir.change(self.repo,self.server,send)
            self.assertEqual(query.call_count,2)
            new=ir.change(self.repo,self.server,self.body)['bindings'][0];self.assertNotEqual(new['token'],b['token'])
            with self.assertRaises(RequestValidationError): ir.change(self.repo,self.server,send)
        profile_change(self.repo,dict(action='update',confirm=True,id=self.profile['id'],revision=1,name='new',driver_key='ir_remote',notes=''))
        self.assertEqual(ir.listing(self.repo)['bindings'],[])
        with self.assertRaises(RequestValidationError): ir.change(self.repo,self.server,self.body)

    def test_bad_requests_never_touch_port(self):
        with patch('openrf.serial_access.safe_serial_query') as query:
            for update in ({'confirm':1},{'action':[]},{'action':'open'},{'port':'/dev/ttyUSB0'},{'id':True},{'revision':2},{'command':22},{'operation':'send'},{'operation':'other'}):
                with self.subTest(update=update),self.assertRaises(RequestValidationError):ir.change(self.repo,self.server,{**self.body,**update})
            query.assert_not_called()

    def test_exchange_nonce_identity_and_bounds(self):
        hello=dict(protocol=ir.PROTOCOL,type='hello',hardware_id='bridge',capabilities=['nec_learn','nec_send'])
        def run(op, bad=None, binding=None):
            calls=[]
            def reply(fd,raw,*args):
                calls.append(raw)
                if len(calls)==1:return hello
                packet=json.loads(raw); self.assertEqual(packet['type'],op)
                result=dict(protocol=ir.PROTOCOL,type='learned' if op=='learn' else 'sent',nonce=packet['nonce'],hardware_id='bridge')
                if op=='learn':result.update(address=12,command=34)
                else:self.assertEqual((packet['address'],packet['command']),(12,34))
                return {**result,**(bad or {})}
            with patch('openrf.ir_remote.os.open',return_value=9),patch('openrf.ir_remote.os.close') as close,patch('openrf.ir_remote._configure'),patch('openrf.ir_remote._exchange',side_effect=reply):
                try:return ir.exchange('ttyUSB0',['ttyUSB0'],op,binding)
                finally:close.assert_called_once_with(9)
        self.assertEqual(run('learn')['command'],34)
        for bad in ({'address':True},{'command':256},{'nonce':'old'},{'hardware_id':'different'},{'extra':True}):
            with self.assertRaises(SerialSensorError):run('learn',bad)
        binding=dict(hardware_id='bridge',address=12,command=34)
        self.assertEqual(run('send',binding=binding)['type'],'sent')
        with self.assertRaises(SerialSensorError):run('send',binding={**binding,'hardware_id':'wrong'})
        with self.assertRaises(SerialSensorError):run('send',{'type':'unknown'},binding=binding)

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
                c.request(method,'/api/hardware/ir-remote'+query,json.dumps(body) if body is not None else None,h)
                r=c.getresponse(); raw=r.read();return r.status,r.getheader('Cache-Control'),json.loads(raw) if r.status==200 else None
            finally:c.close()
        try:
            with patch('openrf.serial_access.safe_serial_query',return_value=dict(hardware_id='bridge',address=12,command=34)) as query:
                self.assertEqual(req(auth=False)[0],401)
                self.assertEqual(req('POST',self.body,auth=False)[0],401)
                self.assertEqual(req('POST',self.body,cross=True)[0],403)
                self.assertEqual(req('POST',self.body,query='?send=1')[0],400)
                self.assertEqual(req('POST',{**self.body,'extra':'x'*5000})[0],400)
                query.assert_not_called()
                status,cache,data=req('POST',self.body);self.assertEqual((status,cache),(200,'no-store'))
                self.assertEqual(data['outcome'],'learned_unverified')
                query.assert_called_once()
        finally:server.shutdown();server.server_close();thread.join(5)
