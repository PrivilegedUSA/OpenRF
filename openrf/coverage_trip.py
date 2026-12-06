"""Offline advisory state-pack selection for an existing planned route."""
from .request_errors import RequestValidationError
from functools import lru_cache
import json
import math
from pathlib import Path
from .coverage_downloads import NAMES

MAX_POINTS = 20000


def _bounds(points):
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def _overlap(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def _orient(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def _cross(a,b,c,d):
    if not _overlap(_bounds((a,b)), _bounds((c,d))):
        return False
    x,y = _orient(a,b,c), _orient(a,b,d)
    z,w = _orient(c,d,a), _orient(c,d,b)
    return min(x,y) <= 0 <= max(x,y) and min(z,w) <= 0 <= max(z,w)


def _inside(point, ring):
    x,y = point
    inside = False
    for a,b in zip(ring,ring[1:]):
        if (a[1]>y) != (b[1]>y) and x < (b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
            inside = not inside
    return inside


@lru_cache(maxsize=1)
def boundaries():
    raw = json.loads(Path(__file__).with_name('resources').joinpath('trip-state-boundaries.json').read_text())
    if set(raw) != set(NAMES):
        raise ValueError('Offline state boundary inventory incomplete')
    return {state: [(ring, _bounds(ring)) for ring in rings] for state,rings in raw.items()}


def route_states(points):
    if not isinstance(points,list) or not 2 <= len(points) <= MAX_POINTS:
        raise RequestValidationError(f'Use 2–{MAX_POINTS} route points; split longer routes into legs')
    for p in points:
        if (not isinstance(p,list) or len(p)!=2 or any(type(v) not in (int,float) or not -180<=v<=180 or not math.isfinite(v) for v in p)
                or not -180<=p[0]<=180 or not -90<=p[1]<=90):
            raise RequestValidationError('Invalid route coordinates; expected longitude, latitude')
    if any(abs(a[0]-b[0])>180 for a,b in zip(points,points[1:])):
        raise RequestValidationError('Dateline-crossing routes require separate legs')
    if all(p==points[0] for p in points):
        raise RequestValidationError('Plan a route with geographic movement first')
    route_bounds = _bounds(points)
    segments = [(a,b,_bounds((a,b))) for a,b in zip(points,points[1:])]
    found=[]
    for state,polys in boundaries().items():
        matched=False
        for ring,box in polys:
            if not _overlap(route_bounds,box): continue
            for a,b,bb in segments:
                if not _overlap(bb,box): continue
                if _inside(a,ring) or _inside(b,ring) or any(_cross(a,b,c,d) for c,d in zip(ring,ring[1:])):
                    matched=True;break
            if matched: break
        if matched: found.append(state)
    return sorted(found)


def trip_plan(points, inventory):
    states=route_states(points)
    chosen=[r for r in inventory['states'] if r['state'] in states]
    missing=[r for r in chosen if r['status']=='missing']
    ready=[r for r in missing if inventory['downloads_enabled'] and r.get('offer') and r['offer'].get('sha256') and r['offer'].get('download_bytes')==r['offer']['bytes']]
    return dict(states=chosen, missing_count=len(missing), ready_count=len(ready),
                active_count=sum(r['status']=='active' for r in chosen),
                review_count=sum(r['status'] not in ('missing','active') for r in chosen),
                download_bytes=sum(r['offer']['download_bytes'] for r in ready),
                free_bytes=inventory['free_bytes'], read_only=True, external_requests=False,
                approximate=True, warning='Generalized, expanded state boundaries may include neighboring states or miss small areas. Review selection. Installed packs do not guarantee usable service. No coverage outside the 50 states and DC is assessed.')
