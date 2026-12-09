"""Bounded, offline point-to-point terrain sampling for radio planning.

No propagation verdict, antenna model, radio measurement, or network access.
"""
from __future__ import annotations

import math
from pathlib import Path
from .terrain_hgt import sample_point, tile_name
from .request_errors import RequestValidationError

EARTH_RADIUS_M = 6_371_008.8
MAX_PATH_M = 500_000
MAX_SAMPLES = 501


def _endpoint(value):
    if not isinstance(value, list) or len(value) != 2:
        raise RequestValidationError('Endpoints must be [longitude, latitude] pairs.')
    lon, lat = value
    if (type(lon) not in (int, float) or type(lat) not in (int, float)
            or not -180 < lon < 180 or not -90 < lat < 90):
        raise RequestValidationError('Use finite coordinates strictly inside ±180° longitude and ±90° latitude.')
    return float(lon), float(lat)


def _unit(lon, lat):
    lon, lat = map(math.radians, (lon, lat))
    return (math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat))


def path_points(body):
    if set(body) != {'start', 'end', 'sample_count'}:
        raise RequestValidationError('Provide start, end and sample_count only.')
    start, end = _endpoint(body['start']), _endpoint(body['end'])
    count = body['sample_count']
    if type(count) is not int or not 2 <= count <= MAX_SAMPLES:
        raise RequestValidationError(f'Sample count must be an integer from 2 to {MAX_SAMPLES}.')
    a, b = _unit(*start), _unit(*end)
    cross = (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
    angle = math.atan2(math.hypot(*cross), sum(x*y for x, y in zip(a, b)))
    distance = angle * EARTH_RADIUS_M
    if not 1 <= distance <= MAX_PATH_M:
        raise RequestValidationError('Radio path must be between 1 m and 500 km.')
    points = []
    for i in range(count):
        fraction = i / (count - 1)
        if i == 0:
            lon, lat = start
        elif i == count - 1:
            lon, lat = end
        else:
            wa = math.sin((1-fraction)*angle)/math.sin(angle)
            wb = math.sin(fraction*angle)/math.sin(angle)
            x, y, z = (wa*u+wb*v for u, v in zip(a, b))
            lon = math.degrees(math.atan2(y, x))
            lat = math.degrees(math.atan2(z, math.hypot(x, y)))
        points.append((distance*fraction, lon, lat))
    return distance, points


def terrain_profile(folder: Path, distance, points):
    samples = []
    for along, lon, lat in points:
        height = sample_point(folder, lon, lat)
        samples.append({'distance_m': round(along, 3), 'longitude': lon, 'latitude': lat,
                        'elevation_m': height, 'tile': tile_name(lon, lat)})
    available = [p['elevation_m'] for p in samples if p['elevation_m'] is not None]
    return {'status': 'complete_samples' if len(available) == len(samples) else
            'partial' if available else 'unavailable',
            'distance_m': round(distance, 3), 'spacing_m': round(distance/(len(samples)-1), 3),
            'sample_count': len(samples), 'available_points': len(available),
            'min_elevation_m': min(available) if available else None,
            'max_elevation_m': max(available) if available else None,
            'samples': samples, 'source': 'Operator-imported SRTM-compatible HGT terrain (unverified provenance)',
            'geometry': 'Spherical great-circle path', 'source_verified': False,
            'online': False, 'saved': False, 'rf_measured': False, 'line_of_sight_evaluated': False}
