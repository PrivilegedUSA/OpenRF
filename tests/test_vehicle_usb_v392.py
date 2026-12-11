import http.client
import json
import os
from pathlib import Path
import pty
import select
import tempfile
import termios
import threading
import unittest
from unittest.mock import patch

from openrf.drivers.serial_openrf import SerialSensorError
from openrf.server import create_server
from openrf.storage import Repository
from openrf.vehicle_diagnostics import usb


class FakeAdapter:
    def __init__(self, protocol=6, response='41 00 BE 3F A8 13\r>', overrides=None):
        self.protocol = protocol
        self.response = response
        self.overrides = overrides or {}
        self.commands = []

    def exchange(self, cmd, timeout):
        self.commands.append(cmd)
        return self.overrides.get(cmd, {'ATI': 'ATI\rELM327 v1.5\r>',
                'ATDPN': str(self.protocol)+'\r>', '0100': self.response}.get(cmd, 'OK\r>'))


class VehicleUSBTests(unittest.TestCase):
    def test_probe_distinguishes_adapter_and_ecu(self):
        adapter = FakeAdapter()
        result = usb.probe_session(adapter.exchange, protocol=6)
        self.assertTrue(result['ecu_response_valid'])
        self.assertFalse(result['adapter_identity_verified'])
        self.assertFalse(result['vehicle_identity_verified'])
        self.assertFalse(result['ecu_identity_available'])
        self.assertEqual(result['outcome'], 'valid')
        self.assertEqual(adapter.commands, ['ATI','ATD','ATE0','ATL0','ATS1','ATH0','ATR1','ATM0',
                                            'ATCAF1','ATCFC1','ATTP6','ATDPN','0100','ATDPN','ATPC'])
        for reply, outcome in [('NO DATA\r>', 'no_data'), ('CAN ERROR\r>', 'error'),
                               ('7E8 06 41 00 BE 3F A8 13\r>', 'malformed'),
                               ('0: 41 00 BE 3F A8 13\r>', 'malformed')]:
            result = usb.probe_session(FakeAdapter(response=reply).exchange, protocol=6)
            self.assertFalse(result['ecu_response_valid']); self.assertEqual(result['outcome'], outcome)

    def test_legacy_and_multiple_ecus(self):
        adapter = FakeAdapter(3, '41 00 00 00 00 00\r41 00 FF 00 00 00\r>')
        result = usb.probe_session(adapter.exchange, protocol=3)
        self.assertEqual(result['wire_format'], 'legacy')
        self.assertEqual(len(result['replies']), 2)
        self.assertNotIn('ATCAF1', adapter.commands)
        self.assertEqual(result['replies'][0]['value']['pids'], ())

    def test_fail_closed_before_vehicle_query(self):
        for overrides in ({'ATI':'unrecognized>'}, {'ATD':'?>'}, {'ATH0':'OK\rOK>'},
                          {'ATDPN':'A6>'}, {'ATDPN':'7>'}, {'ATI':'ELM327 v1.5>>'}):
            with self.subTest(overrides=overrides):
                adapter=FakeAdapter(overrides=overrides)
                with self.assertRaises(SerialSensorError): usb.probe_session(adapter.exchange, protocol=6)
                self.assertNotIn('0100', adapter.commands)

    def test_protocol_change_and_cancellation(self):
        adapter=FakeAdapter()
        def exchange(cmd, timeout):
            if cmd=='ATDPN' and '0100' in adapter.commands: return '7>'
            return adapter.exchange(cmd, timeout)
        with self.assertRaises(SerialSensorError): usb.probe_session(exchange, protocol=6)
        cancel=threading.Event(); cancel.set(); adapter=FakeAdapter()
        with self.assertRaises(SerialSensorError) as ctx: usb.probe_session(adapter.exchange, protocol=6, cancel=cancel)
        self.assertEqual(ctx.exception.code, 'cancelled'); self.assertEqual(adapter.commands, [])
        cancel.clear()
        def interrupt(cmd, timeout):
            result=adapter.exchange(cmd,timeout); cancel.set(); return result
        with self.assertRaises(SerialSensorError): usb.probe_session(interrupt, protocol=6, cancel=cancel)
        self.assertEqual(adapter.commands,['ATI'])

    def test_protocol_close_required(self):
        adapter=FakeAdapter(overrides={'ATPC':'?>'})
        with self.assertRaises(SerialSensorError) as ctx: usb.probe_session(adapter.exchange, protocol=6)
        self.assertEqual(ctx.exception.code, 'close_unconfirmed')
        self.assertEqual(adapter.commands.count('0100'),1)

    def test_options_and_inventory(self):
        for baud, protocol in [(True,6),(38400,True),(38400,0),(123,6),(38400,10),([],6)]:
            with self.assertRaises(SerialSensorError): usb.validate_options(baud,protocol)
        for port in ('/dev/ttyUSB0','ttyS0','ttyUSB1'):
            with self.assertRaises(SerialSensorError): usb.query_usb_port(port,['ttyUSB0'],baud=38400,protocol=6)

    def test_real_pty_transport_and_cleanup(self):
        master, slave = pty.openpty(); adapter = FakeAdapter()
        original = termios.tcgetattr(slave)
        stop=threading.Event(); failures=[]
        def emulate():
            buf=b''
            try:
                while not stop.is_set():
                    if not select.select([master],[],[],.05)[0]: continue
                    buf += os.read(master,4096)
                    while b'\r' in buf:
                        cmd,buf=buf.split(b'\r',1)
                        answer=adapter.exchange(cmd.decode('ascii'),2).encode('ascii')
                        os.write(master,answer[:-1]); os.write(master,answer[-1:])
            except Exception as exc: failures.append(exc)
        t=threading.Thread(target=emulate); t.start()
        try:
            with patch.object(usb,'eligible_port',return_value=Path(os.ttyname(slave))):
                result=usb.query_usb_port('ttyUSB0',['ttyUSB0'],baud=38400,protocol=6)
            self.assertTrue(result['ecu_response_valid']); self.assertEqual(result['port'],'ttyUSB0')
            self.assertEqual(termios.tcgetattr(slave),original)
            # Reopening proves TIOCEXCL was cleared.
            fd=os.open(os.ttyname(slave),os.O_RDWR|os.O_NOCTTY); os.close(fd)
        finally:
            stop.set(); t.join(2); os.close(master); os.close(slave)
        self.assertFalse(failures)

    def test_transport_timeout_and_cancel(self):
        master,slave=pty.openpty()
        try:
            os.set_blocking(slave,False)
            attrs=termios.tcgetattr(slave); attrs[3]=0; attrs[1]=0; termios.tcsetattr(slave,termios.TCSANOW,attrs)
            with self.assertRaises(SerialSensorError) as ctx: usb._exchange(slave,'ATI',.03,None)
            self.assertEqual(ctx.exception.code,'timeout')
            cancel=threading.Event(); cancel.set()
            with self.assertRaises(SerialSensorError) as ctx: usb._exchange(slave,'ATI',1,cancel)
            self.assertEqual(ctx.exception.code,'cancelled')
        finally: os.close(master); os.close(slave)

    def test_http_security_and_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'db'),port=0,require_auth=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            body=dict(confirm=True,port='ttyUSB0',baud=38400,protocol=6)
            def request(data,auth=True,cross=False,query=''):
                c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Content-Type':'application/json'}
                if auth: headers['Authorization']='Bearer '+server.admin_token
                if cross: headers['Sec-Fetch-Site']='cross-site'
                try:
                    c.request('POST','/api/hardware/vehicle-usb/probe'+query,json.dumps(data),headers)
                    r=c.getresponse(); raw=r.read(); return r.status,json.loads(raw) if r.status==200 else None
                finally: c.close()
            try:
                with patch('openrf.hardware.enumerate_serial_ports',return_value=['ttyUSB0']), patch.object(usb,'query_usb_port',return_value=usb.probe_session(FakeAdapter().exchange,protocol=6)) as probe:
                    self.assertEqual(request(body,auth=False)[0],401)
                    self.assertEqual(request(body,cross=True)[0],403)
                    self.assertEqual(request(dict(body,confirm=1))[0],400)
                    self.assertEqual(request(dict(body,command='04'))[0],400)
                    self.assertEqual(request(body,query='?x=1')[0],400)
                    self.assertEqual(request(dict(body,protocol=True))[0],400)
                    self.assertFalse(probe.called)
                    server.serial_lock.acquire()
                    try: self.assertEqual(request(body)[0],409)
                    finally: server.serial_lock.release()
                    self.assertFalse(probe.called)
                    status, result = request(body)
                    self.assertEqual(status,200); self.assertEqual(result['outcome'],'valid')
                    self.assertTrue(result['ecu_response_valid'])
                    self.assertFalse(result['vehicle_identity_verified'])
                    probe.assert_called_once_with('ttyUSB0',['ttyUSB0'],baud=38400,protocol=6,cancel=server.request_stop)
            finally: server.shutdown(); server.server_close(); thread.join(5)
