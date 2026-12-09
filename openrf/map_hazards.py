"""Local, explicitly imported regional hazard and land reference snapshots; never live alerts."""
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import stat
import tempfile

from .map_intelligence import text
from .request_errors import RequestValidationError

REFERENCE_LAYERS = {'public-lands', 'campgrounds', 'water-sources', 'hiking-trails', 'elevation-points'}
FACILITY_LAYERS = {'hospitals', 'emergency-shelters'}
POINT_ONLY = {'earthquakes', 'campgrounds', 'water-sources', 'elevation-points'} | FACILITY_LAYERS
WATER_TYPES = ('spring', 'well', 'tap', 'fountain', 'stream', 'lake', 'other', 'unknown')
WATER_POTABILITY = ('reported_drinking', 'reported_nonpotable', 'unknown')
ROAD_CATEGORIES = ('reported_closed', 'reported_restricted', 'unknown')
LAYERS = {'wildfires', 'evacuation', 'earthquakes', 'floods', 'road-closures'} | REFERENCE_LAYERS | FACILITY_LAYERS
LIMIT = 512 * 1024
MAX_FEATURES = 250
MAX_VERTICES = 12000


def reject(message='Invalid map reference GeoJSON'):
    raise RequestValidationError(message)


def timestamp(value):
    if value == '':
        return None
    if not isinstance(value, str) or len(value) > 40:
        reject('Source timestamp must include a timezone')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.utcoffset() is None or parsed > datetime.now(timezone.utc):
            raise ValueError
        return parsed.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        reject('Source timestamp must include a timezone and not be in the future')


def optional_number(value, label, low, high):
    if value is None:
        return None
    if type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value):
        reject('Invalid ' + label)
    return value


def normalize(layer, collection):
    if layer not in LAYERS or not isinstance(collection, dict) or collection.get('type') != 'FeatureCollection':
        reject()
    if 'crs' in collection:
        reject('Use WGS84 longitude/latitude GeoJSON, without a CRS override')
    features = collection.get('features')
    if not isinstance(features, list) or len(features) > MAX_FEATURES:
        reject('GeoJSON must contain at most 250 features')
    count = 0

    def position(p):
        nonlocal count
        count += 1
        if count > MAX_VERTICES or not isinstance(p, list) or len(p) != 2 or any(type(v) not in (float, int) or not -180 <= v <= 180 or not math.isfinite(v) for v in p):
            reject('Invalid coordinates or more than 12000 vertices')
        if not -180 <= p[0] <= 180 or not -85.05112878 <= p[1] <= 85.05112878:
            reject('Coordinate outside supported map bounds')
        return p

    def line(p):
        if not isinstance(p, list) or len(p) < 2:
            reject('Reference lines require at least two positions')
        points = [position(v) for v in p]
        if len({tuple(v) for v in points}) < 2 or any(abs(a[0]-b[0]) > 180 for a,b in zip(points, points[1:])):
            reject('Reference lines must have distinct positions and must not cross the antimeridian')
        return points

    def polygon(p):
        if not isinstance(p, list) or not p:
            reject()
        rings = []
        for ring in p:
            if not isinstance(ring, list) or len(ring) < 4:
                reject('Polygon rings require at least four positions')
            ring = [position(v) for v in ring]
            if ring[0] != ring[-1] or any(abs(a[0]-b[0]) > 180 for a,b in zip(ring, ring[1:])) or len({tuple(v) for v in ring}) < 3:
                reject('Polygon rings must be closed and must not cross the antimeridian')
            area = sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ring, ring[1:]))
            if area == 0:
                reject('Polygon ring has zero area')
            # GeoJSON exterior counterclockwise; holes clockwise.
            rings.append(ring if (area > 0) == (not rings) else list(reversed(ring)))
        return rings

    output = []
    for feature in features:
        if not isinstance(feature, dict) or feature.get('type') != 'Feature' or 'crs' in feature:
            reject()
        geo, props = feature.get('geometry'), feature.get('properties')
        if not isinstance(geo, dict) or not isinstance(props, dict) or 'crs' in geo:
            reject()
        kind, coords = geo.get('type'), geo.get('coordinates')
        if layer in ('road-closures', 'hiking-trails'):
            if kind == 'Point' and layer == 'road-closures':
                coords = position(coords)
            elif kind == 'LineString':
                coords = line(coords)
            elif kind == 'MultiLineString' and isinstance(coords, list) and coords:
                coords = [line(part) for part in coords]
            else:
                reject('Trails require LineString or MultiLineString; road closures also accept Point')
        elif kind == 'Point' and layer in POINT_ONLY | {'wildfires'}:
            coords = position(coords)
        elif kind == 'Polygon' and layer not in POINT_ONLY:
            coords = polygon(coords)
        elif kind == 'MultiPolygon' and layer not in POINT_ONLY and isinstance(coords, list) and coords:
            coords = [polygon(p) for p in coords]
        else:
            reject('Earthquakes, campgrounds, water sources, elevation references, hospitals and shelters require points; floods, public lands and evacuation zones require polygons; wildfires support both')
        properties = {'name': text(props.get('name', ''), 160, True),
                      'status': text(props.get('status', ''), 160)}
        if layer == 'earthquakes':
            properties.update(magnitude=optional_number(props.get('magnitude'), 'magnitude', -10, 15),
                              depth_km=optional_number(props.get('depth_km'), 'depth in km', -100, 1000),
                              event_timestamp=timestamp('' if props.get('event_timestamp') is None else props['event_timestamp']))
        elif layer == 'floods':
            category = props.get('category')
            if category not in ('hazard_area', 'inundation_extent'):
                reject('Flood category must be hazard_area or inundation_extent')
            properties['category'] = category
        elif layer == 'road-closures':
            category = props.get('category', 'unknown')
            if category not in ROAD_CATEGORIES:
                reject('Invalid reported road closure category')
            properties['category'] = category
            for field in ('road', 'direction', 'reason', 'authority', 'reported_schedule'):
                properties[field] = text(props.get(field, ''), 160)
        elif layer in FACILITY_LAYERS:
            for field in ('operator', 'address', 'contact', 'services', 'access'):
                properties[field] = text(props.get(field, ''), 160)
        elif layer == 'hiking-trails':
            for field in ('manager', 'access', 'difficulty', 'surface'):
                properties[field] = text(props.get(field, ''), 160)
            properties['distance_km'] = optional_number(props.get('distance_km'), 'reported distance in km', 0, 100000)
        elif layer == 'elevation-points':
            height = optional_number(props.get('elevation_m'), 'reported elevation in meters', -12000, 10000)
            if height is None:
                reject('Elevation points require numeric elevation_m in meters')
            properties.update(elevation_m=height, vertical_datum=text(props.get('vertical_datum', ''), 160),
                              method=text(props.get('method', ''), 160))
        elif layer in REFERENCE_LAYERS:
            properties['manager'] = text(props.get('manager', ''), 160)
            if layer == 'public-lands':
                properties['designation'] = text(props.get('designation', ''), 160)
            elif layer == 'water-sources':
                water_type = props.get('water_type', 'unknown')
                potability = props.get('potability', 'unknown')
                if water_type not in WATER_TYPES or potability not in WATER_POTABILITY:
                    reject('Invalid water type or reported potability category')
                properties.update(water_type=water_type, potability=potability,
                                  seasonality=text(props.get('seasonality', ''), 160))
            else:
                properties['camping_type'] = text(props.get('camping_type', ''), 160)
            properties['access'] = text(props.get('access', ''), 160)
        output.append({'type': 'Feature', 'geometry': {'type': kind, 'coordinates': coords},
                       'properties': properties})
    return {'type': 'FeatureCollection', 'features': output}


def parse(layer, body):
    if set(body) != {'geojson', 'source', 'source_timestamp', 'rights_confirmed', 'replace_confirmed'} or body['rights_confirmed'] is not True or body['replace_confirmed'] is not True:
        reject('Explicit permission and replacement confirmation required')
    raw = body['geojson']
    if not isinstance(raw, str) or len(raw.encode('utf-8', errors='replace')) > LIMIT:
        reject('GeoJSON exceeds 512 KiB or is not text')
    try:
        collection = json.loads(raw.removeprefix('\ufeff'))
    except (ValueError, RecursionError):
        reject()
    return {'format': 1, 'layer': layer, 'source': text(body['source'], 200, True),
            'source_timestamp': timestamp(body['source_timestamp']),
            'imported_at': datetime.now(timezone.utc).isoformat(), 'collection': normalize(layer, collection)}


def stale_days(layer):
    return 30 if layer == 'water-sources' else 90 if layer in REFERENCE_LAYERS or layer == 'hospitals' else 1


def snapshot(folder, layer):
    path = folder / ('intelligence-' + layer + '.json')
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return {'layer': layer, 'state': 'empty', 'offline_available': False, 'live': False}
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise OSError('Unsafe snapshot')
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        reject('Invalid snapshot size')
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) != {'format','layer','source','source_timestamp','imported_at','collection'} or data['format'] != 1 or data['layer'] != layer:
        reject('Invalid saved snapshot')
    text(data['source'], 200, True)
    if timestamp(data['imported_at']) is None:
        reject('Invalid saved import timestamp')
    data['collection'] = normalize(layer, data['collection'])
    as_of = data['source_timestamp']
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(timestamp(as_of))).total_seconds() if as_of is not None else None
    return {**data, 'state': 'cached', 'offline_available': True, 'live': False,
            'source_age_seconds': age, 'freshness': 'unknown' if age is None else 'stale' if age >= stale_days(layer) * 86400 else 'dated'}


def replace(folder: Path, layer, body):
    data = parse(layer, body)
    raw = json.dumps(data, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode()
    if len(raw) > LIMIT:
        reject('Normalized snapshot exceeds 512 KiB')
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ('intelligence-' + layer + '.json')
    if target.is_symlink():
        raise OSError('Unsafe snapshot')
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=folder, prefix='.intelligence-', delete=False) as stream:
            temp = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return snapshot(folder, layer)
