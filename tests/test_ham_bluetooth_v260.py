import json
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch
from openrf import ham_bluetooth as ble
from test_radio_v053 import RadioApiTests

BODY={'address':'AA:BB:CC:DD:EE:FF','confirm_receive_only':True}
class Fake:
    def __init__(self, freq=146.52, mismatch=False):self.calls=[];self.freq=freq;self.mismatch=mismatch
    async def connect(self):self.calls.append('connect')
    async def get_device_info(self):self.calls.append('info');return NS(supports_radio=True,vendor_id=1,product_id=2,firmware_version=3)
    async def get_status(self):self.calls.append('status');return NS(curr_ch_id=4,is_in_tx=False,is_in_rx=True)
    async def get_channel(self,channel):self.calls.append(('channel',channel));return NS(channel_id=5 if self.mismatch else channel,rx_freq=self.freq,rx_mod='FM')
    async def disconnect(self):self.calls.append('disconnect')

class BluetoothTests(unittest.TestCase):
    def test_readback(self):
        f=Fake(); d=ble.snapshot(BODY,lambda a:a==BODY['address'],lambda a:f)
        self.assertEqual(d['state'],'reported'); self.assertEqual(d['frequency_hz'],146520000); self.assertFalse(d['transmit_enabled']); self.assertEqual(f.calls,['connect','info','status',('channel',4),'disconnect']);self.assertNotIn('address',d)
    def test_invalid_and_unpaired(self):
        for body in ({},{**BODY,'address':'--help'},{**BODY,'confirm_receive_only':1},{**BODY,'command':'tx'}):
            with self.assertRaises(ValueError):ble.snapshot(body,lambda a:self.fail('paired check'))
        self.assertEqual(ble.snapshot(BODY,lambda a:False,lambda a:self.fail('connected'))['state'],'unavailable')
    def test_invalid_report(self):
        for f in (Fake(float('nan')),Fake(mismatch=True)):
            d=ble.snapshot(BODY,lambda a:True,lambda a:f);self.assertEqual(d['state'],'unavailable');self.assertNotIn('frequency_hz',d);self.assertEqual(f.calls[-1],'disconnect')
    def test_disconnect_failure(self):
        class Broken(Fake):
            async def disconnect(self):raise OSError('private address')
        d=ble.snapshot(BODY,lambda a:True,lambda a:Broken());self.assertEqual(d['state'],'unavailable');self.assertNotIn('frequency_hz',d);self.assertNotIn('private address',str(d))
    def test_pair_check(self):
        with patch('openrf.ham_bluetooth.subprocess.run',return_value=NS(returncode=0,stdout='\tPaired: yes\n')) as run:
            self.assertTrue(ble._paired(BODY['address']));self.assertEqual(run.call_args.args[0],['bluetoothctl','info',BODY['address']])
        with patch('openrf.ham_bluetooth.subprocess.run',return_value=NS(returncode=0,stdout='\tPaired: no\n')): self.assertFalse(ble._paired(BODY['address']))

class BluetoothApiTests(RadioApiTests):
    def test_bluetooth_api(self):
        url='/api/radio/bluetooth/snapshot'
        self.assertEqual(self.http('POST',url,{})[0],400)
        self.assertEqual(self.http('POST',url,BODY,origin='http://untrusted.test')[0],403)
        self.assertEqual(self.http('POST',url+'?address=other',BODY)[0],400)
        with patch('openrf.ham_bluetooth.snapshot',return_value={'transmit_enabled':False}) as mock:
            code,raw,_=self.http('POST',url,BODY);self.assertEqual(code,200);self.assertFalse(json.loads(raw)['transmit_enabled']);mock.assert_called_once_with(BODY)
