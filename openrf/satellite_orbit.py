"""Bounded, explicit, offline SGP4 prediction from operator-supplied TLEs."""
from datetime import datetime, timedelta, timezone
import math
import re

from .request_errors import RequestValidationError

MAX_EPOCH_DAYS = 7


class OrbitUnavailable(Exception):
    """Optional propagator is absent or cannot be loaded."""


def _engine():
    try:
        from sgp4.api import Satrec, jday
        from sgp4.io import twoline2rv
        from sgp4.earth_gravity import wgs72
    except (ImportError, OSError) as exc:
        raise OrbitUnavailable('Optional sgp4 engine unavailable. Install openrf[satellite-orbit] in the server interpreter.') from exc
    return Satrec, jday, twoline2rv, wgs72


def available():
    try:
        _engine()
    except OrbitUnavailable:
        return False
    return True


def validate_tle(line1, line2):
    for index, line in enumerate((line1, line2), 1):
        if (not isinstance(line, str) or len(line) != 69 or
                not re.fullmatch(r'[0-9A-Z .+\-]{69}', line) or
                not line.startswith(f'{index} ') or not line[-1].isdigit()):
            raise RequestValidationError('Expected two exact 69-character TLE lines')
        checksum = sum(int(c) if c.isdigit() else int(c == '-') for c in line[:-1]) % 10
        if checksum != int(line[-1]):
            raise RequestValidationError('TLE checksum mismatch')
    if not re.fullmatch(r'[0-9]{5}', line1[2:7]) or line1[2:7] != line2[2:7]:
        raise RequestValidationError('Expected matching numeric satellite catalog identifiers')
    if not re.fullmatch(r'[0-9]{2}[0-9]{3}\.[0-9]{8}', line1[18:32]):
        raise RequestValidationError('Invalid TLE epoch')
    year = int(line1[18:20]); year += 1900 if year >= 57 else 2000
    day = float(line1[20:32])
    start = datetime(year, 1, 1, tzinfo=timezone.utc)
    if not 1 <= day < (datetime(year+1, 1, 1, tzinfo=timezone.utc)-start).days + 1:
        raise RequestValidationError('Invalid TLE epoch day')
    epoch = start + timedelta(days=day-1)
    try:
        inc = float(line2[8:16]); raan = float(line2[17:25]); arg = float(line2[34:42]); anomaly = float(line2[43:51]); motion = float(line2[52:63])
        if not (0 <= inc <= 180 and all(0 <= a < 360 for a in (raan,arg,anomaly)) and
                re.fullmatch(r'[0-9]{7}', line2[26:33]) and 0 < motion <= 20):
            raise ValueError
    except ValueError as exc:
        raise RequestValidationError('Invalid or unsupported TLE orbital fields') from exc
    return epoch


def _prepare(body):
    if not isinstance(body, dict) or set(body) != {'line1','line2','at_utc','source'}:
        raise RequestValidationError('Supply two TLE lines, source label and UTC prediction time')
    line1, line2 = body['line1'], body['line2']
    epoch = validate_tle(line1, line2)
    source, at = body['source'], body['at_utc']
    if not isinstance(source, str) or not 1 <= len(source.strip()) <= 120 or not source.isprintable():
        raise RequestValidationError('Provide a printable source label (1–120 characters)')
    if not isinstance(at, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z', at):
        raise RequestValidationError('Use UTC time YYYY-MM-DDTHH:MM:SSZ')
    try:
        target = datetime.fromisoformat(at[:-1]+'+00:00')
    except ValueError as exc:
        raise RequestValidationError('Invalid prediction time') from exc
    offset = (target-epoch).total_seconds()/86400
    if abs(offset) > MAX_EPOCH_DAYS:
        raise RequestValidationError('Prediction time must be within seven days of the TLE epoch; obtain newer elements for current predictions')
    Satrec, jday, strict_parse, gravity = _engine()
    try:
        # Python parser validates fixed-column formatting before the accelerated engine.
        strict_parse(line1, line2, gravity)
        sat = Satrec.twoline2rv(line1, line2)
    except (ValueError, OverflowError, ArithmeticError, TypeError) as exc:
        raise RequestValidationError('Orbital elements could not be parsed') from exc
    return epoch, target, offset, source.strip(), sat, jday


def _sample(sat, jday, target):
    try:
        jd, fr = jday(target.year, target.month, target.day, target.hour, target.minute, target.second)
        error, position, velocity = sat.sgp4(jd, fr)
    except (ValueError, OverflowError, ArithmeticError, TypeError) as exc:
        raise RequestValidationError('Orbital elements could not be propagated') from exc
    if error or len(position)!=3 or len(velocity)!=3 or not all(math.isfinite(n) for n in (*position,*velocity)):
        raise RequestValidationError('SGP4 returned no valid position')
    x,y,z = position
    radius = math.hypot(x,y,z)
    if radius <= 6378.137:
        raise RequestValidationError('Modeled position is inside the conservative Earth-radius limit')
    return position, velocity, radius, _gmst(jd, fr)


def _gmst(jd, fr):
    # Approximate Earth-fixed rotation using UTC as UT1; no polar motion/EOP.
    # Latitude is explicitly geocentric, not WGS84 geodetic latitude.
    days = (jd-2451545.0)+fr
    centuries = days/36525
    return math.radians((280.46061837+360.98564736629*days+0.000387933*centuries**2-centuries**3/38710000)%360)


def predict(body):
    epoch, target, offset, source, sat, jday = _prepare(body)
    position, velocity, radius, gmst = _sample(sat, jday, target)
    x,y,z = position
    longitude = (math.degrees(math.atan2(y,x)-gmst)+180)%360-180
    latitude = math.degrees(math.atan2(z,math.hypot(x,y)))
    return {'kind':'MODELED_SATELLITE_POSITION','schema_version':1,'live':False,'catalog_id':body['line1'][2:7],
            'source':source.strip(),'epoch_utc':epoch.isoformat(),'at_utc':body['at_utc'],'epoch_offset_days':offset,
            'model':'SGP4','frame':'TEME','position_km':list(position),'velocity_km_s':list(velocity),
            'approximate_geocentric_latitude_deg':latitude,'approximate_longitude_deg':longitude,
            'earth_center_distance_km':radius,'accuracy_verified':False}
