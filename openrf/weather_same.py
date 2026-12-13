"""Experimental NOAA SAME decoding of bounded, local RTL-FM audio samples.

Receive-only; no continuous monitoring, transmitter authentication or safety certification.
Protocol: NWSI 10-1712 (2022), Appendix A. Standard-library only.
"""
from array import array
from datetime import datetime, timedelta, timezone
import hashlib
import io
import math
import re
import sys
import threading
import wave

from . import automation_notifications as inbox
from .request_errors import RequestValidationError

CHANNELS = tuple(162400000 + i * 25000 for i in range(7))
RATE = 24000
PERIOD = RATE * .00192
MAX_FRAMES = RATE * 18
FRESH_SECONDS = 120
TEST_CODES = {'RWT', 'RMT', 'DMO', 'NPT'}
EVENT_NAMES = {'TOR': 'Tornado Warning', 'TOA': 'Tornado Watch', 'SVR': 'Severe Thunderstorm Warning',
               'SVA': 'Severe Thunderstorm Watch', 'FFW': 'Flash Flood Warning', 'FFA': 'Flash Flood Watch',
               'FLW': 'Flood Warning', 'WSW': 'Winter Storm Warning', 'BZW': 'Blizzard Warning',
               'HWW': 'High Wind Warning', 'HUW': 'Hurricane Warning', 'TSW': 'Tsunami Warning',
               'FRW': 'Fire Warning', 'EVI': 'Evacuation Immediate', 'RWT': 'Required Weekly Test',
               'RMT': 'Required Monthly Test', 'DMO': 'Practice/Demo Warning', 'NPT': 'National Periodic Test'}
HEADER = re.compile(rb'ZCZC-([A-Z]{3})-([A-Z]{3})-([0-9]{6}(?:-[0-9]{6}){0,30})\+([0-9]{4})-([0-9]{7})-([A-Z0-9 /]{8})-')
CODE = re.compile(r'[0-9]{6}\Z')
ORIGINATORS = {'WXR', 'CIV', 'EAS', 'PEP'}
# One decode at a time, including across concurrent authenticated HTTP requests.
DECODE_LOCK = threading.Lock()


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS weather_same_notices (
        fingerprint TEXT PRIMARY KEY, expires_utc TEXT NOT NULL)''')


def counties(value):
    if not isinstance(value, list) or not 1 <= len(value) <= 31 or any(
            not isinstance(code, str) or not CODE.fullmatch(code) for code in value):
        raise RequestValidationError('Enter 1–31 six-digit SAME location codes, including leading zeros.')
    if len(set(value)) != len(value):
        raise RequestValidationError('Remove duplicate SAME location codes.')
    return value


def matches(codes, selected):
    # Whole county matches its subdivisions; a statewide/national alert matches
    # any selected area in that jurisdiction. No inferred GPS or county boundaries.
    for a in codes:
        for b in selected:
            if a == '000000' or a == b or (a[1:3] == b[1:3] and (
                a[0] == '0' and a[3:] == '000' or b[0] == '0' and b[3:] == '000' or
                a[1:] == b[1:] and '0' in (a[0], b[0]))):
                return True
    return False


def parse_header(raw, now):
    m = HEADER.fullmatch(raw)
    if not m:
        raise ValueError('Malformed SAME header')
    origin, event, locations, duration, issued, sender = [x.decode('ascii') for x in m.groups()]
    hours, mins = int(duration[:2]), int(duration[2:])
    total = hours * 60 + mins
    day, hh, mm = int(issued[:3]), int(issued[3:5]), int(issued[5:])
    if (origin not in ORIGINATORS or not sender.strip() or not 1 <= day <= 366 or hh > 23 or mm > 59
            or not 15 <= total <= 5970 or mins not in ((0, 15, 30, 45) if hours == 0 else (0, 30))):
        raise ValueError('Unsupported SAME header fields')
    dates = []
    for year in (now.year - 1, now.year, now.year + 1):
        dt = datetime(year, 1, 1, tzinfo=timezone.utc) + timedelta(days=day - 1, hours=hh, minutes=mm)
        if dt.year == year:
            dates.append(dt)
    when = min(dates, key=lambda x: abs(x - now))
    end = when + timedelta(minutes=total)
    return {'originator': origin, 'event': event, 'event_name': EVENT_NAMES.get(event, 'Unmapped event code'), 'locations': locations.split('-'), 'sender': sender.strip(),
            'issued_utc': when.isoformat(), 'expires_utc': end.isoformat(), 'active': when <= now < end,
            'test': event in TEST_CODES, 'header': raw.decode('ascii')}


def _bits(raw):
    return ''.join(format(v, '08b')[::-1] for v in raw)


SYNC = _bits(b'\xab' * 8 + b'ZCZC')


def _correlations(samples):
    # Frequencies have an exact common period of 1152 samples at 24 kHz.
    tables = [[fn(2 * math.pi * k * n / 1152) for n in range(1152)]
              for k in (75, 100) for fn in (math.cos, math.sin)]
    sums = [array('d', [0]) for _ in tables]
    totals = [0.] * 4
    for i, sample in enumerate(samples):
        j = i % 1152
        for k in range(4):
            totals[k] += sample * tables[k][j]
            sums[k].append(totals[k])
    return sums


def decode(wav_bytes, now):
    """Find synchronized bursts in a single bounded PCM clip, never a live claim.

    Fixed nominal symbol clock, multiple sample phases; no drift recovery or
    bit-voting. Two identical, spatially distinct headers required for notices.
    """
    if len(wav_bytes) > MAX_FRAMES * 2 + 4096:
        raise ValueError('Audio exceeds bounded decoder size')
    try:
        with wave.open(io.BytesIO(wav_bytes), 'rb') as wav:
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getcomptype()) != (1, 2, RATE, 'NONE'):
                raise ValueError('Expected mono 24 kHz signed 16-bit PCM WAV')
            if not 0 < wav.getnframes() <= MAX_FRAMES:
                raise ValueError('Invalid audio length')
            samples = array('h')
            samples.frombytes(wav.readframes(wav.getnframes()))
            if len(samples) != wav.getnframes():
                raise ValueError('Truncated audio')
    except (wave.Error, EOFError) as exc:
        raise ValueError('Invalid PCM WAV') from exc
    if sys.byteorder != 'little':
        samples.byteswap()
    sums = _correlations(samples)
    candidates = {}
    for offset in range(0, 46, 4):
        bits = []
        for i in range(int((len(samples) - offset) / PERIOD)):
            a, b = round(offset + i * PERIOD), round(offset + (i + 1) * PERIOD)
            if b > len(samples):
                break
            x, y, u, v = (s[b] - s[a] for s in sums)
            zero, one = x*x + y*y, u*u + v*v
            # Conservative reject of ambiguous/near-silent symbols.
            bits.append('1' if one > max(1.5 * zero, 10000) else '0' if zero > max(1.5 * one, 10000) else '?')
        stream = ''.join(bits)
        pos = stream.find(SYNC)
        while pos >= 0:
            start = pos + 64  # start of ASCII header, after sync bytes
            raw = bytearray()
            for j in range(start, min(len(stream) - 7, start + 268 * 8), 8):
                piece = stream[j:j+8]
                if '?' in piece:
                    break
                byte = int(piece[::-1], 2)
                if not 32 <= byte <= 126:
                    break
                raw.append(byte)
                if byte == 45 and HEADER.fullmatch(raw):
                    try:
                        header = parse_header(bytes(raw), now)
                    except ValueError:
                        break
                    sample = round(offset + start * PERIOD)
                    # Deduplicate phase hypotheses from the same physical burst.
                    existing = candidates.setdefault(header['header'], (header, []))[1]
                    if all(abs(sample - old) > RATE * .2 for old in existing):
                        existing.append(sample)
                    break
            pos = stream.find(SYNC, pos + len(SYNC))
    result = []
    for header, starts in candidates.values():
        # Identical hypotheses must not overlap in time. Require a gap between
        # complete headers, avoiding multiple phase hits or a repeated substring.
        count, previous = 0, -MAX_FRAMES
        span = len(header['header']) * 8 * PERIOD + RATE * .5
        for start in sorted(starts):
            if start - previous >= span:
                count += 1
                previous = start
        result.append(dict(header, repeats=count))
    return result


def analyze(repo, receiver, body, *, now=None):
    if not isinstance(body, dict) or set(body) != {'id', 'counties', 'confirmed'} or body['confirmed'] is not True:
        raise RequestValidationError('Confirm analysis and local notice creation.')
    ident, selected = body['id'], counties(body['counties'])
    clock = now
    now = clock or datetime.now(timezone.utc)
    if not DECODE_LOCK.acquire(blocking=False):
        raise RequestValidationError('SAME analysis busy; retry when complete.')
    try:
        with receiver.lock:
            report = receiver.status()
            record = report['current']
            if (report['running'] or not record or record['id'] != ident or record['state'] != 'READY'
                    or record['settings']['mode'] != 'nfm'
                    or round(record['settings']['frequency_mhz'] * 1_000_000) not in CHANNELS):
                raise RequestValidationError('Select the completed NOAA-channel NFM audio clip.')
            audio = receiver.audio(ident)
        ended = datetime.fromisoformat(record['finished_at_utc'])
        headers = decode(audio, now)
        # Check again after decoding; a stale clip cannot create a current notice.
        checked = clock or datetime.now(timezone.utc)
        for item in headers:
            item['active'] = datetime.fromisoformat(item['issued_utc']) <= checked < datetime.fromisoformat(item['expires_utc'])
        return _report(repo, record, headers, selected, checked, ended)
    finally:
        DECODE_LOCK.release()


def _report(repo, record, headers, selected, now, ended):
    fresh = 0 <= (now - ended).total_seconds() <= FRESH_SECONDS
    for item in headers:
        item['matched'] = matches(item['locations'], selected)
        item['notice'] = 'not_eligible'
    # Conflicting headers are displayed but cannot create a notice.
    if fresh and len(headers) == 1:
        item = headers[0]
        if item['repeats'] >= 2 and item['matched'] and item['active'] and not item['test']:
            fingerprint = hashlib.sha256((item['header'] + item['issued_utc']).encode()).hexdigest()
            with repo._lock, repo._connect() as db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('DELETE FROM weather_same_notices WHERE expires_utc <= ?', (now.isoformat(),))
                if db.execute('SELECT 1 FROM weather_same_notices WHERE fingerprint=?', (fingerprint,)).fetchone():
                    item['notice'] = 'already_recorded'
                elif db.execute('SELECT count(*) FROM weather_same_notices').fetchone()[0] >= 1024:
                    item['notice'] = 'history_full'
                elif inbox.insert_same_notice(db, 'Experimental NOAA SAME sample: ' + item['event'] + ' · ' + item['event_name'],
                        f"Repeated header on {record['settings']['frequency_mhz']:.3f} MHz; areas {', '.join(item['locations'])}; "
                        f"issued {item['issued_utc']}; message purge time {item['expires_utc']}; sender {item['sender']}. "
                        'Message purge is not an all-clear. Source and hardware unverified; consult dedicated weather radio/official sources. No remote delivery.', now.isoformat()):
                    db.execute('INSERT INTO weather_same_notices VALUES(?,?)', (fingerprint, item['expires_utc']))
                    item['notice'] = 'recorded'
                else:
                    item['notice'] = 'inbox_full'
    return {'id': record['id'], 'captured_utc': ended.isoformat(), 'fresh_sample': fresh, 'headers': headers,
            'continuous_monitoring': False, 'receiver_verified': False, 'delivery': 'local_inbox_only'}
