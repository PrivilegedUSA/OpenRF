"""One-shot authorized local-network diagnostics. No scans or persisted history."""
from __future__ import annotations

import ipaddress
import math
import os
import re
import shutil
import subprocess
import threading
import time
from datetime import datetime, timezone

from .network_inventory import snapshot
from .request_errors import RequestValidationError

_SLOT = threading.BoundedSemaphore(1)
_LABEL = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?')
_COUNTS = re.compile(r'(?m)^(\d+) packets transmitted, (\d+) (?:packets )?received,')
_RTT = re.compile(r'(?m)^rtt min/avg/max/mdev = ([0-9.]+)/([0-9.]+)/([0-9.]+)/[0-9.]+ ms$')


def _address(value):
    if not isinstance(value, str) or len(value) > 64 or '%' in value:
        raise RequestValidationError('Enter one numeric IPv4 or unscoped IPv6 address')
    try:
        addr = ipaddress.ip_address(value)
    except ValueError:
        raise RequestValidationError('Enter one numeric IPv4 or unscoped IPv6 address') from None
    mapped = getattr(addr, 'ipv4_mapped', None)
    check = mapped or addr
    if (check.is_multicast or check.is_unspecified or str(check) == '255.255.255.255'
            or (addr.version == 6 and (addr.is_link_local or mapped is not None))):
        raise RequestValidationError('Multicast, unspecified, broadcast, scoped and mapped addresses are not supported')
    return addr


def _hostname(value):
    if not isinstance(value, str) or len(value) > 254:
        raise RequestValidationError('Enter an ASCII fully qualified hostname')
    value = value.removesuffix('.')
    labels = value.split('.')
    if len(value) > 253 or len(labels) < 2 or not all(_LABEL.fullmatch(label) for label in labels) or labels[-1].isdigit():
        raise RequestValidationError('Enter an ASCII fully qualified hostname')
    return value.lower() + '.'


def validate(body):
    if set(body) - {'kind', 'target', 'authorized'} or body.get('authorized') is not True:
        raise RequestValidationError('Explicit authorization is required for one diagnostic')
    kind, target = body.get('kind'), body.get('target')
    if kind == 'ping':
        return kind, str(_address(target))
    if kind == 'gateway' and target in (None, ''):
        return kind, None
    if kind == 'dns':
        return kind, _hostname(target)
    raise RequestValidationError('Select ping, IPv4 gateway or hostname resolution')


def _run(executable, args, timeout, runner):
    if not executable:
        return 'tool_unavailable', None, ''
    try:
        result = runner([executable, *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                        timeout=timeout, check=False, env={**os.environ, 'LC_ALL': 'C', 'LANG': 'C'})
    except subprocess.TimeoutExpired:
        return 'timeout', None, ''
    except OSError:
        return 'execution_unavailable', None, ''
    if len(result.stdout) > 65536:
        return 'invalid_output', None, ''
    return 'completed', result.returncode, result.stdout.decode('ascii', errors='replace')


def _ping(target, lookup, runner):
    addr = _address(target)
    state, code, text = _run(lookup('ping'), [f'-{addr.version}', '-n', '-c', '4', '-W', '1', '-w', '6', str(addr)], 8, runner)
    data = {'status': state, 'packets_sent': None, 'packets_received': None, 'packet_loss_percent': None,
            'latency_ms': None, 'reply_observed': False}
    if state != 'completed':
        return data
    counts = _COUNTS.search(text)
    if code not in (0, 1) or not counts:
        return {**data, 'status': 'probe_failed' if code not in (0, 1) else 'invalid_output'}
    sent, received = map(int, counts.groups())
    if not 1 <= sent <= 4 or not 0 <= received <= sent or (code == 0 and received == 0):
        return {**data, 'status': 'invalid_output'}
    data.update(status='reply_observed' if received else 'no_reply', packets_sent=sent,
                packets_received=received, packet_loss_percent=100 * (sent - received) / sent, reply_observed=received > 0)
    match = _RTT.search(text)
    if received and match:
        try:
            low, avg, high = map(float, match.groups())
        except ValueError:
            return data
        if all(math.isfinite(v) for v in (low, avg, high)) and 0 <= low <= avg <= high:
            data['latency_ms'] = {'min': low, 'average': avg, 'max': high}
    return data


def _resolve(target, lookup, runner):
    started = time.monotonic()
    state, code, text = _run(lookup('getent'), ['ahosts', target], 6, runner)
    elapsed = round((time.monotonic() - started) * 1000, 1)
    data = {'status': state, 'addresses': [], 'elapsed_ms': None, 'method': 'system_resolver_nss', 'address_limit_reached': False}
    if state != 'completed':
        return data
    if code != 0:
        return {**data, 'status': 'not_resolved' if code == 2 else 'probe_failed'}
    addresses = []
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        try:
            addr = str(ipaddress.ip_address(parts[0]))
        except ValueError:
            continue
        if addr not in addresses:
            addresses.append(addr)
    return {**data, 'status': 'resolved' if addresses else 'invalid_output', 'addresses': addresses[:32],
            'address_limit_reached': len(addresses) > 32, 'elapsed_ms': elapsed if addresses else None}


def diagnose(body, *, lookup=shutil.which, runner=subprocess.run, inventory=snapshot):
    kind, target = validate(body)
    if not _SLOT.acquire(blocking=False):
        return {'kind': 'ACTIVE_NETWORK_DIAGNOSTIC', 'test': kind, 'status': 'busy', 'history_saved': False}
    try:
        base = {'kind': 'ACTIVE_NETWORK_DIAGNOSTIC', 'test': kind, 'target': target,
                'observed_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                'history_saved': False, 'internet_verified': False, 'configuration_changed': False}
        if kind == 'gateway':
            report = inventory()
            if report['route_status']['4'] != 'available':
                return {**base, 'status': 'gateway_inventory_unavailable'}
            gateways = {r['gateway'] for r in report['default_routes'] if r['family'] == 4 and r['gateway']}
            if len(gateways) != 1:
                return {**base, 'status': 'gateway_ambiguous' if gateways else 'gateway_not_reported'}
            try:
                target = str(_address(gateways.pop()))
            except RequestValidationError:
                return {**base, 'status': 'gateway_inventory_unavailable'}
            base['target'] = target
        result = _resolve(target, lookup, runner) if kind == 'dns' else _ping(target, lookup, runner)
        return {**base, **result}
    finally:
        _SLOT.release()
