"""Experimental aircraft-only OpenDroneID legacy BLE location decoding.

Reference: OpenDroneID core-c ODID_Location_encoded and decodeLocationMessage.
Never decode Basic ID, System, Operator ID, or combine observations by address.
"""
from __future__ import annotations

import re
import struct

_ADDR = r'(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}'
_KEY = re.compile(r'\[CHG\] Device (' + _ADDR + r') ServiceData(?:\s+|\.)Key:\s*(?:0000fffa-0000-1000-8000-00805f9b34fb|0xfffa|fffa)', re.I)
_VALUE = re.compile(r'\[CHG\] Device (' + _ADDR + r') ServiceData(?:\s+|\.)Value:\s*(.*)', re.I)
_HEX = re.compile(r'(?:[0-9a-fA-F]{2}\s+)*[0-9a-fA-F]{2}')
_ANSI = re.compile(r'\x1b\[[0-9;]*[A-Za-z]')


def decode_location(data: bytes) -> dict | None:
    """Only UUID-stripped 27-byte legacy service data, app code 0x0D.

    Protocol versions 0,1,2 supported experimentally; unknown fields are null.
    No address, identifier, raw frame, operator data, or inferred location.
    """
    if len(data) != 27 or data[0] != 0x0D:
        return None
    m = data[2:]
    if m[0] >> 4 != 1 or (m[0] & 15) > 2:
        return None
    lat, lon = struct.unpack_from('<ii', m, 5)
    if (lat == 0 and lon == 0) or abs(lat) > 900000000 or abs(lon) > 1800000000:
        return None
    baro, geo, _height = struct.unpack_from('<HHH', m, 13)
    track = m[2] + (180 if m[1] & 2 else 0)
    speed = 63.75 + m[3] * .75 if m[1] & 1 else m[3] * .25
    stamp = struct.unpack_from('<H', m, 21)[0]
    return {'latitude': lat / 1e7, 'longitude': lon / 1e7,
            'geodetic_altitude_m': geo * .5 - 1000 if geo else None,
            'barometric_altitude_m': baro * .5 - 1000 if baro else None,
            'ground_track_deg': track if m[2] < 180 else None,
            'ground_speed_mps': speed if speed < 255 else None,
            'seconds_into_hour': stamp / 10 if stamp < 36000 else None}


def location_report(text: str) -> dict:
    """Recognize adjacent exact key/value property events from bounded output.

    Accept an inline hex value or indented BlueZ hex dump (ASCII column after
    two spaces). No cross-event/address correlation beyond one key/value pair.
    Cached property retrieval is not verified radio reception or freshness.
    """
    lines = _ANSI.sub('', text[:250000]).splitlines()[:2000]
    active = False
    rows: list[dict] = []
    for i, raw in enumerate(lines):
        line = raw.strip()
        if re.fullmatch(r'(?:Discovery started|Started discovery|(?:\[CHG\] Controller '+_ADDR+r' )?Discovering: yes)', line, re.I):
            active = True
        elif re.fullmatch(r'(?:Discovery stopped|Stopped discovery|(?:\[CHG\] Controller '+_ADDR+r' )?Discovering: no)', line, re.I):
            active = False
        if not active or len(rows) >= 32:
            continue
        key = _KEY.fullmatch(line)
        if not key or i + 1 >= len(lines):
            continue
        val = _VALUE.fullmatch(lines[i+1].strip())
        if not val or key[1].upper() != val[1].upper():
            continue
        parts = [val[2]] if val[2] else []
        if not parts:
            for next_line in lines[i+2:i+4]:
                if not next_line.startswith(' '):
                    break
                column = re.split(r'\s{2,}', next_line.strip(), maxsplit=1)[0]
                if not _HEX.fullmatch(column):
                    break
                parts.append(column)
        if not parts or not all(_HEX.fullmatch(p) for p in parts):
            continue
        row = decode_location(bytes.fromhex(' '.join(parts)))
        if row is not None and row not in rows:
            rows.append(row)
    return {'schema': 1, 'freshness': 'UNVERIFIED_CACHED_PROPERTIES_POSSIBLE',
            'aircraft_location_reports': rows}
