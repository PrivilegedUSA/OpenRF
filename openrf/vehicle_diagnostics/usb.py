"""Bounded, opt-in Linux ELM327 USB probe. No vehicle writes or polling."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import fcntl
import os
import re
import select
import stat
import termios
import time
from threading import Event
from typing import Callable
from types import MappingProxyType

from ..drivers.serial_openrf import eligible_port, SerialSensorError
from .protocol import Request, WireFormat, Outcome, MAX_TRANSCRIPT, decode_transcript, Readiness, FreezeTrigger, NUMERIC_PIDS

BAUDS = {9600: termios.B9600, 38400: termios.B38400, 115200: termios.B115200}
PROTOCOLS = {1: 'SAE J1850 PWM', 2: 'SAE J1850 VPW', 3: 'ISO 9141-2',
             4: 'ISO 14230-4 slow init', 5: 'ISO 14230-4 fast init',
             6: 'ISO 15765-4 CAN 11-bit 500 kbit/s', 7: 'ISO 15765-4 CAN 29-bit 500 kbit/s',
             8: 'ISO 15765-4 CAN 11-bit 250 kbit/s', 9: 'ISO 15765-4 CAN 29-bit 250 kbit/s'}


def validate_options(baud: int, protocol: int) -> None:
    if type(baud) is not int or baud not in BAUDS or type(protocol) is not int or protocol not in PROTOCOLS:
        raise SerialSensorError('Select a supported baud rate and explicit vehicle protocol.', 'unsupported_options')


def _cancelled(cancel: Event | None) -> None:
    if cancel is not None and cancel.is_set():
        raise SerialSensorError('Diagnostic cancelled; no retry.', 'cancelled')


def _exchange(fd: int, command: str, timeout: float, cancel: Event | None) -> str:
    """One prompt-delimited transaction, with a single deadline for write/read."""
    deadline = time.monotonic() + timeout
    pending = command.encode('ascii') + b'\r'
    result = bytearray()
    try:
        while True:
            _cancelled(cancel)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise SerialSensorError('No complete adapter response before timeout.', 'timeout')
            readable, writable, _ = select.select([fd], [fd] if pending else [], [], min(remaining, .1))
            if readable:
                try:
                    chunk = os.read(fd, 4096)
                except BlockingIOError:
                    chunk = None
                if chunk == b'':
                    raise SerialSensorError('Adapter disconnected.', 'disconnected')
                if chunk:
                    if pending:
                        raise SerialSensorError('Unsolicited adapter data before command completed.', 'invalid_frame')
                    result.extend(chunk)
                    if len(result) > MAX_TRANSCRIPT:
                        raise SerialSensorError('Adapter response too large.', 'invalid_frame')
                    if b'>' in result:
                        frame, tail = result.split(b'>', 1)
                        if tail.strip(b' \r\n\t') or not frame.isascii():
                            raise SerialSensorError('Unexpected adapter framing.', 'invalid_frame')
                        return frame.decode('ascii') + '>'
            if writable:
                try:
                    count = os.write(fd, pending)
                except BlockingIOError:
                    continue
                if count <= 0:
                    raise SerialSensorError('Adapter write failed.', 'disconnected')
                pending = pending[count:]
    except OSError as exc:
        raise SerialSensorError('Adapter I/O failed; check connection.', 'disconnected') from exc


def _lines(text: str, command: str) -> list[str]:
    if (not isinstance(text, str) or len(text) > MAX_TRANSCRIPT or not text.isascii()
            or text.count('>') != 1 or not text.endswith('>')):
        raise SerialSensorError('Invalid adapter prompt framing.', 'invalid_frame')
    lines = [s.strip() for s in text[:-1].replace('\r', '\n').split('\n') if s.strip()]
    if lines and lines[0].upper().replace(' ', '') == command:
        lines.pop(0)
    if len(lines) > 64 or any(any(ord(ch) < 32 and ch != '\t' or ord(ch) == 127 for ch in s) for s in lines):
        raise SerialSensorError('Invalid adapter response lines.', 'invalid_frame')
    return lines


SAMPLE_COUNT = 3
SAMPLE_INTERVAL_SECONDS = 1.0
SAMPLE_REQUESTS = MappingProxyType({
    f"sample-{pid:02X}": (Request(1, pid),) * SAMPLE_COUNT for pid in NUMERIC_PIDS
})

SCAN_REQUESTS = MappingProxyType({
    **SAMPLE_REQUESTS,
    'codes': (Request(3), Request(7), Request(10)),
    'readiness': (Request(1, 1),),
    'freeze': (Request(2, 2), Request(2, 12), Request(2, 13), Request(2, 5)),
})


def validate_scan(kind: str) -> None:
    if not isinstance(kind, str) or kind not in SCAN_REQUESTS:
        raise SerialSensorError('Choose a supported diagnostic scan.', 'unsupported_scan')


def readiness_monitors(value: Readiness) -> list[dict]:
    """Named support/completion flags; never infer emissions inspection outcome."""
    continuous = ('Misfire', 'Fuel system', 'Comprehensive components')
    spark = ('Catalyst', 'Heated catalyst', 'Evaporative system', 'Secondary air',
             'A/C refrigerant', 'Oxygen sensor', 'Oxygen sensor heater', 'EGR/VVT')
    compression = ('NMHC catalyst', 'NOx/SCR', None, 'Boost pressure', None,
                   'Exhaust gas sensor', 'Particulate filter', 'EGR/VVT')
    result = []
    for names, supported, incomplete in (
            (continuous, value.continuous_supported_bits, value.continuous_incomplete_bits),
            (compression if value.compression_ignition else spark,
             value.noncontinuous_supported_bits, value.noncontinuous_incomplete_bits)):
        for index, name in enumerate(names):
            if name is None:
                continue
            has = bool(supported & (1 << index))
            pending = bool(incomplete & (1 << index))
            status = ('inconsistent' if pending else 'unsupported') if not has else ('incomplete' if pending else 'complete')
            result.append({'name': name, 'status': status})
    return result


def _session(exchange: Callable[[str, float], str], *, protocol: int,
             cancel: Event | None = None, kind: str | None = None) -> dict:
    """Fixed command sequence. Adapter acknowledgement is not ECU evidence."""
    if kind is not None:
        validate_scan(kind)
    validate_options(38400, protocol)
    def run(command: str, timeout: float = 2.0) -> list[str]:
        _cancelled(cancel)
        text = exchange(command, timeout)
        _cancelled(cancel)
        return _lines(text, command)

    identity = run('ATI')
    if len(identity) != 1 or not re.fullmatch(r'ELM327 v[0-9]{1,2}\.[0-9]{1,2}[A-Za-z]?', identity[0], re.I):
        raise SerialSensorError('Unrecognized ELM327 adapter identification.', 'protocol_mismatch')
    # Reset runtime defaults, disable automatic protocol memory, enable responses.
    # ATTP selects a trial protocol without the persistent ATSP write.
    commands = ['ATD', 'ATE0', 'ATL0', 'ATS1', 'ATH0', 'ATR1', 'ATM0']
    if protocol >= 6:
        commands += ['ATCAF1', 'ATCFC1']
    commands.append(f'ATTP{protocol}')
    for command in commands:
        if run(command) != ['OK']:
            raise SerialSensorError('Adapter refused required configuration.', 'configuration_rejected')
    expected = [str(protocol)]
    if run('ATDPN') != expected:
        raise SerialSensorError('Adapter did not confirm selected protocol.', 'protocol_mismatch')
    wire = WireFormat.CAN if protocol >= 6 else WireFormat.LEGACY
    captures = []
    freeze_present = False
    for index, request in enumerate(SCAN_REQUESTS[kind] if kind is not None else (Request(1, 0),)):
        if kind in SAMPLE_REQUESTS and index:
            if cancel is None:
                time.sleep(SAMPLE_INTERVAL_SECONDS)
            else:
                cancel.wait(SAMPLE_INTERVAL_SECONDS)
            _cancelled(cancel)
        command = request.command()
        if (request.mode == 10 and wire is WireFormat.LEGACY) or (
                kind == 'freeze' and request.pid != 2 and not freeze_present):
            captures.append({'request': command, 'captured_at_utc': None, 'outcome': 'not_queried',
                             'detail': 'Permanent codes require CAN here.' if request.mode == 10 else
                             'No valid nonzero freeze-frame trigger was reported.', 'replies': []})
            continue
        lines = run(command, 12.0)
        if lines and lines[0] == 'SEARCHING...':
            lines.pop(0)
        captured = datetime.now(timezone.utc).isoformat(timespec='seconds')
        if run('ATDPN') != expected:
            raise SerialSensorError('Adapter protocol changed during ECU query.', 'protocol_mismatch')
        transcript = decode_transcript(request, '\r'.join(lines) + '>', wire)
        replies = []
        for reply in transcript.replies:
            entry = asdict(reply)
            if isinstance(reply.value, Readiness):
                entry['monitors'] = readiness_monitors(reply.value)
            if isinstance(reply.value, FreezeTrigger) and reply.value.code is not None:
                freeze_present = True
            replies.append(entry)
        captures.append({'request': command, 'captured_at_utc': captured,
                         'outcome': transcript.outcome.value, 'replies': replies})
    if run('ATPC') != ['OK']:
        raise SerialSensorError('Adapter did not acknowledge protocol close; disconnect before retrying.', 'close_unconfirmed')
    common = {'schema_version': 1, 'adapter_reported_id': identity[0],
              'adapter_identity_verified': False, 'vehicle_identity_verified': False,
              'protocol': protocol, 'protocol_label': PROTOCOLS[protocol], 'wire_format': wire.value,
              'ecu_identity_available': False}
    if kind is None:
        return {**common, 'source': 'USB_PROBE', **captures[0],
                'ecu_response_valid': any(r['outcome'] is Outcome.VALID for r in captures[0]['replies'])}
    return {**common, 'source': 'USB_SENSOR_SERIES' if kind in SAMPLE_REQUESTS else 'USB_DIAGNOSTIC_SNAPSHOT', 'scan': kind,
            'captured_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'captures': captures}


def probe_session(exchange: Callable[[str, float], str], *, protocol: int,
                  cancel: Event | None = None) -> dict:
    return _session(exchange, protocol=protocol, cancel=cancel)


def scan_session(exchange: Callable[[str, float], str], *, protocol: int, kind: str,
                 cancel: Event | None = None) -> dict:
    validate_scan(kind)
    return _session(exchange, protocol=protocol, cancel=cancel, kind=kind)


def query_usb_port(port: str, available: list[str], *, baud: int, protocol: int,
                   cancel: Event | None = None, kind: str | None = None) -> dict:
    validate_options(baud, protocol)
    if kind is not None:
        validate_scan(kind)
    _cancelled(cancel)
    path = eligible_port(port, available)
    try:
        fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW)
    except OSError as exc:
        raise SerialSensorError('Cannot open selected USB adapter; check access and connection.', 'open_failed') from exc
    original = None
    exclusive = False
    try:
        if not stat.S_ISCHR(os.fstat(fd).st_mode) or not os.isatty(fd):
            raise SerialSensorError('Selected adapter is not a serial terminal.', 'not_serial')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.ioctl(fd, termios.TIOCEXCL)
            exclusive = True
        except OSError as exc:
            raise SerialSensorError('Cannot reserve selected serial adapter.', 'port_busy') from exc
        original = termios.tcgetattr(fd)
        attrs = termios.tcgetattr(fd)
        attrs[0] = attrs[1] = attrs[3] = 0
        attrs[2] = termios.CLOCAL | termios.CREAD | termios.CS8
        attrs[4] = attrs[5] = BAUDS[baud]
        attrs[6][termios.VMIN] = 1
        attrs[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        termios.tcflush(fd, termios.TCIFLUSH)
        result = _session(lambda cmd, timeout: _exchange(fd, cmd, timeout, cancel),
                          protocol=protocol, cancel=cancel, kind=kind)
        return {**result, 'port': port, 'baud': baud}
    except (OSError, termios.error) as exc:
        raise SerialSensorError('USB serial configuration or access failed.', 'serial_error') from exc
    finally:
        try:
            try:
                if original is not None:
                    termios.tcsetattr(fd, termios.TCSANOW, original)
            except (OSError, termios.error):
                pass  # A failed restore must not prevent releasing exclusivity.
            if exclusive:
                try:
                    fcntl.ioctl(fd, termios.TIOCNXCL)
                except (OSError, termios.error):
                    pass  # disconnected; still close the descriptor
        finally:
            os.close(fd)
