import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from openrf import ham_cat
from test_radio_v053 import RadioApiTests

GOOD = [b'get_freq:\nFrequency: 14250000\nRPRT 0\n', b'get_mode:\nMode: USB\nPassband: 2400\nRPRT 0\n', b'get_ptt:\nPTT: 0\nRPRT 0\n']

class CatTests(unittest.TestCase):
    def fake(self, responses):
        client, server = socket.socketpair(); received=[]
        def handler():
            with server, server.makefile('rb') as reader:
                for reply in responses:
                    received.append(reader.readline())
                    server.sendall(reply)
        t=threading.Thread(target=handler,daemon=True);t.start()
        def connect(addr,timeout):
            self.assertEqual(addr,('127.0.0.1',4532));return client
        data=ham_cat.snapshot({'confirm_receive_only':True},connector=connect)
        t.join(2); self.assertFalse(t.is_alive())
        return data,received
    def test_snapshot(self):
        d,commands=self.fake(GOOD)
        self.assertEqual(commands,[b'+\\get_freq\n',b'+\\get_mode\n',b'+\\get_ptt\n'])
        self.assertEqual((d['state'],d['frequency_hz'],d['mode'],d['passband_hz'],d['ptt_reported']),('reported',14250000,'USB',2400,0))
        self.assertFalse(d['transmit_enabled'])
    def test_partial(self):
        d,_=self.fake([GOOD[0],GOOD[1],b'get_ptt:\nRPRT -11\n'])
        self.assertEqual(d['state'],'partial');self.assertIsNone(d['ptt_reported'])
    def test_bad_frame_discards_prior(self):
        d,_=self.fake([GOOD[0],b'get_mode:\nMode: USB\n'])
        self.assertEqual(d['state'],'unavailable');self.assertIsNone(d['frequency_hz'])
    def test_invalid_inputs(self):
        for body in ({},{'confirm_receive_only':1},{'confirm_receive_only':True,'host':'remote'},{'confirm_receive_only':True,'command':'T 1'}):
            with self.assertRaises(ValueError):ham_cat.snapshot(body,connector=lambda *a,**k:self.fail('connected'))
    def test_unavailable(self):
        def fail(*args,**kwargs): raise ConnectionRefusedError()
        self.assertEqual(ham_cat.snapshot({'confirm_receive_only':True},connector=fail)['state'],'unavailable')
    def test_readiness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'class/bluetooth/hci0').mkdir(parents=True); (root/'class/bluetooth/hci0:1').mkdir()
            data=ham_cat.readiness(root,lambda cmd:cmd=='rigctl',lambda name:'0.1.1')
            self.assertEqual(data['bluetooth_adapters'],['hci0']);self.assertEqual(data['benlink_version'],'0.1.1');self.assertFalse(data['bluetooth_control_supported'])

class CatApiTests(RadioApiTests):
    def test_local_explicit_read(self):
        url='/api/radio/cat/snapshot'; body={'confirm_receive_only':True}
        self.assertEqual(self.http('GET','/api/radio/cat/readiness')[0],200)
        self.assertEqual(self.http('POST',url,{},)[0],400)
        self.assertEqual(self.http('POST',url,body,origin='http://untrusted.test')[0],403)
        self.assertEqual(self.http('POST',url+'?host=other',body)[0],400)
        with patch('openrf.ham_cat.snapshot',return_value={'transmit_enabled':False}) as mock:
            status,raw,_=self.http('POST',url,body)
            self.assertEqual(status,200);self.assertFalse(json.loads(raw)['transmit_enabled']);mock.assert_called_once_with(body)
        self.assertIn(self.http('POST','/api/radio/cat/set',body)[0],(400,404,405))
