"""Evidence-limited, offline camera proximity reports for verified Valhalla roads.

A reported camera point is not a confirmed enforcement direction, operational
status, or road encounter. No browser/GNSS positions are persisted here.
"""
from __future__ import annotations
from .request_errors import RequestValidationError

import math
from . import camera_catalog
from .routing import local_route, RouteError, RouteUnavailable, route_preferences

RADIUS_M = 120
# A recorded camera bearing is the direction its lens points, not a verified
# enforcement lane or a known field of view. These generous angular limits
# only support a cautious *possible encounter* estimate.
VIEW_TOLERANCE_DEGREES = 80
APPROACH_TOLERANCE_DEGREES = 80
# Full per-route camera catalog for client-side approach checks. Still bounded,
# route-local and sourced from the private offline camera database. A truncated
# response explicitly marks alerts incomplete; no live GPS location is sent.
MAX_DISPLAY = 256
MAX_EXCLUSIONS = 8
MAX_CAMERA_ROUTE_ATTEMPTS = 4


def camera_types(values):
    if not isinstance(values, list) or not values or len(values) > 3 or any(type(x) is not str for x in values):
        raise RequestValidationError('Choose one or more camera categories.')
    chosen = set(values)
    if not chosen <= camera_catalog.TYPES:
        raise RequestValidationError('Unknown camera category.')
    return chosen


def _meters_to_segment(lat, lon, first, second):
    """Local projection over one short Valhalla edge; result in meters."""
    # Local-scale cosine correction is adequate for identifying *nearby* pins.
    lat_scale = 111195.0
    lon_scale = lat_scale * math.cos(math.radians(lat))
    x0, y0 = (first[0] - lon)*lon_scale, (first[1]-lat)*lat_scale
    x1, y1 = (second[0] - lon)*lon_scale, (second[1]-lat)*lat_scale
    dx, dy = x1-x0, y1-y0
    frac = min(1.0, max(0.0, -(x0*dx+y0*dy)/(dx*dx+dy*dy))) if dx*dx+dy*dy else 0.0
    return math.hypot(x0+frac*dx, y0+frac*dy)


_COMPASS = {point: index * 22.5 for index, point in enumerate(
    ('N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW',
     'W', 'WNW', 'NW', 'NNW'))}


def _angle(value):
    value = value.strip().upper().removesuffix('°').strip()
    if value in _COMPASS:
        return _COMPASS[value]
    try:
        bearing = float(value)
    except ValueError:
        return None
    return bearing % 360 if math.isfinite(bearing) and 0 <= bearing <= 360 else None


def _view_sector(value):
    """Interpret OSM camera:direction/direction as a lens heading or CW arc.

    Unknown, relative, or malformed directions must NEVER be interpreted as a
    reason to subtract a camera from a route's potential report count.
    """
    if not isinstance(value, str) or not value.strip():
        return None
    parts = value.strip().split('-')
    if len(parts) not in (1, 2):
        return None
    angles = [_angle(part) for part in parts]
    if any(angle is None for angle in angles):
        return None
    # OSM explicitly defines 0-360 as an unrestricted, full-circle arc.
    if len(parts) == 2 and parts[0].strip() in ('0', '0°') and parts[1].strip() in ('360', '360°'):
        return 0, 359.999
    if len(angles) == 1:
        return angles[0], angles[0]
    return angles[0], angles[1]


def _angle_distance(a, b):
    return abs((a - b + 180) % 360 - 180)


def _sector_contains(sector, heading, tolerance):
    start, end = sector
    arc = (end - start) % 360
    if arc >= 359:
        return True
    return ((heading - start) % 360 <= arc or
            _angle_distance(start, heading) <= tolerance or
            _angle_distance(end, heading) <= tolerance)


def _direction_matches_road(lat, lon, coords, sector, radius_m):
    """Whether a road has a plausible *approach* within the camera's view.

    Both travel direction and the road's position in front of the camera must
    fit the reported bearing. Position-only matching is insufficient for
    nearby roads, loops and opposite-direction travel. This does not establish
    lens reach, actual coverage or whether the camera is operating.
    """
    scale_lat = 111195.0
    scale_lon = scale_lat * math.cos(math.radians(lat))
    useful_heading = False
    for a, b in zip(coords, coords[1:]):
        x0, y0 = (a[0] - lon) * scale_lon, (a[1] - lat) * scale_lat
        x1, y1 = (b[0] - lon) * scale_lon, (b[1] - lat) * scale_lat
        if (min(x0, x1) > radius_m or max(x0, x1) < -radius_m or
                min(y0, y1) > radius_m or max(y0, y1) < -radius_m):
            continue
        dx, dy = x1 - x0, y1 - y0
        length2 = dx * dx + dy * dy
        if length2 < 9:  # Ignore tiny/jittering edges as a heading source.
            continue
        nearest = min(1.0, max(0.0, -(x0 * dx + y0 * dy) / length2))
        if math.hypot(x0 + nearest * dx, y0 + nearest * dy) > radius_m:
            continue
        useful_heading = True
        incoming = (math.degrees(math.atan2(dx, dy)) + 180) % 360
        if not _sector_contains(sector, incoming, APPROACH_TOLERANCE_DEGREES):
            continue
        length = math.sqrt(length2)
        for along_m in (-90, -45, -20, 0, 20, 45, 90):
            fraction = min(1.0, max(0.0, nearest + along_m / length))
            east, north = x0 + fraction * dx, y0 + fraction * dy
            distance = math.hypot(east, north)
            if 10 <= distance <= radius_m and _sector_contains(
                sector, math.degrees(math.atan2(east, north)) % 360,
                VIEW_TOLERANCE_DEGREES):
                return True
    # If geometry is too sparse or degenerate to establish a heading, do not
    # discount a report just because a bearing exists in the catalog.
    return None if not useful_heading else False


def route_cameras(repo, route, types=None, *, radius_m=RADIUS_M):
    if route.get('type') != 'ROAD_ROUTE' or route.get('is_driving_route') is not True:
        raise RequestValidationError('Only actual Valhalla road routes can be compared.')
    coords = route.get('coordinates')
    if not isinstance(coords, list) or not 2 <= len(coords) <= 100000:
        raise RequestValidationError('A drivable route geometry is required.')
    chosen = set(camera_catalog.TYPES) if types is None else camera_types(types)
    if not 30 <= radius_m <= 300:
        raise RequestValidationError('Unsupported proximity radius.')
    pad = 0.01
    bbox = (max(-180,min(p[0] for p in coords)-pad), max(-90,min(p[1] for p in coords)-pad),
            min(180,max(p[0] for p in coords)+pad), min(90,max(p[1] for p in coords)+pad))
    # The area bounding box may include sites not actually near the road.
    # The browser receives only the nearest matches and bounded totals.
    result = camera_catalog.list_sites(repo,bbox,limit=1200)
    nearby = []
    proximity_count = 0
    not_direction_matched_count = 0
    unknown_direction_count = 0
    direction_matched_count = 0
    for entry in result['sites']:
        if entry['type'] not in chosen: continue
        lat,lon = entry['latitude'],entry['longitude']
        if not (math.isfinite(lat) and math.isfinite(lon)): continue
        best = float('inf')
        for a,b in zip(coords,coords[1:]):
            if lat < min(a[1],b[1])-.003 or lat > max(a[1],b[1])+.003 or lon < min(a[0],b[0])-.004 or lon > max(a[0],b[0])+.004:
                continue
            best = min(best,_meters_to_segment(lat,lon,a,b))
            if best < 4: break
        if best <= radius_m:
            proximity_count += 1
            bearing = _view_sector(entry.get('direction', ''))
            matched = (_direction_matches_road(lat, lon, coords, bearing, radius_m)
                       if bearing is not None else None)
            if matched is False:
                # A camera's mapped lens direction does NOT establish which
                # lanes/plates are captured. v0.2.111 incorrectly removed it
                # from count and could suppress route alternatives entirely.
                not_direction_matched_count += 1
            elif matched is None:
                unknown_direction_count += 1
            else:
                direction_matched_count += 1
            nearby.append({'id':str(entry['id']), 'type':entry['type'],'state':entry['state'],
                           'label':entry['label'],'latitude':lat,'longitude':lon,
                           'source':entry['source'],'distance_m':round(best),
                           'direction':entry.get('direction',''),
                           'direction_assessment':'orientation_match' if matched is True else
                                'not_direction_matched' if matched is False else 'unknown'})
    nearby.sort(key=lambda x: (x['distance_m'],x['type'],x['id']))
    return {'count':len(nearby), 'nearby_count':proximity_count,
            'not_direction_matched_count':not_direction_matched_count,
            'excluded_by_direction':0,  # Deprecated: directional guessing never subtracts nearby reports.
            'unknown_direction_count':unknown_direction_count,
            'direction_matched_count':direction_matched_count,
            'sites':nearby[:MAX_DISPLAY],
            'incomplete':bool(result['truncated'] or len(nearby)>MAX_DISPLAY),
            'radius_m':radius_m,'types':sorted(chosen),
            'notice':'All reported camera locations near the route remain counted. Lens-bearing estimates are supplemental, not proof of plate capture or a reason to discard reports. Coverage and activity are unverified.'}


def _road_distance_m(first, second):
    """Bounded local-scale geometry comparison; not a travel-time estimate."""
    mean_lat = math.radians((first[1] + second[1]) / 2)
    return math.hypot((second[0] - first[0]) * 111195 * math.cos(mean_lat),
                      (second[1] - first[1]) * 111195)


def _road_samples(route, *, intervals=128):
    """Uniform distance-along-road samples, independent of polyline density.

    Valhalla may add or remove intermediate shape points without changing the
    traveled road. Comparing only point count or reported miles/times would
    incorrectly show a duplicate route as an alternate.
    """
    coords = route.get('coordinates')
    if not isinstance(coords, list) or not 2 <= len(coords) <= 100000:
        return None
    if any(not isinstance(p, (list, tuple)) or len(p) != 2 or
           any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in p)
           for p in coords):
        return None
    lengths = [_road_distance_m(a, b) for a, b in zip(coords, coords[1:])]
    total = sum(lengths)
    if total < 1:
        return None
    samples = []
    edge, passed = 0, 0.0
    for index in range(intervals + 1):
        target = total * index / intervals
        while edge < len(lengths) - 1 and passed + lengths[edge] < target:
            passed += lengths[edge]
            edge += 1
        portion = min(1.0, max(0.0, (target - passed) / lengths[edge])) if lengths[edge] else 0.0
        a, b = coords[edge], coords[edge + 1]
        samples.append((a[0] + (b[0] - a[0]) * portion,
                        a[1] + (b[1] - a[1]) * portion))
    return samples


def materially_different_roads(main, alternate):
    """Only offer a second choice if its road geometry meaningfully diverges.

    Require at least three of 129 corresponding distance-based samples to be
    45 m apart. This rejects identical/re-densified paths and GPS-rounding
    noise without relying on rounded mileage, ETA or camera counts. It is a
    UI distinctness check, not a guarantee of route safety or accessibility.
    """
    main_points, other_points = _road_samples(main), _road_samples(alternate)
    if main_points is None or other_points is None:
        return False
    return sum(_road_distance_m(a, b) >= 45 for a, b in zip(main_points, other_points)) >= 3


def compare(repo, locations, types, *, router=local_route, options=None, mode='balanced'):
    """Evaluate normal and mapped-camera exclusion routes, with an opt-in priority.

    Maximum mode tries several bounded *different* exclusion sets and selects
    the option with the fewest nearby mapped camera reports, regardless of ETA
    or distance. Neither mode asserts actual camera coverage or safety.
    """
    if type(mode) is not str or mode not in {'balanced', 'maximum'}:
        raise RequestValidationError('Camera avoidance mode must be balanced or maximum.')
    chosen = camera_types(types)
    prefs = route_preferences(options)
    standard = router(locations, **({'options':options} if options is not None else {}))
    original = route_cameras(repo,standard,sorted(chosen))
    response = {'standard': standard, 'standard_cameras': original,
                'alternative':None,'alternative_cameras':None,
                'exclusions_used':0,'detail':'','mode':mode,'attempts':0,'preferred':'standard'}
    if len(locations)!=2:
        response['detail']='Camera-aware alternatives currently support a single destination without intermediate stops.'
        return response
    if original['incomplete']:
        response['detail']='Camera catalog was truncated; a reliable comparison is not available. Zoom or choose a shorter route.'
        return response
    if len(prefs['exclude_locations'])>=MAX_EXCLUSIONS:
        response['detail']='All available road exclusion slots are already used by your saved and trip-only roads.'
        return response
    if not original['count']:
        response['detail']='No selected camera reports were close to this road. That does not mean the route is camera-free.'
        return response
    start=(float(locations[0]['latitude']),float(locations[0]['longitude']))
    finish=(float(locations[-1]['latitude']),float(locations[-1]['longitude']))
    def approx_m(a,b):
        lat=(a[0]+b[0])/2
        return math.hypot((a[0]-b[0])*111195,(a[1]-b[1])*111195*math.cos(math.radians(lat)))
    def exclusions_for(*reports):
        points=[]
        for report in reports:
            for site in report.get('sites',[]):
                here=(site['latitude'],site['longitude'])
                if approx_m(here,start)<250 or approx_m(here,finish)<250:continue
                if any(approx_m(here,(q['latitude'],q['longitude']))<160 for q in points):continue
                points.append({'latitude':here[0],'longitude':here[1]})
                if len(points)>=MAX_EXCLUSIONS-len(prefs['exclude_locations']):return points
        return points

    current=original
    best=None
    first_different=None
    seen=set()
    failure=''
    for _ in range(MAX_CAMERA_ROUTE_ATTEMPTS if mode=='maximum' else 1):
        exclusions=exclusions_for(current,original)
        if not exclusions:break
        signature=tuple((round(p['latitude'],6),round(p['longitude'],6)) for p in exclusions)
        if signature in seen:break
        seen.add(signature)
        response['attempts']+=1
        try:
            extra={'options':options} if options is not None else {}
            alternate=router(locations,exclude_locations=exclusions,**extra)
            if not materially_different_roads(standard,alternate):
                failure='Valhalla returned the same or nearly the same road after the exclusions.'
                break
            report=route_cameras(repo,alternate,sorted(chosen))
        except (RouteError,RouteUnavailable,ValueError) as exc:
            failure=f'Valhalla could not find another valid detour; the normal route is unchanged: {exc}'
            break
        candidate=(alternate,report,len(exclusions))
        if first_different is None:first_different=candidate
        if not report['incomplete'] and (best is None or (
                report['count'],report['nearby_count'],alternate['distance_miles']) <
                (best[1]['count'],best[1]['nearby_count'],best[0]['distance_miles'])):
            best=candidate
        if mode!='maximum' or report['count']==0 or report['incomplete']:break
        current=report

    selected=best or first_different
    if not selected:
        response['detail']=failure or ('All mapped nearby cameras are near the start or destination; '
                                        'there are no usable exclusion points to try.')
        return response
    alternate,report,used=selected
    improved=not report['incomplete'] and report['count']<original['count']
    response.update(alternative=alternate,alternative_cameras=report,exclusions_used=used,
                    preferred='alternate' if improved and mode=='maximum' else 'standard',
                    detail=(f'{mode.capitalize()} camera priority: evaluated {response["attempts"]} exclusion request(s). '
                            + ('Fewer mapped cameras are near this alternate. ' if improved else
                               'No reduction in nearby mapped reports was found. ')
                            + 'No route is guaranteed free of cameras; road access and camera data may be incomplete.'
                            + (f' {failure}' if failure else '')))
    return response
