"""One-shot aggregate Wi-Fi channel reports; no client identifiers or persistence."""
from __future__ import annotations

import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from .drivers.wifi_nmcli import linux_wifi_interfaces, scan_once, WifiScanUnavailable
from .request_errors import RequestValidationError


def channel(frequency):
    if type(frequency) is not int:
        return None
    if frequency == 2484:
        return '2.4 GHz', 14
    if 2412 <= frequency <= 2472 and (frequency - 2407) % 5 == 0:
        return '2.4 GHz', (frequency - 2407) // 5
    if 5005 <= frequency <= 5895 and frequency % 5 == 0:
        return '5 GHz', (frequency - 5000) // 5
    if frequency == 5935:
        return '6 GHz', 2
    if 5955 <= frequency <= 7115 and (frequency - 5955) % 20 == 0:
        return '6 GHz', (frequency - 5950) // 5
    return None


def aggregate(records):
    groups = {}
    seen = set()
    excluded = 0
    for record in records:
        freq, identity = record.get('frequency_mhz'), record.get('bssid')
        if not isinstance(identity, str) or not re.fullmatch(r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}', identity):
            excluded += 1
            continue
        key = identity.upper(), freq if type(freq) is int else None
        if key in seen:
            continue
        seen.add(key)
        info = channel(freq)
        if info is None:
            excluded += 1
            continue
        band, number = info
        groups[freq] = groups.get(freq, {'band': band, 'channel': number, 'frequency_mhz': freq, 'access_points': 0})
        groups[freq]['access_points'] += 1
    for freq, row in groups.items():
        row['nearby_center_count'] = (sum(other['access_points'] for f, other in groups.items()
                                         if f != freq and other['band'] == row['band'] and abs(f - freq) < 20)
                                      if row['band'] == '2.4 GHz' else None)
    return list(sorted(groups.values(), key=lambda row: row['frequency_mhz'])), excluded


def parse_survey(text):
    """Only an unambiguous in-use channel and its integral millisecond counters."""
    current = None
    candidates = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('frequency:'):
            match = re.fullmatch(r'frequency:\s*(\d+) MHz\s*\[in use\]', line)
            current = {'frequency_mhz': int(match[1])} if match and channel(int(match[1])) else None
            if current is not None:
                candidates.append(current)
        elif current is not None:
            match = re.fullmatch(r'channel (active|busy) time:\s*(\d{1,20}) ms', line)
            if match:
                if match[1] in current:
                    return None
                current[match[1]] = int(match[2])
    if len(candidates) != 1 or not {'active', 'busy'} <= candidates[0].keys():
        return None
    row = candidates[0]
    return row if 0 <= row['busy'] <= row['active'] else None


def utilization(interface, *, lookup=shutil.which, runner=subprocess.run, sleep=time.sleep):
    executable = lookup('iw')
    if not executable:
        return {'status': 'tool_unavailable', 'busy_percent': None}
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,32}', interface) or interface.startswith('-'):
        return {'status': 'interface_unavailable', 'busy_percent': None}
    def sample():
        result = runner([executable, 'dev', interface, 'survey', 'dump'], capture_output=True, text=True, timeout=3, check=False)
        if result.returncode or len(result.stdout) > 65536:
            return None
        return parse_survey(result.stdout)
    try:
        first = sample()
        if first is not None:
            sleep(1)
            second = sample()
        else:
            second = None
    except (OSError, subprocess.TimeoutExpired):
        return {'status': 'query_failed', 'busy_percent': None}
    if first and second and first['frequency_mhz'] == second['frequency_mhz']:
        active, busy = second['active'] - first['active'], second['busy'] - first['busy']
        if active > 0 and 0 <= busy <= active:
            return {'status': 'measured', 'frequency_mhz': second['frequency_mhz'], 'active_delta_ms': active,
                    'busy_delta_ms': busy, 'busy_percent': round(100 * busy / active, 1)}
    return {'status': 'counters_unavailable_or_changed', 'busy_percent': None}


def validate(body):
    if set(body) != {'authorized', 'mode'} or body.get('authorized') is not True or body.get('mode') not in ('scan', 'utilization'):
        raise RequestValidationError('Authorize one Wi-Fi scan or local channel counter reading')


def report(body, *, scan=scan_once, interfaces=linux_wifi_interfaces, measure=utilization,
           kernel_release=Path('/proc/sys/kernel/osrelease')):
    validate(body)
    try:
        wsl = 'microsoft' in kernel_release.read_text(encoding='ascii', errors='replace').lower()
    except OSError:
        wsl = None
    result = {'kind': 'WIRELESS_CHANNEL_SNAPSHOT', 'mode': body['mode'], 'platform': 'WSL' if wsl else 'Linux' if wsl is False else 'unknown',
              'status': 'unavailable', 'interface': None, 'channels': [], 'excluded_records': 0,
              'freshness': 'NOT_MEASURED', 'utilization': {'status': 'not_requested', 'busy_percent': None}, 'history_saved': False}
    names = interfaces()
    if not names:
        result['status'] = 'no_linux_wifi'
    elif body['mode'] == 'scan':
        try:
            raw = scan()
        except WifiScanUnavailable:
            result['status'] = 'scan_unavailable'
        else:
            rows, excluded = aggregate(raw['records'])
            result.update(status='reported', interface=raw['interface'], channels=rows, excluded_records=excluded,
                          freshness='UNVERIFIED_CACHED_POSSIBLE', scan_limit_possible=len(raw['records']) >= 256)
    else:
        result['interface'] = names[0]
        result['utilization'] = measure(names[0])
        result['status'] = result['utilization']['status']
        result['freshness'] = 'COUNTER_DELTA' if result['status'] == 'measured' else 'NOT_MEASURED'
    result['observed_at_utc'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
    return result
