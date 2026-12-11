import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from openrf.drivers.serial_openrf import SerialSensorError
from openrf.server import create_server
from openrf.storage import Repository
from openrf.vehicle_diagnostics import wireless, usb
from test_vehicle_usb_v392 import FakeAdapter


class WirelessTests(unittest.TestCase):
    def test_config(self):
        for addr in ('localhost', '127.0.0.1', '8.8.8.8', '169.254.169.254', '::1', '192.168.1.1:80'):
            with patch.dict(os.environ, {'OPENRF_OBD_WIFI_ADDRESS': addr, 'OPENRF_OBD_WIFI_PORT': '35000'}, clear=True):
                with self.assertRaises(SerialSensorError): wireless.configured_target('wifi')
        with patch.dict(os.environ, {'OPENRF_OBD_WIFI_ADDRESS': '192.168.1.1', 'OPENRF_OBD_WIFI_PORT': '35000'}, clear=True):
            self.assertEqual(wireless.configured_target('wifi'), ('192.168.1.1',35000))
            with self.assertRaises(SerialSensorError): wireless.configured_target('bluetooth')
        with patch.dict(os.environ, {'OPENRF_OBD_BLUETOOTH_ADDRESS': '12:34:56:78:9a:bc', 'OPENRF_OBD_BLUETOOTH_CHANNEL': '1'}, clear=True):
            self.assertEqual(wireless.configured_target('bluetooth'), ('12:34:56:78:9A:BC',1))
            with patch.dict(os.environ, {'OPENRF_OBD_BLUETOOTH_CHANNEL': '31'}):
                with self.assertRaises(SerialSensorError): wireless.configured_target('bluetooth')

    def test_pairing(self):
        addr='12:34:56:78:9A:BC'
        with patch.object(wireless.shutil, 'which', return_value='/usr/bin/bluetoothctl'), patch.object(wireless.subprocess,'run') as run:
            for text in ('Device '+addr+'\n Paired: no', 'Device 22:34:56:78:9A:BC\n Paired: yes', 'Paired: yes', 'Device '+addr+'\n Paired: yes\n Paired: no'):
                run.return_value=subprocess.CompletedProcess([],0,text,'')
                with self.assertRaises(SerialSensorError): wireless.require_paired(addr)
            run.return_value=subprocess.CompletedProcess([],0,'Device '+addr+' (public)\n Paired: yes\n','')
            wireless.require_paired(addr)
            self.assertEqual(run.call_args.args[0], ['/usr/bin/bluetoothctl','info',addr])
            run.side_effect=subprocess.TimeoutExpired('info',4)
            with self.assertRaises(SerialSensorError): wireless.require_paired(addr)

    def test_tcp_real_exchange(self):
        adapter=FakeAdapter(); failures=[]
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0)); listener.listen(); listener.settimeout(5)
            def emulate():
                try:
                    with listener.accept()[0] as conn:
                        conn.settimeout(5); buf=b''
                        while True:
                            chunk=conn.recv(4096)
                            if not chunk: break
                            buf+=chunk
                            while b'\r' in buf:
                                cmd,buf=buf.split(b'\r',1)
                                answer=adapter.exchange(cmd.decode('ascii'),2).encode('ascii')
                                conn.sendall(answer[:-1]); conn.sendall(answer[-1:])
                except Exception as exc: failures.append(exc)
            t=threading.Thread(target=emulate,daemon=True); t.start()
            with patch.object(wireless,'configured_target',return_value=listener.getsockname()):
                result=wireless.query_wireless('wifi',protocol=6)
            t.join(6)
        self.assertFalse(t.is_alive()); self.assertFalse(failures)
        self.assertEqual(result['source'],'WIFI_PROBE'); self.assertTrue(result['ecu_response_valid'])
        self.assertFalse(result['transport_identity_verified']); self.assertEqual(adapter.commands[-1],'ATPC')
        self.assertEqual([c for c in adapter.commands if not c.startswith('AT')], ['0100'])

    @unittest.skipUnless(hasattr(socket, 'AF_BLUETOOTH') and hasattr(socket, 'BTPROTO_RFCOMM'), 'RFCOMM constants unavailable')
    def test_bluetooth_dispatch_and_pairing_gate(self):
        target=('12:34:56:78:9A:BC',1)
        adapter=FakeAdapter()
        with patch.object(wireless,'configured_target',return_value=target), patch.object(wireless,'require_paired') as paired, patch.object(wireless.socket,'socket') as factory, patch.object(wireless,'_connect') as connect, patch.object(wireless,'_exchange',side_effect=lambda fd,cmd,timeout,cancel:adapter.exchange(cmd,timeout)):
            paired.side_effect=SerialSensorError('Not paired','not_paired')
            with self.assertRaises(SerialSensorError): wireless.query_wireless('bluetooth',protocol=6)
            factory.assert_not_called()
            paired.side_effect=None
            result=wireless.query_wireless('bluetooth',protocol=6)
            factory.assert_called_once_with(socket.AF_BLUETOOTH,socket.SOCK_STREAM,socket.BTPROTO_RFCOMM)
            connect.assert_called_once_with(factory.return_value.__enter__.return_value,target,None)
            self.assertEqual(result['source'],'BLUETOOTH_PROBE')
            self.assertTrue(result['os_pairing_checked']);self.assertFalse(result['transport_identity_verified'])
            self.assertEqual(adapter.commands[-1],'ATPC')
            factory.return_value.__exit__.assert_called_once()

    def test_cancel_before_connect(self):
        cancel=threading.Event();cancel.set()
        with patch.object(wireless,'configured_target') as target:
            with self.assertRaises(SerialSensorError): wireless.query_wireless('wifi',protocol=6,cancel=cancel)
            target.assert_not_called()

    def test_authenticated_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'db'),port=0,require_auth=True)
            t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
            body={'confirm':True,'transport':'wifi','protocol':6}
            def request(data, auth=True, cross=False, query=''):
                c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Content-Type':'application/json'}
                if auth: headers['Authorization']='Bearer '+server.admin_token
                if cross: headers['Sec-Fetch-Site']='cross-site'
                try:
                    c.request('POST','/api/hardware/vehicle-wireless/probe'+query,json.dumps(data),headers)
                    r=c.getresponse();r.read();return r.status
                finally: c.close()
            try:
                with patch.object(wireless,'query_wireless',return_value={**usb.probe_session(FakeAdapter().exchange,protocol=6),'source':'WIFI_PROBE'}) as probe:
                    self.assertEqual(request(body,auth=False),401)
                    self.assertEqual(request(body,cross=True),403)
                    for bad in (dict(body,confirm=1),dict(body,protocol=True),dict(body,address='192.168.1.1'),dict(body,command='04'),dict(body,transport='ble')):
                        self.assertEqual(request(bad),400)
                    self.assertEqual(request(body,query='?x=1'),400)
                    server.serial_lock.acquire()
                    try: self.assertEqual(request(body),409)
                    finally: server.serial_lock.release()
                    probe.assert_not_called()
                    self.assertEqual(request(body),200)
                    probe.assert_called_once_with('wifi',protocol=6,cancel=server.request_stop)
            finally: server.shutdown();server.server_close();t.join(5)
