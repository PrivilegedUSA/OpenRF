"""Phase 7A: explicitly requested read-only Hamlib snapshots; passive BLE readiness.

No arbitrary host, port, command, serial open, pairing, or transmit operation.
The local rigctld must be separately configured with a physical TX inhibit.
"""
from .request_errors import RequestValidationError
from datetime import datetime, timezone
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path
import re
import shutil
import socket
import time
import threading

ENDPOINT = ('127.0.0.1', 4532)
COMMANDS = ('get_freq', 'get_mode', 'get_ptt')
_LOCK = threading.Lock()


def readiness(sys_root=Path('/sys'), lookup=shutil.which, package_version=version):
    try:
        adapters = sorted(p.name for p in (sys_root/'class/bluetooth').iterdir()
                          if re.fullmatch(r'hci[0-9]{1,4}', p.name))[:32]
    except OSError:
        adapters = []
    try:
        benlink = package_version('benlink')
    except PackageNotFoundError:
        benlink = None
    return {'rigctl_available': bool(lookup('rigctl')), 'rigctld_available': bool(lookup('rigctld')),
            'bluetoothctl_available': bool(lookup('bluetoothctl')), 'bluetooth_adapters': adapters,
            'benlink_version': benlink, 'bluetooth_control_supported': False,
            'endpoint': '127.0.0.1:4532', 'transmit_enabled': False,
            'note': 'Passive software and adapter inventory; no radio connection or Bluetooth scan.'}


def _query(sock, command, deadline):
    if command not in COMMANDS:
        raise ValueError('Unsupported read operation')
    sock.settimeout(max(0.001, deadline-time.monotonic()))
    sock.sendall(('+' + '\\' + command + '\n').encode('ascii'))
    fields = {}
    for i in range(24):
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            raise TimeoutError('CAT response timeout')
        sock.settimeout(remaining)
        raw = bytearray()
        while len(raw) < 512:
            remaining = deadline-time.monotonic()
            if remaining <= 0:
                raise TimeoutError('CAT response timeout')
            sock.settimeout(remaining)
            byte = sock.recv(1)
            if not byte:
                raise ValueError('Incomplete CAT response')
            raw.extend(byte)
            if byte == b'\n':
                break
        if not raw.endswith(b'\n'):
            raise ValueError('Oversized CAT response')
        line = raw.decode('ascii').strip()
        if i == 0:
            if line != command+':':
                raise ValueError('Unexpected CAT response header; use rigctld without VFO mode')
            continue
        if re.fullmatch(r'RPRT -?[0-9]{1,5}', line):
            code = int(line.split()[1])
            return (fields if code == 0 else None), code
        key, sep, value = line.partition(': ')
        if not sep or key in fields:
            raise ValueError('Malformed CAT response')
        fields[key] = value
    raise ValueError('Oversized CAT response')


def snapshot(body, connector=socket.create_connection):
    if body != {'confirm_receive_only': True} or body.get('confirm_receive_only') is not True:
        raise RequestValidationError('Confirm the separately configured local radio and physical TX inhibit')
    if not _LOCK.acquire(blocking=False):
        return {'state':'busy', 'transmit_enabled':False, 'note':'Another CAT snapshot is running.'}
    result = {'state':'unavailable', 'frequency_hz':None, 'mode':None, 'passband_hz':None,
              'ptt_reported':None, 'errors':{}, 'transmit_enabled':False, 'source':'local rigctld (not independently verified)'}
    deadline = time.monotonic()+4
    try:
        with connector(ENDPOINT, timeout=1) as sock:
            for command in COMMANDS:
                fields, code = _query(sock, command, deadline)
                if code:
                    result['errors'][command] = code
                    continue
                if command == 'get_freq':
                    value = fields.get('Frequency', '')
                    if not re.fullmatch(r'[0-9]{1,12}(?:\.0+)?', value) or not 0<float(value)<=300_000_000_000:
                        raise ValueError('Invalid CAT frequency')
                    result['frequency_hz'] = int(float(value))
                elif command == 'get_mode':
                    mode, width = fields.get('Mode',''), fields.get('Passband','')
                    if not re.fullmatch(r'[A-Za-z0-9_-]{1,24}',mode) or not re.fullmatch(r'-?[0-9]{1,9}',width):
                        raise ValueError('Invalid CAT mode or passband')
                    result.update(mode=mode, passband_hz=int(width))
                else:
                    ptt = fields.get('PTT','')
                    if ptt not in ('0','1','2','3'):
                        raise ValueError('Invalid CAT PTT status')
                    result['ptt_reported'] = int(ptt)
        result['state'] = 'partial' if result['errors'] else 'reported'
        if all(result[k] is None for k in ('frequency_hz','mode','ptt_reported')):
            result['state'] = 'unsupported'
    except (OSError, ValueError):
        # Never surface partial values as a fresh successful snapshot after framing/transport errors.
        result.update(state='unavailable', frequency_hz=None, mode=None, passband_hz=None,
                      ptt_reported=None, errors={}, note='CAT connection failed or response invalid. Check the local daemon and configuration.')
    finally:
        _LOCK.release()
    result['observed_utc'] = datetime.now(timezone.utc).isoformat()
    return result
