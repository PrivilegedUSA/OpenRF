"""Opt-in, administrator-configured ELM327 wireless probes."""
from __future__ import annotations

import errno
import ipaddress
import os
import re
import select
import shutil
import socket
import subprocess
import time
from threading import Event

from ..drivers.serial_openrf import SerialSensorError
from .usb import _cancelled, _exchange, probe_session, validate_options

_PRIVATE = tuple(ipaddress.IPv4Network(net) for net in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))


def configured_target(transport: str) -> tuple[str, int]:
    """Only trusted launch configuration, never an HTTP-supplied destination."""
    if transport == 'bluetooth':
        addr = os.environ.get('OPENRF_OBD_BLUETOOTH_ADDRESS', '').upper()
        channel = os.environ.get('OPENRF_OBD_BLUETOOTH_CHANNEL', '')
        if (re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}', addr)
                and addr not in ('00:00:00:00:00:00', 'FF:FF:FF:FF:FF:FF')
                and re.fullmatch(r'[0-9]{1,2}', channel) and 1 <= int(channel) <= 30):
            return addr, int(channel)
    elif transport == 'wifi':
        addr = os.environ.get('OPENRF_OBD_WIFI_ADDRESS', '')
        port = os.environ.get('OPENRF_OBD_WIFI_PORT', '')
        try:
            ip = ipaddress.IPv4Address(addr)
        except ValueError:
            ip = None
        if (ip is not None and any(ip in net for net in _PRIVATE)
                and re.fullmatch(r'[0-9]{1,5}', port) and 1 <= int(port) <= 65535):
            return str(ip), int(port)
    raise SerialSensorError('Wireless adapter not configured or configuration invalid. See local setup instructions.', 'not_configured')


def require_paired(address: str) -> None:
    executable = shutil.which('bluetoothctl')
    if executable is None:
        raise SerialSensorError('Linux BlueZ bluetoothctl is unavailable.', 'bluez_missing')
    try:
        result = subprocess.run([executable, 'info', address], capture_output=True, text=True,
                                errors='replace', timeout=4, check=False,
                                env={**os.environ, 'LC_ALL': 'C'})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SerialSensorError('Cannot check existing Bluetooth pairing.', 'pairing_unavailable') from exc
    lines = [line.strip() for line in result.stdout.splitlines()]
    devices = [line.split()[1].upper() for line in lines if re.fullmatch(r'Device (?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}(?: \(public\)| \(random\))?', line)]
    flags = [line for line in lines if line.startswith('Paired:')]
    if result.returncode != 0 or devices != [address] or flags != ['Paired: yes']:
        raise SerialSensorError('The configured Bluetooth adapter is not confirmed paired by BlueZ.', 'not_paired')


def _connect(sock: socket.socket, target: tuple[str, int], cancel: Event | None) -> None:
    _cancelled(cancel)
    sock.setblocking(False)
    status = sock.connect_ex(target)
    if status in (0, errno.EISCONN):
        return
    if status not in (errno.EINPROGRESS, errno.EWOULDBLOCK, errno.EALREADY, errno.EINTR):
        raise SerialSensorError('Wireless adapter connection failed.', 'connect_failed')
    deadline = time.monotonic() + 5
    while True:
        _cancelled(cancel)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise SerialSensorError('Wireless adapter connection timed out.', 'timeout')
        _, writable, errors = select.select([], [sock], [sock], min(remaining, .1))
        if writable or errors:
            if sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR):
                raise SerialSensorError('Wireless adapter connection failed.', 'connect_failed')
            return


def query_wireless(transport: str, *, protocol: int, cancel: Event | None = None) -> dict:
    validate_options(38400, protocol)
    _cancelled(cancel)
    target = configured_target(transport)
    if transport == 'bluetooth':
        if not all(hasattr(socket, name) for name in ('AF_BLUETOOTH', 'BTPROTO_RFCOMM')):
            raise SerialSensorError('Linux Bluetooth Classic RFCOMM is unavailable.', 'unsupported_transport')
        require_paired(target[0])
        family, proto = socket.AF_BLUETOOTH, socket.BTPROTO_RFCOMM
    else:
        family, proto = socket.AF_INET, socket.IPPROTO_TCP
    _cancelled(cancel)
    try:
        with socket.socket(family, socket.SOCK_STREAM, proto) as sock:
            _connect(sock, target, cancel)
            result = probe_session(lambda command, timeout: _exchange(sock.fileno(), command, timeout, cancel),
                                   protocol=protocol, cancel=cancel)
    except OSError as exc:
        raise SerialSensorError('Wireless adapter connection or I/O failed.', 'connect_failed') from exc
    return {**result, 'source': 'BLUETOOTH_PROBE' if transport == 'bluetooth' else 'WIFI_PROBE',
            'transport': transport, 'os_pairing_checked': transport == 'bluetooth',
            'transport_identity_verified': False}
