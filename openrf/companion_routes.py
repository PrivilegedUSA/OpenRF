"""Validate a selected unverified shared GPX snapshot for local offline use."""
from datetime import datetime, timezone
import re

from .companion_trust import CompanionError
from .offline_trails import MAX_POINTS, MAX_SEGMENTS, _meters
from .shared_route_revision import route_revision

REVISION = re.compile(r'[0-9a-f]{64}')
ID = re.compile(r'[0-9a-f]{32}')
ROUTE_KEYS = {'name', 'attribution', 'source', 'shared_at', 'point_count',
              'distance_m', 'bounds', 'segments'}
SOURCE = 'USER_IMPORTED_GPX_UNVERIFIED'


def validate_event_id(event_id):
    if not isinstance(event_id, str) or not ID.fullmatch(event_id):
        raise CompanionError('Invalid shared hike event identifier')
    return event_id


def _label(value, limit):
    if (not isinstance(value, str) or not 1 <= len(value) <= limit or
            not value.isprintable() or value.strip() != value):
        raise CompanionError('Invalid shared route label')
    try:
        value.encode('utf-8')
    except UnicodeError:
        raise CompanionError('Invalid shared route label') from None


def _coordinates(pair):
    return (isinstance(pair, list) and len(pair) == 2
            and type(pair[0]) in (int, float) and -180 <= pair[0] <= 180
            and type(pair[1]) in (int, float) and -90 <= pair[1] <= 90)


def validate_shared(value):
    """Validate the entire fixed record and independently recompute geometry metadata.

    Preserve segment gaps and exact canonical server data; reject rather than
    repair malformed or oversized routes. Never interpret as a location fix.
    """
    if (not isinstance(value, dict) or set(value) != {'event_id', 'revision', 'route'}
            or not isinstance(value['revision'], str) or not REVISION.fullmatch(value['revision'])):
        raise CompanionError('Invalid shared route cache record')
    validate_event_id(value['event_id'])
    route = value['route']
    if not isinstance(route, dict) or set(route) != ROUTE_KEYS or route['source'] != SOURCE:
        raise CompanionError('Invalid shared route schema or source')
    _label(route['name'], 100)
    _label(route['attribution'], 240)
    try:
        stamp = route['shared_at']
        if not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00', stamp):
            raise ValueError
        if datetime.fromisoformat(stamp).astimezone(timezone.utc).isoformat(timespec='seconds') != stamp:
            raise ValueError
    except (ValueError, OverflowError):
        raise CompanionError('Invalid shared route timestamp') from None
    groups = route['segments']
    if not isinstance(groups, list) or not 1 <= len(groups) <= MAX_SEGMENTS:
        raise CompanionError('Invalid shared route segment count')
    points = []
    for group in groups:
        if not isinstance(group, list) or len(group) < 2 or len(points)+len(group) > MAX_POINTS:
            raise CompanionError('Invalid shared route point count')
        if any(not _coordinates(point) or any(round(v, 7) != v for v in point) for point in group):
            raise CompanionError('Invalid shared route coordinates')
        points.extend(group)
    bounds = route['bounds']
    if (not isinstance(bounds, list) or len(bounds) != 4
            or not _coordinates(bounds[:2]) or not _coordinates(bounds[2:])
            or bounds != [min(p[0] for p in points), min(p[1] for p in points),
                          max(p[0] for p in points), max(p[1] for p in points)]
            or type(route['point_count']) is not int or route['point_count'] != len(points)
            or type(route['distance_m']) is not int or route['distance_m'] !=
            round(sum(_meters(a, b) for group in groups for a, b in zip(group, group[1:])))):
        raise CompanionError('Shared route geometry metadata mismatch')
    if route_revision(route) != value['revision']:
        raise CompanionError('Shared route revision does not match geometry')
    return value


def selected_revision(raw_events, projected_events, event_id):
    """Read the opaque revision only for this eligible, explicitly selected hike."""
    match = next((event for event in projected_events if event['id'] == event_id), None)
    if match is None or match['route'] is None:
        return None
    raw = next(event for event in raw_events if event['id'] == event_id)['route']
    revision = raw.get('revision')
    if not isinstance(revision, str) or not REVISION.fullmatch(revision):
        raise CompanionError('Base does not provide a valid shared route revision; update base')
    return revision


def match_event(shared, events):
    event = next((item for item in events if item['id'] == shared['event_id']), None)
    route = shared['route']
    if (event is None or event['route'] is None or
            event['route'] != {key: route[key] for key in ('name', 'attribution', 'source')}):
        raise CompanionError('Cached route is not linked to an eligible hike')
