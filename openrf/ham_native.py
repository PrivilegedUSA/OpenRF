"""SA818S receive-only bench driver. No GPIO, PTT, audio output or HTTP writes.
Physical receive inhibit is mandatory; software cannot prove its state.
"""
from __future__ import annotations
from .request_errors import RequestValidationError

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import re
import stat
import time

from .ham_transceiver import inspect_interfaces

PROFILES = {'sa818s-vhf': (144_000_000, 148_000_000),
            'sa818s-uhf': (420_000_000, 450_000_000)}
PORT = re.compile(r'/dev/tty(?:USB|ACM)[0-9]{1,4}\Z')
HANDSHAKE = b'AT+DMOCONNECT\r\n'


@dataclass(frozen=True)
class ReceiveConfig:
    profile: str
    frequency_hz: int
    bandwidth_khz: str = '12.5'
    squelch: int = 3

    def command(self) -> bytes:
        if self.profile not in PROFILES:
            raise RequestValidationError('Select the exact single-band module variant')
        low, high = PROFILES[self.profile]
        if type(self.frequency_hz) is not int or not low <= self.frequency_hz < high or self.frequency_hz % 12500:
            raise RequestValidationError('Frequency must be on the 12.5 kHz grid within the selected US amateur-band bench range')
        if self.bandwidth_khz not in ('12.5', '25') or type(self.squelch) is not int or not 0 <= self.squelch <= 8:
            raise RequestValidationError('Invalid bandwidth or squelch')
        # The protocol requires both frequencies even with PTT physically inhibited.
        f = f'{self.frequency_hz // 1000000}.{(self.frequency_hz % 1000000)//100:04d}'
        return f'AT+DMOSETGROUP={int(self.bandwidth_khz == "25")},{f},{f},0000,{self.squelch},0000\r\n'.encode('ascii')


def exchange(serial, command: bytes, expected: bytes, timeout: float = 2.0) -> None:
    serial.reset_input_buffer()
    if serial.write(command) != len(command):
        raise OSError('Incomplete serial write')
    deadline = time.monotonic() + timeout
    data = bytearray()
    while time.monotonic() < deadline and len(data) < 512:
        chunk = serial.read(1)
        if not chunk:
            continue
        data.extend(chunk)
        if chunk in (b'\r', b'\n'):
            line = bytes(data).strip()
            if line == expected:
                return
            if line.startswith(expected.rsplit(b':', 1)[0] + b':'):
                raise OSError('Module rejected command or returned unexpected status')
            data.clear()
    raise TimeoutError('No expected module acknowledgement')


def run_receive(serial, config: ReceiveConfig | None = None) -> dict:
    command = config.command() if config else None
    exchange(serial, HANDSHAKE, b'+DMOCONNECT:0')
    if command:
        exchange(serial, command, b'+DMOSETGROUP:0')
    return {'status': 'configuration_acknowledged' if config else 'handshake_acknowledged',
            'frequency_hz': config.frequency_hz if config else None,
            'module_identity_verified': False, 'rf_verified': False, 'transmit_enabled': False,
            'note': 'UART acknowledgement only; no RF or hardware transmit-inhibit verification.'}


def candidates(report: dict) -> list[dict]:
    return [{'port': '/dev/' + port, 'usb_id': d['usb_id'], 'connection': d['connection'],
             'description': d['description']} for d in report['interfaces']
            if d['kind'] != 'aioc_descriptor' and d.get('connection')
            for port in d['serial_ports']]


@contextmanager
def open_adapter(port: str):
    if not PORT.fullmatch(port) or not stat.S_ISCHR(Path(port).stat().st_mode):
        raise RequestValidationError('Select a Linux USB UART character device')
    try:
        import serial
    except ImportError as exc:
        raise RuntimeError('Install optional python3-serial (pyserial) for bench tests') from exc
    adapter = serial.Serial(port=None, baudrate=9600, bytesize=8, parity='N', stopbits=1,
                            timeout=0.1, write_timeout=1, exclusive=True, rtscts=False, dsrdtr=False)
    adapter.dtr = False
    adapter.rts = False
    adapter.port = port
    try:
        adapter.open()
        yield adapter
    finally:
        adapter.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('list', help='Passive USB UART candidate inventory')
    for action in ('probe', 'tune'):
        p = sub.add_parser(action)
        p.add_argument('--port', required=True)
        p.add_argument('--execute', action='store_true', help='Actually open UART; default is dry run')
        p.add_argument('--confirm-physical-rx-inhibit', action='store_true')
        if action == 'tune':
            p.add_argument('--profile', choices=PROFILES, required=True)
            p.add_argument('--frequency-hz', type=int, required=True)
            p.add_argument('--bandwidth', choices=('12.5', '25'), default='12.5')
            p.add_argument('--squelch', type=int, default=3)
    args = parser.parse_args(argv)
    try:
        if args.action == 'list':
            result = {'candidates': candidates(inspect_interfaces()), 'transmit_enabled': False,
                      'note': 'Generic UART candidates; no module identified.'}
        else:
            if not PORT.fullmatch(args.port):
                raise RequestValidationError('Select /dev/ttyUSBn or /dev/ttyACMn explicitly')
            config = ReceiveConfig(args.profile, args.frequency_hz, args.bandwidth, args.squelch) if args.action == 'tune' else None
            command = config.command() if config else None
            if not args.execute:
                result = {'status': 'dry_run', 'commands': [x.decode().strip() for x in (HANDSHAKE, command) if x], 'transmit_enabled': False}
            else:
                if not args.confirm_physical_rx_inhibit:
                    raise RequestValidationError('Physical RX-only inhibit confirmation required; no modem-control wires connected')
                before = [x for x in candidates(inspect_interfaces()) if x['port'] == args.port]
                if len(before) != 1:
                    raise RequestValidationError('Selected UART not enumerated or is an AIOC interface')
                with open_adapter(args.port) as adapter:
                    if before != [x for x in candidates(inspect_interfaces()) if x['port'] == args.port]:
                        raise OSError('USB connection changed before command')
                    result = run_receive(adapter, config)
                    if before != [x for x in candidates(inspect_interfaces()) if x['port'] == args.port]:
                        raise OSError('USB connection changed during command')
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({'status': 'failed', 'error': str(exc), 'transmit_enabled': False}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
