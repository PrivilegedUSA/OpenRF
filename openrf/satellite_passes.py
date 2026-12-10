"""Bounded sampled geometric passes, never a live reception or alert source."""
from datetime import timedelta
import math
from threading import BoundedSemaphore

from .request_errors import RequestValidationError
from .satellite_orbit import _prepare, _sample, MAX_EPOCH_DAYS, OrbitUnavailable

STEP_SECONDS = 30
# Limit concurrent optional-engine work; never enqueue requests.
_SLOT = BoundedSemaphore(1)


def _number(value, low, high, label):
    if type(value) not in (int, float) or not low <= value <= high:
        raise RequestValidationError(f'Invalid {label}; expected {low} through {high}')
    return float(value)


def look_angles(position, gmst, latitude, longitude, altitude_m):
    """Approximate TEME -> Earth fixed -> WGS84 local east/north/up.

    UTC approximates UT1; no polar motion, refraction, or terrain correction.
    Source for ENU rotation: ESA Navipedia, Transformations between ECEF and ENU.
    """
    phi, lam = math.radians(latitude), math.radians(longitude)
    sp, cp, sl, cl = math.sin(phi), math.cos(phi), math.sin(lam), math.cos(lam)
    a, f = 6378.137, 1/298.257223563
    e2 = f*(2-f)
    n = a/math.sqrt(1-e2*sp*sp)
    h = altitude_m/1000
    x,y,z = position
    cg, sg = math.cos(gmst), math.sin(gmst)
    dx = cg*x+sg*y-(n+h)*cp*cl
    dy = -sg*x+cg*y-(n+h)*cp*sl
    dz = z-(n*(1-e2)+h)*sp
    east = -sl*dx+cl*dy
    north = -sp*cl*dx-sp*sl*dy+cp*dz
    up = cp*cl*dx+cp*sl*dy+sp*dz
    horizontal = math.hypot(east,north)
    distance = math.hypot(horizontal,up)
    if not math.isfinite(distance) or distance < 1e-9:
        raise RequestValidationError('Degenerate modeled observer range')
    az = None if horizontal < 1e-8 else math.degrees(math.atan2(east,north))%360
    return math.degrees(math.atan2(up,horizontal)), az, distance


def _utc(t):
    return t.isoformat(timespec='seconds').replace('+00:00','Z')


def predict_passes(body):
    keys = {'line1','line2','source','at_utc','latitude_deg','longitude_deg','altitude_m','hours','minimum_elevation_deg'}
    if not isinstance(body,dict) or set(body)!=keys:
        raise RequestValidationError('Supply TLE, UTC start, observer coordinates, window and elevation threshold')
    lat = _number(body['latitude_deg'],-90,90,'latitude')
    lon = _number(body['longitude_deg'],-180,180,'longitude')
    alt = _number(body['altitude_m'],-500,10000,'ellipsoid height (m)')
    threshold = _number(body['minimum_elevation_deg'],0,90,'elevation threshold')
    hours = body['hours']
    if type(hours) is not int or not 1 <= hours <= 24:
        raise RequestValidationError('Window must be 1–24 whole hours')
    if not _SLOT.acquire(blocking=False):
        raise OrbitUnavailable('Pass calculation busy; retry manually')
    try:
        epoch, start, _, source, sat, jday = _prepare({k:body[k] for k in ('line1','line2','source','at_utc')})
        end = start+timedelta(hours=hours)
        if abs((end-epoch).total_seconds()) > MAX_EPOCH_DAYS*86400:
            raise RequestValidationError('Entire pass window must be within seven days of the TLE epoch')
        count = hours*3600//STEP_SECONDS+1
        passes = []
        active = None
        for i in range(count):
            t = start+timedelta(seconds=i*STEP_SECONDS)
            position, _, _, gmst = _sample(sat,jday,t)
            elevation, azimuth, distance = look_angles(position,gmst,lat,lon,alt)
            if elevation >= threshold:
                point = {'at_utc':_utc(t),'elevation_deg':elevation,'azimuth_deg':azimuth,'range_km':distance}
                if active is None:
                    active = {'first_sample':point,'peak_sample':point,'last_sample':point,'starts_at_window_boundary':i==0,'ends_at_window_boundary':False}
                active['last_sample'] = point
                if elevation > active['peak_sample']['elevation_deg']:
                    active['peak_sample'] = point
            elif active is not None:
                passes.append(active)
                active = None
        if active is not None:
            active['ends_at_window_boundary'] = True
            passes.append(active)
        return {'kind':'MODELED_SATELLITE_PASS_SAMPLES','schema_version':1,'live':False,'accuracy_verified':False,
                'model':'SGP4','catalog_id':body['line1'][2:7],'source':source,'epoch_utc':epoch.isoformat(),
                'start_utc':_utc(start),'end_utc':_utc(end),'sample_interval_seconds':STEP_SECONDS,'sample_count':count,
                'observer':{'latitude_deg':lat,'longitude_deg':lon,'altitude_m':alt},'minimum_elevation_deg':threshold,
                'passes':passes,'alerts_armed':False}
    finally:
        _SLOT.release()
