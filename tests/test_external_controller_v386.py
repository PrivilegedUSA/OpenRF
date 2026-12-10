import hashlib
import hmac
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openrf import external_controller as ext
from openrf import wireless_remote
from openrf.drivers.serial_openrf import SerialSensorError
from openrf.remote_profiles import change
from openrf.request_errors import RequestValidationError
from openrf.storage import Repository

KEY = bytes(range(32))  # Synthetic test key only.


def signed(data, key=KEY):
    raw = json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')
    return {**data, 'mac': hmac.new(key, raw, hashlib.sha256).hexdigest()}


class ExternalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.repo = Repository(Path(tmp.name) / 'db')
        p = change(self.repo, dict(action='create', confirm=True, name='Indicator', driver_key='external_controller', notes=''))['profiles'][0]
        self.body = dict(confirm=True, id=p['id'], revision=p['revision'], port='ttyUSB0', operation='on', hardware_id='bridge', device_id='indicator', transport='lora', bridge_key=KEY.hex())

    def test_boundary_and_key_privacy(self):
        other = change(self.repo, dict(action='create', confirm=True, name='Other', driver_key='smart_home', notes=''))['profiles'][0]
        self.assertEqual([p['name'] for p in ext.listing(self.repo)['profiles']], ['Indicator'])
        with patch('openrf.serial_access.safe_serial_query') as q:
            for extra in ({'id':other['id']}, {'confirm':False}, {'revision':2}, {'port':'/dev/ttyUSB0'}, {'operation':'toggle'}, {'transport':'wifi'}, {'bridge_key':'invalid'}, {'bridge_key':None}, {'device_id':'a/b'}, {'pin':1}, {'payload':'x'}):
                with self.subTest(extra=extra), self.assertRaises(RequestValidationError) as cm:
                    ext.operate(self.repo, None, {**self.body, **extra})
                self.assertNotIn(KEY.hex(), str(cm.exception))
            q.assert_not_called()
            q.return_value = {'bridge_authenticated':True}
            result = ext.operate(self.repo, None, self.body)
            self.assertNotIn(KEY.hex(), json.dumps(result)); self.assertFalse(result['hardware_verified']); q.assert_called_once()
            change(self.repo, dict(action='update', confirm=True, id=self.body['id'], revision=1, name='Edited', driver_key='external_controller', notes=''))
            with self.assertRaises(RequestValidationError): ext.operate(self.repo, None, self.body)
            q.assert_called_once()
        self.assertNotIn(KEY.hex(), json.dumps(ext.listing(self.repo)))

    def test_authenticated_exchange(self):
        def run(transport='lora', operation='on', hello_extra=None, result_extra=None, wrong_key=False, expected_calls=2):
            calls = []
            def reply(fd, raw):
                calls.append(raw)
                self.assertNotIn(KEY.hex().encode(), raw)
                req = json.loads(raw)
                if len(calls) == 1:
                    self.assertEqual(req['type'], 'challenge'); self.assertNotIn('operation', req)
                    self.assertEqual(len(req['nonce']), 64)
                    payload = {**req, 'type':'hello', 'bridge_nonce':'b'*64, 'capabilities':list(ext.OPERATIONS)}
                    return signed(payload, b'x'*32 if wrong_key else KEY) | (hello_extra or {})
                mac = req.pop('mac')
                self.assertEqual(signed(req)['mac'], mac)
                self.assertEqual(req['operation'], operation); self.assertEqual(req['bridge_nonce'], 'b'*64)
                return signed({**req, 'type':'result', 'outcome':'reported_ok', 'state':'on'}) | (result_extra or {})
            with patch.object(ext.os,'open',return_value=9), patch.object(ext.os,'close') as close, patch.object(ext,'_configure'), patch.object(ext,'_exchange',side_effect=reply):
                try: return ext.exchange('ttyUSB0',['ttyUSB0'],operation,'bridge','indicator',transport,KEY)
                finally: close.assert_called_once_with(9); self.assertEqual(len(calls),expected_calls)
        for transport in ext.TRANSPORTS:
            for operation in ext.OPERATIONS:
                self.assertTrue(run(transport,operation)['bridge_authenticated'])
        with self.assertRaises(SerialSensorError): run(wrong_key=True,expected_calls=1)
        for extra in ({'protocol':wireless_remote.PROTOCOL}, {'device_id':'other'}, {'nonce':'old'}, {'bridge_nonce':'invalid'}, {'device_class':'relay'}, {'mac':'0'*64}):
            with self.subTest(extra=extra), self.assertRaises(SerialSensorError): run(hello_extra=extra,expected_calls=1)
        for extra in ({'nonce':'old'}, {'bridge_nonce':'c'*64}, {'state':'off'}, {'operation':'off'}, {'mac':'0'*64}, {'extra':0}):
            with self.subTest(extra=extra), self.assertRaises(SerialSensorError): run(result_extra=extra)

    def test_http(self):
        import http.client
        import threading
        from openrf.server import create_server
        server = create_server(self.repo, port=0, require_auth=True)
        t = threading.Thread(target=server.serve_forever, daemon=True); t.start()
        def req(method='GET',body=None,auth=True,cross=False,query=''):
            c = http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            h = {'Content-Type':'application/json'}
            if auth: h['Authorization'] = 'Bearer '+server.admin_token
            if cross: h['Sec-Fetch-Site'] = 'cross-site'
            try:
                c.request(method,'/api/hardware/external-controller'+query,json.dumps(body) if body is not None else None,h)
                r=c.getresponse(); raw=r.read(); self.assertNotIn(KEY.hex().encode(),raw)
                return r.status,r.getheader('Cache-Control')
            finally: c.close()
        try:
            with patch('openrf.serial_access.safe_serial_query',return_value={'bridge_authenticated':True}) as q:
                self.assertEqual(req(auth=False)[0],401)
                self.assertEqual(req('POST',self.body,auth=False)[0],401)
                self.assertEqual(req('POST',self.body,cross=True)[0],403)
                self.assertEqual(req('POST',self.body,query='?x=1')[0],400)
                self.assertEqual(req('POST',{**self.body,'operation':'open'})[0],400)
                q.assert_not_called()
                self.assertEqual(req(),(200,'no-store'))
                self.assertEqual(req('POST',self.body),(200,'no-store')); q.assert_called_once()
        finally: server.shutdown(); server.server_close(); t.join(5)
