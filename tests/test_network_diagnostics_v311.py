import json
import subprocess
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from openrf.network_diagnostics import diagnose, validate, _SLOT
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


class NetworkDiagnosticTests(unittest.TestCase):
    def request(self, kind, target=None):
        return {'kind':kind,'target':target,'authorized':True}

    def test_validation_before_execution(self):
        for body in [self.request('ping','-f'), self.request('ping','192.0.2.0/24'), self.request('ping','224.0.0.1'), self.request('ping','255.255.255.255'), self.request('ping','::ffff:224.0.0.1'), self.request('ping','fe80::1%eth0'), self.request('ping','0.0.0.0'), self.request('dns','-x.example'), self.request('dns','a.example;id'), self.request('dns','localhost'), self.request('dns','1.2.3.4'), self.request('gateway','192.0.2.1'), self.request('unknown'), {'kind':'ping','target':'127.0.0.1','authorized':1}, {'kind':'ping','target':'127.0.0.1','authorized':True,'count':100}]:
            with self.subTest(body=body), self.assertRaises(RequestValidationError):
                diagnose(body, runner=lambda *a,**k:self.fail('ran a command'))
        self.assertEqual(validate(self.request('dns','Example.COM')),('dns','example.com.'))

    def test_ping_measurements_and_no_reply(self):
        calls=[]
        def run(args, **kwargs):
            calls.append(args)
            self.assertEqual(kwargs['timeout'],8)
            self.assertEqual(kwargs['env']['LC_ALL'],'C')
            return subprocess.CompletedProcess(args,1,b'4 packets transmitted, 3 received, 25% packet loss, time 3000ms\nrtt min/avg/max/mdev = 1.000/2.000/3.000/0.500 ms\n')
        data=diagnose(self.request('ping','2001:db8::1'),lookup=lambda _: '/usr/bin/ping',runner=run)
        self.assertEqual(calls,[['/usr/bin/ping','-6','-n','-c','4','-W','1','-w','6','2001:db8::1']])
        self.assertEqual(data['packet_loss_percent'],25)
        self.assertEqual(data['latency_ms'],{'min':1,'average':2,'max':3})
        self.assertFalse(data['internet_verified'])
        self.assertFalse(data['history_saved'])
        result=diagnose(self.request('ping','127.0.0.1'),lookup=lambda _:'ping',runner=lambda args,**kw:subprocess.CompletedProcess(args,1,b'4 packets transmitted, 0 received, 100% packet loss\n'))
        self.assertEqual(result['status'],'no_reply');self.assertEqual(result['packet_loss_percent'],100);self.assertIsNone(result['latency_ms'])

    def test_missing_timeout_malformed_and_busy(self):
        body=self.request('ping','127.0.0.1')
        self.assertEqual(diagnose(body,lookup=lambda _:None)['status'],'tool_unavailable')
        def timeout(*a,**kw):raise subprocess.TimeoutExpired('ping',8)
        self.assertEqual(diagnose(body,lookup=lambda _:'ping',runner=timeout)['status'],'timeout')
        for code,output,status in [(2,b'private error','probe_failed'),(0,b'4 packets transmitted, 6 received,','invalid_output'),(0,b'x'*65537,'invalid_output')]:
            result=diagnose(body,lookup=lambda _:'ping',runner=lambda args,**kw:subprocess.CompletedProcess(args,code,output))
            self.assertEqual(result['status'],status);self.assertIsNone(result['packet_loss_percent']);self.assertNotIn('private error',str(result))
        self.assertTrue(_SLOT.acquire(False))
        try:self.assertEqual(diagnose(body,runner=lambda *a,**k:self.fail('ran'))['status'],'busy')
        finally:_SLOT.release()

    def test_gateway_selection_and_dns(self):
        def inventory(gateways,status='available'):
            return lambda:{'route_status':{'4':status},'default_routes':[{'family':4,'gateway':g} for g in gateways]}
        body=self.request('gateway')
        for gates,status,expected in [([], 'available','gateway_not_reported'),(['192.0.2.1','192.0.2.2'],'available','gateway_ambiguous'),(['192.0.2.1'],'partial','gateway_inventory_unavailable')]:
            self.assertEqual(diagnose(body,inventory=inventory(gates,status),runner=lambda *a,**k:self.fail('ran'))['status'],expected)
        result=diagnose(body,inventory=inventory(['192.0.2.1']),lookup=lambda _:'ping',runner=lambda args,**kw:subprocess.CompletedProcess(args,0,b'4 packets transmitted, 4 received, 0% packet loss\n'))
        self.assertEqual(result['target'],'192.0.2.1')
        def resolver(args, **kw):
            self.assertEqual(args,['getent','ahosts','example.com.']);self.assertEqual(kw['timeout'],6)
            return subprocess.CompletedProcess(args,0,b'192.0.2.1 STREAM example.com\n192.0.2.1 DGRAM\n2001:db8::1 STREAM\nINVALID private\n')
        data=diagnose(self.request('dns','example.com'),lookup=lambda _:'getent',runner=resolver)
        self.assertEqual(data['addresses'],['192.0.2.1','2001:db8::1']);self.assertEqual(data['method'],'system_resolver_nss');self.assertFalse(data['internet_verified'])

    def test_http_auth_and_consent(self):
        with tempfile.TemporaryDirectory() as root:
            server=create_server(Repository(Path(root)/'local.sqlite3'),port=0)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def post(body,headers=None,path='/api/network/diagnostic'):
                conn=HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                try:
                    conn.request('POST',path,json.dumps(body),{'Content-Type':'application/json',**(headers or {})})
                    response=conn.getresponse();raw=response.read();return response.status,json.loads(raw) if response.status==200 else None,response.getheader('Cache-Control')
                finally:conn.close()
            try:
                auth={'Authorization':'Bearer '+server.admin_token};body=self.request('ping','127.0.0.1')
                with patch('openrf.network_diagnostics._ping',return_value={'status':'reply_observed'}) as probe:
                    self.assertEqual(post(body)[0],401)
                    self.assertEqual(post(body,{**auth,'Origin':'https://evil.example'})[0],403)
                    self.assertEqual(post({**body,'authorized':False},auth)[0],400)
                    self.assertEqual(post(body,auth,'/api/network/diagnostic?x=1')[0],400)
                    probe.assert_not_called()
                    status,data,cache=post(body,auth);self.assertEqual(status,200);self.assertEqual(data['status'],'reply_observed');self.assertEqual(cache,'no-store');probe.assert_called_once()
            finally:
                server.shutdown();server.server_close();thread.join(5)
