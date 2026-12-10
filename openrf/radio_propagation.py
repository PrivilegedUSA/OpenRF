"""Bounded, offline point-to-point terrain sampling for radio planning.

Optional sampled terrain clearance model; no radio measurement or network access.
"""
from __future__ import annotations

import math
from pathlib import Path
from .terrain_hgt import sample_point, tile_name
from .request_errors import RequestValidationError

EARTH_RADIUS_M = 6_371_008.8
MAX_PATH_M = 500_000
MAX_SAMPLES = 501
LIGHT_SPEED_M_S = 299_792_458
FRESNEL_TARGET = 0.6
# Explicit planning inputs, not hardware capabilities or legal limits.
LINK_BOUNDS = {'tx_power_dbm': (-100, 100), 'tx_gain_dbi': (-50, 80),
               'rx_gain_dbi': (-50, 80), 'tx_loss_db': (0, 100),
               'rx_loss_db': (0, 100), 'extra_loss_db': (0, 200),
               'sensitivity_dbm': (-200, 0)}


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


def profile_request(body):
    """Keep the 6A request contract; opt into the bounded 6B model explicitly."""
    terrain = {key: value for key, value in body.items() if key != 'line_of_sight'}
    distance, points = path_points(terrain)
    if 'line_of_sight' not in body:
        return distance, points, None
    model = body['line_of_sight']
    required = {'start_height_m', 'end_height_m', 'earth_model'}
    if not isinstance(model, dict) or set(model) not in (required, required | {'fresnel'}, required | {'fresnel', 'link_budget'}):
        raise RequestValidationError('Provide both antenna heights and an Earth model.')
    for key in ('start_height_m', 'end_height_m'):
        height = model[key]
        if type(height) not in (int, float) or not 0 <= height <= 1000:
            raise RequestValidationError('Antenna heights must be from 0 to 1000 m above local ground.')
    if model['earth_model'] not in ('geometric', 'standard_refraction'):
        raise RequestValidationError('Choose geometric Earth or standard 4/3 effective Earth radius.')
    if 'fresnel' in model:
        fresnel = model['fresnel']
        if not isinstance(fresnel, dict) or set(fresnel) != {'frequency_mhz'}:
            raise RequestValidationError('Provide a Fresnel frequency in MHz.')
        frequency = fresnel['frequency_mhz']
        if type(frequency) not in (int, float) or not 0.1 <= frequency <= 100_000:
            raise RequestValidationError('Fresnel frequency must be from 0.1 to 100000 MHz.')
    if 'link_budget' in model:
        budget = model['link_budget']
        if not isinstance(budget, dict) or set(budget) != set(LINK_BOUNDS):
            raise RequestValidationError('Provide all seven link budget inputs.')
        for key, (low, high) in LINK_BOUNDS.items():
            value = budget[key]
            if type(value) not in (int, float) or not low <= value <= high:
                raise RequestValidationError(f'{key} must be a number from {low} to {high}.')
    if len(points) < 3:
        raise RequestValidationError('Line-of-sight analysis requires at least 3 samples.')
    return distance, points, model


def add_line_of_sight(profile, distance, model):
    """Sampled effective-Earth-radius approximation, not a propagation guarantee.

    Work in a flattened ground-height frame: add parabolic curvature bulge
    d1*d2/(2*k*R) to each terrain sample; compare with interpolated antenna
    elevations. This is an approximation, not an atmospheric measurement.
    """
    samples = profile['samples']
    k = 1.0 if model['earth_model'] == 'geometric' else 4 / 3
    a, b = samples[0]['elevation_m'], samples[-1]['elevation_m']
    endpoints_known = a is not None and b is not None
    start = a + model['start_height_m'] if a is not None else None
    end = b + model['end_height_m'] if b is not None else None
    minimum = None
    obstructed = 0
    for i, p in enumerate(samples):
        f = i / (len(samples) - 1)
        bulge = distance * distance * f * (1 - f) / (2 * k * EARTH_RADIUS_M)
        ground = p['elevation_m']
        terrain = ground + bulge if ground is not None else None
        ray = start + (end - start) * f if endpoints_known else None
        clearance = ray - terrain if ray is not None and terrain is not None else None
        p.update(curvature_bulge_m=round(bulge, 3), adjusted_elevation_m=terrain,
                 ray_elevation_m=ray, clearance_m=clearance)
        if 0 < i < len(samples) - 1 and clearance is not None:
            obstructed += clearance <= 0
            if minimum is None or clearance < minimum['clearance_m']:
                minimum = {'distance_m': p['distance_m'], 'clearance_m': clearance}
    complete = profile['status'] == 'complete_samples'
    status = ('unknown' if not endpoints_known else 'obstructed_samples' if obstructed
              else 'clear_samples' if complete else 'unknown')
    profile['line_of_sight_evaluated'] = endpoints_known and minimum is not None
    profile['line_of_sight'] = {
        **model, 'effective_earth_radius_factor': k,
        'method': 'Parabolic effective-Earth-radius curvature approximation',
        'status': status, 'complete_samples': complete,
        'start_antenna_elevation_m': start, 'end_antenna_elevation_m': end,
        'minimum_interior_clearance': minimum, 'obstructed_interior_samples': obstructed,
        'interior_sample_count': len(samples) - 2,
        'available_interior_samples': sum(p['elevation_m'] is not None for p in samples[1:-1]),
        'rf_measured': False,
    }
    if 'fresnel' in model:
        add_fresnel(profile, distance, model['fresnel']['frequency_mhz'])
    if 'link_budget' in model:
        add_link_budget(profile, distance, model['link_budget'])
    return profile


def add_fresnel(profile, distance, frequency_mhz):
    """First-zone radius and lower 60% boundary in the same approximate LOS frame."""
    wavelength = LIGHT_SPEED_M_S / (frequency_mhz * 1_000_000)
    samples = profile['samples']
    minimum = None
    deficient = available = 0
    for i, p in enumerate(samples):
        f = i / (len(samples) - 1)
        radius = math.sqrt(wavelength * distance * f * (1 - f))
        ray, clearance = p['ray_elevation_m'], p['clearance_m']
        margin = clearance - FRESNEL_TARGET * radius if clearance is not None else None
        p.update(fresnel_radius_m=radius,
                 fresnel_target_lower_m=ray - FRESNEL_TARGET * radius if ray is not None else None,
                 fresnel_margin_m=margin)
        if radius > 0 and margin is not None:
            available += 1
            deficient += margin < 0
            if minimum is None or margin < minimum['margin_m']:
                minimum = {'distance_m': p['distance_m'], 'margin_m': margin,
                           'clearance_fraction': clearance / radius}
    count = len(samples) - 2
    profile['fresnel'] = {
        'frequency_mhz': frequency_mhz, 'wavelength_m': wavelength,
        'target_fraction': FRESNEL_TARGET, 'midpoint_radius_m': math.sqrt(wavelength * distance / 4),
        'status': 'below_target_samples' if deficient else 'meets_target_samples' if available == count else 'unknown',
        'minimum_interior_margin': minimum, 'below_target_interior_samples': deficient,
        'available_interior_samples': available, 'interior_sample_count': count,
        'method': 'First Fresnel zone paraxial approximation; vertical terrain comparison',
        'rf_measured': False,
    }


def add_link_budget(profile, distance, budget):
    """Free-space reference plus illustrative dominant sampled knife edge.

    P.526-16 section 4.1 eq. 31, not its full terrain propagation model.
    Only evaluate the edge scenario with complete samples and approximate
    paraxial geometry. Extra losses are user assumptions, not inferred.
    """
    wavelength = profile['fresnel']['wavelength_m']
    fspl = 20 * math.log10(4 * math.pi * distance / wavelength)
    eirp = budget['tx_power_dbm'] + budget['tx_gain_dbi'] - budget['tx_loss_db']
    reference = eirp + budget['rx_gain_dbi'] - budget['rx_loss_db'] - budget['extra_loss_db'] - fspl
    sensitivity = budget['sensitivity_dbm']
    samples = profile['samples']
    edge = None
    edge_status = 'unknown_terrain'
    # Engineering screening heuristics, not an ITU applicability certification.
    if profile['fresnel']['available_interior_samples'] == len(samples) - 2:
        leg = distance / (len(samples) - 1)
        if leg < 10 * wavelength or any(
                abs(p['clearance_m']) > 0.1 * min(i * leg, distance - i * leg)
                for i, p in enumerate(samples[1:-1], 1)):
            edge_status = 'outside_approximation'
        else:
            edge = max(samples[1:-1], key=lambda p: -p['clearance_m'] / p['fresnel_radius_m'])
            edge_status = 'modeled_samples'
    loss = None
    dominant = None
    if edge is not None:
        v = -math.sqrt(2) * edge['clearance_m'] / edge['fresnel_radius_m']
        loss = 0.0 if v <= -0.78 else max(0.0, 6.9 + 20 * math.log10(math.hypot(v - 0.1, 1) + v - 0.1))
        dominant = {'distance_m': edge['distance_m'], 'v': v}
    profile['link_budget'] = {
        'inputs': dict(budget), 'frequency_mhz': profile['fresnel']['frequency_mhz'],
        'free_space_path_loss_db': fspl, 'eirp_dbm': eirp,
        'reference_received_dbm': reference, 'reference_margin_db': reference - sensitivity,
        'reference_status': 'outside_approximation' if distance < 10 * wavelength else 'modeled_reference',
        'edge_status': edge_status, 'dominant_sample': dominant, 'single_edge_loss_db': loss,
        'single_edge_path_loss_db': fspl + loss if loss is not None else None,
        'single_edge_received_dbm': reference - loss if loss is not None else None,
        'single_edge_margin_db': reference - loss - sensitivity if loss is not None else None,
        'method': 'Free-space great-circle-distance reference; optional dominant sampled single knife-edge scenario (ITU-R P.526-16 eq. 31)',
        'rf_measured': False,
    }


COVERAGE_BEARINGS = tuple(range(0, 360, 30))
COVERAGE_RINGS = 3
MAX_COVERAGE_SAMPLES = 101


def coverage_request(body):
    """Validate and expand a bounded radial survey; end defines radius only."""
    if body.get('coverage') is not True:
        raise RequestValidationError('Coverage must be explicitly requested with true.')
    distance, points, model = profile_request({k: v for k, v in body.items() if k != 'coverage'})
    if not 1000 <= distance <= 50_000 or not 3 <= len(points) <= MAX_COVERAGE_SAMPLES:
        raise RequestValidationError('Coverage requires a radius of 1–50 km and 3–101 samples per path.')
    if model is None or 'link_budget' not in model:
        raise RequestValidationError('Coverage requires antenna, frequency and link budget assumptions.')
    center = points[0][1:]
    lon, lat = map(math.radians, center)
    paths = []
    for ring in range(1, COVERAGE_RINGS + 1):
        radius = distance * ring / COVERAGE_RINGS
        angle = radius / EARTH_RADIUS_M
        for bearing in COVERAGE_BEARINGS:
            heading = math.radians(bearing)
            lat2 = math.asin(max(-1., min(1., math.sin(lat)*math.cos(angle) + math.cos(lat)*math.sin(angle)*math.cos(heading))))
            lon2 = lon + math.atan2(math.sin(heading)*math.sin(angle)*math.cos(lat), math.cos(angle)-math.sin(lat)*math.sin(lat2))
            end = [(math.degrees(lon2)+180) % 360 - 180, math.degrees(lat2)]
            d, pts = path_points({'start': list(center), 'end': end, 'sample_count': len(points)})
            paths.append((ring, bearing, d, pts))
    return center, distance, model, paths


def coverage_report(folder: Path, center, distance, model, paths):
    """Independent point-to-point estimates; never interpolate an area verdict."""
    results = []
    counts = {'at_or_above_sensitivity': 0, 'below_sensitivity': 0, 'unknown': 0}
    for ring, bearing, d, pts in paths:
        profile = add_line_of_sight(terrain_profile(folder, d, pts), d, model)
        budget = profile['link_budget']
        margin = budget['single_edge_margin_db']
        status = 'unknown' if budget['edge_status'] != 'modeled_samples' or margin is None else (
            'at_or_above_sensitivity' if margin >= 0 else 'below_sensitivity')
        counts[status] += 1
        results.append({'ring': ring, 'bearing_deg': bearing, 'distance_m': round(d, 3),
                        'longitude': pts[-1][1], 'latitude': pts[-1][2], 'status': status,
                        'edge_status': budget['edge_status'], 'margin_db': margin if status != 'unknown' else None,
                        'received_dbm': budget['single_edge_received_dbm'] if status != 'unknown' else None,
                        'available_points': profile['available_points'], 'sample_count': len(pts),
                        'line_of_sight_status': profile['line_of_sight']['status']})
    return {'kind': 'modeled_coverage_samples', 'center': list(center), 'radius_m': round(distance, 3),
            'rings': COVERAGE_RINGS, 'bearings': list(COVERAGE_BEARINGS), 'points': results,
            'counts': counts, 'assumptions': model, 'rf_measured': False, 'saved': False, 'online': False,
            'source': 'Operator-imported SRTM-compatible HGT terrain (unverified provenance)',
            'source_verified': False, 'method': 'Independent sampled dominant single-edge scenarios; no area interpolation'}
