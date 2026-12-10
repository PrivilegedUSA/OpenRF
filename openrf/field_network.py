"""Linux-only field-network capability inventory; never changes the network.

The ordinary Wi-Fi hotspot and long-range HaLow gateway are planned modes,
not enabled by detecting radios, interface modes or user-space utilities.
"""
from __future__ import annotations
from .request_errors import RequestValidationError

import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .wifi_halow import status_report as halow_status_report
from .halow_diagnostics import _iw_link


_SAFE = re.compile(r'^[A-Za-z0-9_.:-]{1,32}$')
_PHY = re.compile(r'^phy[0-9]{1,5}$')


def _read(path: Path, max_len=32):
    try:
        return path.read_text(encoding='ascii', errors='replace').strip()[:max_len]
    except (OSError, ValueError):
        return ''


def _phy(path: Path) -> str | None:
    link = path / 'phy80211'
    try:
        name = link.resolve(strict=True).name if link.is_symlink() else ''
        return name if _PHY.fullmatch(name) else None
    except (OSError, RuntimeError):
        return None


def _modes(phy: str | None, lookup, runner) -> dict:
    unknown = {'ap': None, 'station': None, 'mesh_point': None}
    if not phy or not _PHY.fullmatch(phy):
        return unknown
    executable = lookup('iw')
    if not executable:
        return unknown
    try:
        proc = runner([executable, 'phy', phy, 'info'], stdout=subprocess.PIPE,
                      stderr=subprocess.DEVNULL, text=True, timeout=2, check=False)
    except (OSError, ValueError, subprocess.TimeoutExpired, subprocess.SubprocessError):
        return unknown
    if proc.returncode != 0:
        return unknown
    lines = str(proc.stdout or '')[:65536].splitlines()
    started = False
    found = set()
    for line in lines:
        if 'Supported interface modes:' in line:
            started = True
            continue
        if started:
            match = re.fullmatch(r'\s*\*\s+([A-Za-z0-9 _-]+)\s*', line)
            if not match:
                break
            found.add(match.group(1).strip().lower())
    if not started:
        return unknown
    return {'ap': 'ap' in found, 'station': 'managed' in found,
            'mesh_point': 'mesh point' in found}


def _current_role(name: str, lookup, runner) -> str | None:
    """Read configured interface type only; never retain SSID, MAC or raw output."""
    if not _SAFE.fullmatch(name) or name.startswith('-'):
        return None
    executable = lookup('iw')
    if not executable:
        return None
    try:
        result = runner([executable, 'dev', name, 'info'], stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, text=True, timeout=2, check=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if result.returncode != 0 or len(result.stdout or '') > 65536:
        return None
    matches = re.findall(r'^\s*type (AP|managed|mesh point)\s*$', result.stdout or '', re.M)
    return {'AP': 'ap', 'managed': 'station', 'mesh point': 'mesh_point'}.get(matches[0]) if len(matches) == 1 else None


def _relay_candidates(interfaces: list[dict], lookup, runner, inspect_roles: bool) -> dict:
    """Distinct Linux PHY hints only, not proof of simultaneous hardware operation."""
    ap = [i for i in interfaces if i['classification'] == 'ordinary_wifi_candidate'
          and i['phy'] and i['os_reports_ap_mode'] is True]
    sta = [i for i in interfaces if i['phy'] and i['os_reports_station_mode'] is True]
    pairs = [(a, b) for a in ap for b in sta if a['phy'] != b['phy']]
    names = sorted({i['name'] for pair in pairs for i in pair})
    roles = {name: _current_role(name, lookup, runner) for name in names[:8]} if inspect_roles else {}
    rows = []
    for a, b in pairs[:64]:
        a_role, b_role = roles.get(a['name']), roles.get(b['name'])
        rows.append({'access_interface': a['name'], 'access_phy': a['phy'],
                     'upstream_interface': b['name'], 'upstream_phy': b['phy'],
                     'upstream_kind': b['classification'], 'access_configured_role': a_role,
                     'upstream_configured_role': b_role,
                     'configured_roles_match': a_role == 'ap' and b_role == 'station'})
    return {'pairs': rows, 'pair_limit_reached': len(pairs) > 64,
            'role_inspection_requested': inspect_roles,
            'role_inspection_limited': inspect_roles and len(names) > 8,
            'ordinary_relay_candidate': any(b['classification'] == 'ordinary_wifi_candidate' for _, b in pairs),
            'halow_gateway_candidate': any(b['classification'] == 'halow_driver_candidate' for _, b in pairs),
            'forwarding_verified': False, 'peer_connectivity_verified': False,
            'client_isolation_verified': False, 'activation_available': False}


def _mesh_peer_counts(name: str, lookup, runner) -> dict:
    """Aggregate local kernel peer-link states; never return peer identifiers."""
    unknown = {'peer_status': 'unavailable', 'peer_entries': None,
               'established_peer_links': None, 'unknown_peer_states': None}
    if not _SAFE.fullmatch(name) or name.startswith('-'):
        return unknown
    executable = lookup('iw')
    if not executable:
        return unknown
    try:
        result = runner([executable, 'dev', name, 'station', 'dump'],
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                        text=True, timeout=2, check=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        return unknown
    output = result.stdout or ''
    if result.returncode != 0 or len(output) > 65536:
        return unknown
    peers: dict[str, list[str]] = {}
    current = None
    for line in output.splitlines():
        if not line.strip():
            continue
        if line.startswith('Station'):
            match = re.fullmatch(r'Station ([0-9a-fA-F:]{17}) \(on ([A-Za-z0-9_.:-]{1,32})\)\s*', line)
            if not match or match[2] != name or not re.fullmatch(r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}', match[1]):
                return unknown
            current = match[1].lower()
            if current in peers or len(peers) >= 256:
                return unknown
            peers[current] = []
        elif current is None or not line[0].isspace():
            return unknown
        else:
            match = re.fullmatch(r'\s*mesh plink:\s*([A-Z_]+)\s*', line)
            if match:
                peers[current].append(match[1])
    known = {'LISTEN', 'OPN_SNT', 'OPN_RCVD', 'CNF_RCVD', 'ESTAB', 'HOLDING', 'BLOCKED'}
    established = sum(states == ['ESTAB'] for states in peers.values())
    uncertain = sum(len(states) != 1 or states[0] not in known for states in peers.values())
    return {'peer_status': 'partial' if uncertain else 'reported',
            'peer_entries': len(peers), 'established_peer_links': established,
            'unknown_peer_states': uncertain}


def _mesh_readiness(interfaces: list[dict], lookup, runner, inspect: bool) -> dict:
    candidates = [i for i in interfaces if i['classification'] == 'ordinary_wifi_candidate'
                  and i['phy'] and i['os_reports_mesh_point_mode'] is True]
    rows = []
    for i in candidates:
        row = {'interface': i['name'], 'phy': i['phy'], 'configured_role': None,
               'peer_status': 'not_inspected', 'peer_entries': None,
               'established_peer_links': None, 'unknown_peer_states': None}
        if inspect and len(rows) < 4:
            row['configured_role'] = _current_role(i['name'], lookup, runner)
            row['peer_status'] = 'not_mesh_point' if row['configured_role'] is not None else 'unavailable'
            if row['configured_role'] == 'mesh_point':
                row.update(_mesh_peer_counts(i['name'], lookup, runner))
        rows.append(row)
    return {'interfaces': rows, 'inspection_requested': inspect,
            'inspection_limited': inspect and len(candidates) > 4,
            'route_redundancy_verified': False, 'failover_verified': False,
            'end_to_end_connectivity_verified': False, 'activation_available': False}


def _halow_backhaul(interfaces: list[dict], known: dict, relay: dict,
                    lookup, runner, inspect: bool) -> dict:
    """Bounded station-side host evidence; no forwarding or peer probes."""
    candidates = [i for i in interfaces if i['classification'] == 'halow_driver_candidate']
    rows = []
    for i in candidates:
        name = i['name']
        hint = known[name]
        carrier = hint.get('os_carrier_reported')
        linklocal = hint.get('ipv6_link_local_present')
        row = {'interface': name, 'phy': i['phy'], 'driver_hint': i['driver_hint'],
               'os_operstate': i['os_operstate'],
               'os_carrier_reported': carrier if type(carrier) is bool else None,
               'ipv6_link_local_present': linklocal if type(linklocal) is bool else None,
               'configured_role': None, 'os_association': 'not_inspected',
               'distinct_phy_access_candidates': sum(p['upstream_interface'] == name for p in relay['pairs'])}
        if inspect and len(rows) < 4:
            role = _current_role(name, lookup, runner)
            row['configured_role'] = role
            row['os_association'] = ('role_unknown' if role is None else 'not_station')
            if role == 'station':
                row['os_association'] = _iw_link(name, lookup, runner)
        rows.append(row)
    return {'interfaces': rows, 'inspection_requested': inspect,
            'inspection_limited': inspect and len(candidates) > 4,
            'pair_inventory_limited': relay['pair_limit_reached'],
            'rf_link_verified': False, 'ip_transport_verified': False,
            'guest_forwarding_verified': False, 'client_isolation_verified': False,
            'reticulum_transport_verified': False, 'activation_available': False}


def readiness_report(*, net_root: Path = Path('/sys/class/net'),
                     halow: dict | None = None, now: datetime | None = None,
                     command_lookup=None, runner=None, inspect_relay_roles: bool = False) -> dict:
    """Inventory *possibilities* only. No SSID, BSSID, IP, packet or scan."""
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        raise RequestValidationError('now must be timezone-aware')
    halow = halow_status_report() if halow is None else halow
    known = {item['name']: item for item in halow.get('candidate_interfaces', [])
             if isinstance(item, dict) and isinstance(item.get('name'), str)}
    lookup = command_lookup or shutil.which
    run = runner or subprocess.run
    cache = {}
    interfaces = []
    try:
        entries = sorted(net_root.iterdir(), key=lambda path: path.name)[:128]
    except OSError:
        entries = []
    for path in entries:
        name = path.name
        if not _SAFE.fullmatch(name) or name.startswith('-') or name == 'lo':
            continue
        phy = _phy(path)
        if not phy and name not in known:
            continue
        if phy and phy not in cache:
            cache[phy] = _modes(phy, lookup, run)
        modes = cache.get(phy, {'ap': None, 'station': None, 'mesh_point': None})
        state = _read(path / 'operstate', 16).lower()
        if state not in ('up', 'down', 'dormant', 'unknown', 'lowerlayerdown', 'notpresent', 'testing'):
            state = 'unknown'
        interfaces.append({
            'name': name, 'classification': 'halow_driver_candidate' if name in known else 'ordinary_wifi_candidate',
            'driver_hint': known[name].get('driver_hint') if name in known else None,
            'phy': phy, 'os_operstate': state,
            'os_reports_ap_mode': modes['ap'],
            'os_reports_station_mode': modes['station'],
            'os_reports_mesh_point_mode': modes['mesh_point'],
            'ap_station_concurrency_verified': False,
            'associated_peer_verified': False,
        })
        if len(interfaces) >= 32:
            break
    ordinary = [item for item in interfaces if item['classification'] == 'ordinary_wifi_candidate']
    halow_ifaces = [item for item in interfaces if item['classification'] == 'halow_driver_candidate']
    possible_ap = any(item['os_reports_ap_mode'] is True for item in ordinary)
    possible_halow_ap = any(item['os_reports_ap_mode'] is True for item in halow_ifaces)
    possible_halow_sta = any(item['os_reports_station_mode'] is True for item in halow_ifaces)
    relay = _relay_candidates(interfaces, lookup, run, inspect_relay_roles)
    mesh = _mesh_readiness(interfaces, lookup, run, inspect_relay_roles)
    return {
        'schema_version': 1, 'kind': 'PASSIVE_FIELD_NETWORK_FOUNDATION',
        'observed_at_utc': moment.astimezone(timezone.utc).isoformat(timespec='seconds'),
        'interfaces': interfaces,
        'tool_presence': {name: bool(lookup(name)) for name in ('iw', 'nmcli', 'hostapd', 'dnsmasq')},
        'mode_candidates': {
            'local_wifi_hotspot': possible_ap,
            'halow_access_point': possible_halow_ap,
            'halow_station': possible_halow_sta,
            'two_radio_gateway': relay['halow_gateway_candidate'],
            'wifi_relay': relay['ordinary_relay_candidate'],
            'wifi_mesh': bool(mesh['interfaces']),
            'reticulum_transport': False,
        },
        'relay_readiness': relay,
        'wifi_mesh_readiness': mesh,
        'halow_backhaul_readiness': _halow_backhaul(interfaces, known, relay, lookup, run, inspect_relay_roles),
        'proposed_roles': [
            {'id': 'wifi_mesh', 'label': '802.11s Wi-Fi mesh',
             'description': 'Inspect local mesh-point capability and aggregate peer-link states on an authorized externally configured mesh.'},
            {'id': 'wifi_relay', 'label': 'Separate-PHY Wi-Fi relay',
             'description': 'Regular Wi-Fi access and a separate authorized Wi-Fi upstream. Configure forwarding externally; inspect roles here.'},
            {'id': 'local_wifi_hotspot', 'label': 'Local phone/laptop hotspot',
             'description': 'Regular Wi-Fi AP for nearby devices; not internet by itself.'},
            {'id': 'halow_access_point', 'label': 'Long-range HaLow access point',
             'description': 'Compatible HaLow stations join this separate radio network.'},
            {'id': 'halow_station', 'label': 'Join a HaLow access point',
             'description': 'OpenRF joins an existing authorized HaLow network.'},
            {'id': 'two_radio_gateway', 'label': 'Two-radio field gateway',
             'description': 'Local Wi-Fi clients may eventually use a configured HaLow backhaul.'},
            {'id': 'reticulum_transport', 'label': 'Reticulum transport node',
             'description': 'Separate, explicit forwarding configuration is required.'},
        ],
        'read_only': True, 'activation_available': False,
        'credentials_required_before_activation': True,
        'management_api_remains_loopback_only': True,
        'configurations_written': False, 'radio_actions_performed': False,
        'actual_network_or_peer_verified': False,
        'limitations': 'Linux PHY mode reports are hints only: driver/hardware AP operation, simultaneous roles, WPA authentication, bridge routing, regulatory compliance, peer connectivity and Reticulum transport are not verified. Ordinary phones require regular Wi-Fi; they do not become HaLow radios.',
    }
