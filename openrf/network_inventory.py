"""Explicit, passive Linux network namespace snapshot; no packets or config writes."""
from __future__ import annotations

import ipaddress
import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

_NAME = re.compile(r'[A-Za-z0-9_.:@-]{1,64}')
_STATES = {'up', 'down', 'unknown', 'dormant', 'lowerlayerdown', 'notpresent', 'testing'}


def _read(path, limit=16384):
    try:
        with path.open('r', encoding='ascii', errors='replace') as stream:
            return stream.read(limit + 1)[:limit]
    except OSError:
        return None


def _ip(value, version=None):
    if not isinstance(value, str) or len(value) > 64 or '%' in value:
        return None
    try:
        addr = ipaddress.ip_address(value)
    except ValueError:
        return None
    return str(addr) if version is None or addr.version == version else None


def _name(value):
    return value if isinstance(value, str) and value not in ('.', '..') and _NAME.fullmatch(value) else None


def _number(value, maximum):
    return value if type(value) is int and 0 <= value <= maximum else None


def _query(executable, args, runner):
    if not executable:
        return 'tool_unavailable', []
    try:
        result = runner([executable, '-j', *args], stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, timeout=2, check=False)
        if result.returncode != 0:
            return 'query_failed', []
        if len(result.stdout) > 1024 * 1024:
            return 'output_limit', []
        data = json.loads(result.stdout)
        if not isinstance(data, list) or any(not isinstance(row, dict) for row in data):
            return 'invalid_output', []
        return 'available', data
    except subprocess.TimeoutExpired:
        return 'timeout', []
    except (OSError, UnicodeError, ValueError):
        return 'query_failed', []


def snapshot(*, net_root=Path('/sys/class/net'), resolver=Path('/etc/resolv.conf'),
             kernel_release=Path('/proc/sys/kernel/osrelease'), lookup=shutil.which,
             runner=subprocess.run):
    """Return a bounded projection of OS reports, not a connectivity test."""
    executable = lookup('ip')
    address_status, address_rows = _query(executable, ['address', 'show'], runner)
    by_name = {}
    for row in address_rows:
        name = _name(row.get('ifname'))
        if name and len(by_name) < 128:
            by_name[name] = row
    try:
        paths = sorted(net_root.iterdir(), key=lambda p: p.name)
        inventory_status = 'available'
    except OSError:
        paths, inventory_status = [], 'unavailable'
    names = sorted(set(by_name) | {p.name for p in paths if _name(p.name)})
    interfaces = []
    for name in names[:128]:
        path, row = net_root / name, by_name.get(name, {})
        state = (_read(path / 'operstate', 32) or str(row.get('operstate', 'unknown'))).strip().lower()
        raw_carrier = (_read(path / 'carrier', 8) or '').strip()
        addresses = []
        raw_addresses = row.get('addr_info')
        if isinstance(raw_addresses, list):
            for item in raw_addresses[:64]:
                if not isinstance(item, dict):
                    continue
                version = {'inet': 4, 'inet6': 6}.get(item.get('family')) if isinstance(item.get('family'), str) else None
                if version is None:
                    continue
                addr = _ip(item.get('local'), version)
                prefix = _number(item.get('prefixlen'), 32 if version == 4 else 128)
                if addr is not None and prefix is not None:
                    addresses.append({'address': addr, 'prefix_length': prefix, 'family': version})
        interfaces.append({'name': name, 'kind': 'loopback' if name == 'lo' or row.get('link_type') == 'loopback' else
                           'wireless_hint' if (path / 'phy80211').exists() or (path / 'wireless').exists() else 'other',
                           'operstate': state if state in _STATES else 'unknown',
                           'carrier': {'0': False, '1': True}.get(raw_carrier),
                           'addresses': addresses, 'address_limit_reached': isinstance(raw_addresses, list) and len(raw_addresses) > 64, 'address_reported': address_status == 'available' and name in by_name})
    routes, route_status = [], {}
    for version in (4, 6):
        status, rows = _query(executable, [f'-{version}', 'route', 'show', 'default'], runner)
        route_status[str(version)] = status
        for row in rows[:64]:
            if row.get('dst') != 'default':
                continue
            # Multipath and non-unicast policy routes are not projected as a single gateway.
            if row.get('type', 'unicast') != 'unicast' or 'nexthops' in row:
                route_status[str(version)] = 'partial'
                continue
            dev, gateway = _name(row.get('dev')), _ip(row.get('gateway'), version)
            if dev is not None and (gateway is not None or 'gateway' not in row):
                routes.append({'family': version, 'interface': dev, 'gateway': gateway,
                               'metric': _number(row.get('metric'), 2**32 - 1)})
            else:
                route_status[str(version)] = 'partial'
        if len(rows) > 64:
            route_status[str(version)] = 'partial'
    raw = _read(resolver)
    dns = []
    for line in (raw or '').splitlines():
        parts = line.split('#', 1)[0].split(';', 1)[0].split()
        if len(parts) == 2 and parts[0] == 'nameserver':
            addr = _ip(parts[1])
            if addr and addr not in dns and len(dns) < 16:
                dns.append(addr)
    kernel = _read(kernel_release, 512)
    platform = 'wsl_hint' if kernel and ('microsoft' in kernel.lower() or 'wsl' in kernel.lower()) else 'linux_namespace' if kernel else 'unknown'
    return {'kind': 'PASSIVE_NETWORK_SNAPSHOT', 'observed_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'platform': platform, 'inventory_status': inventory_status, 'address_status': address_status,
            'route_status': route_status, 'resolver_status': 'available' if raw is not None else 'unavailable',
            'interfaces': interfaces, 'interface_limit_reached': len(names) > 128 or len(address_rows) > 128,
            'default_routes': routes, 'resolver_addresses': dns,
            'read_only': True, 'external_requests': False, 'connectivity_verified': False}
