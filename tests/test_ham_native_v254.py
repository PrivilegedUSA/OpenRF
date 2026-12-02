import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from openrf.ham_native import ReceiveConfig, run_receive, main, candidates
from openrf.ham_transceiver import inspect_interfaces


class FakeSerial:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.commands = []
        self.response = b''

    def reset_input_buffer(self):
        self.response = b''

    def write(self, command):
        self.commands.append(command)
        self.response = next(self.replies)
        return len(command)

    def read(self, size):
        result, self.response = self.response[:size], self.response[size:]
        return result


class NativeTests(unittest.TestCase):
    def test_configuration_and_ack(self):
        serial = FakeSerial([b'\r\n+DMOCONNECT:0\r\n', b'+DMOSETGROUP:0\r\n'])
        result = run_receive(serial, ReceiveConfig('sa818s-vhf', 146525000))
        self.assertEqual(serial.commands, [b'AT+DMOCONNECT\r\n', b'AT+DMOSETGROUP=0,146.5250,146.5250,0000,3,0000\r\n'])
        self.assertEqual(result['status'], 'configuration_acknowledged')
        self.assertFalse(result['transmit_enabled'])
        self.assertFalse(result['rf_verified'])

    def test_wrong_band_grid_or_settings(self):
        for config in (ReceiveConfig('sa818s-vhf', 446000000), ReceiveConfig('sa818s-uhf', 450000000),
                       ReceiveConfig('sa818s-vhf', 146520000), ReceiveConfig('sa818s-uhf', 446000000, 'bad'),
                       ReceiveConfig('sa818s-uhf', 446000000, squelch=9), ReceiveConfig('invalid', 146525000)):
            with self.subTest(config=config), self.assertRaises(ValueError):
                config.command()

    def test_failed_handshake_never_tunes(self):
        serial = FakeSerial([b'+DMOCONNECT:1\r\n'])
        with self.assertRaises(OSError):
            run_receive(serial, ReceiveConfig('sa818s-uhf', 446000000))
        self.assertEqual(len(serial.commands), 1)

    def test_rejected_tuning(self):
        serial = FakeSerial([b'+DMOCONNECT:0\r\n', b'+DMOSETGROUP:1\r\n'])
        with self.assertRaises(OSError):
            run_receive(serial, ReceiveConfig('sa818s-uhf', 446000000))

    def test_dry_run_and_gate_never_open(self):
        with patch('openrf.ham_native.open_adapter') as op, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['probe','--port','/dev/ttyUSB0']), 0)
            self.assertEqual(main(['probe','--port','/dev/ttyUSB0','--execute']), 1)
            self.assertEqual(main(['probe','--port','/dev/ttyS0']), 1)
            op.assert_not_called()

    def test_connection_change_blocks_commands(self):
        def report(conn):
            return {'interfaces':[{'kind':'generic_serial_candidate','serial_ports':['ttyUSB0'], 'usb_id':'1234:1234','connection':conn,'description':'UART'}]}
        serial = FakeSerial([])
        with patch('openrf.ham_native.inspect_interfaces', side_effect=[report('old'),report('new')]), \
             patch('openrf.ham_native.open_adapter',return_value=contextlib.nullcontext(serial)), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['probe','--port','/dev/ttyUSB0','--execute','--confirm-physical-rx-inhibit']),1)
        self.assertFalse(serial.commands)

    def test_generic_serial_inventory_and_aioc_exclusion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i, vid, pid in [(1,'1209','7388'),(2,'1a86','7523')]:
                usb = root/'bus/usb/devices'/f'1-{i}'
                usb.mkdir(parents=True)
                for key,val in [('idVendor',vid),('idProduct',pid),('busnum','1'),('devnum',str(i))]:
                    (usb/key).write_text(val)
                tty = root/'class/tty'/f'ttyUSB{i}'
                tty.mkdir(parents=True)
                (tty/'device').symlink_to(usb)
            report = inspect_interfaces(root, lookup=lambda _: None)
            self.assertEqual([c['port'] for c in candidates(report)], ['/dev/ttyUSB2'])
            self.assertFalse(report['transmit_enabled'])

    def test_timeout(self):
        serial = FakeSerial([b''])
        with patch('openrf.ham_native.time.monotonic', side_effect=[0,3]):
            with self.assertRaises(TimeoutError):
                run_receive(serial)


if __name__ == '__main__':
    unittest.main()
