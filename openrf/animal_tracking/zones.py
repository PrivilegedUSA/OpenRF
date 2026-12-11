"""Private operator-defined safe zones. Geometry only; no containment or alerts."""
import json
import math
import unicodedata
from ..request_errors import RequestValidationError
from ..storage import now_iso

LIMIT = 64
VERTICES = 64
EARTH_RADIUS_M = 6371008.8


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS animal_safe_zones (
        id INTEGER PRIMARY KEY AUTOINCREMENT, revision INTEGER NOT NULL DEFAULT 1,
        name TEXT NOT NULL, shape_json TEXT NOT NULL, updated_at_utc TEXT NOT NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS animal_safe_zone_members (
        zone_id INTEGER NOT NULL REFERENCES animal_safe_zones(id) ON DELETE CASCADE,
        animal_id INTEGER NOT NULL REFERENCES animal_profiles(id) ON DELETE CASCADE,
        PRIMARY KEY(zone_id,animal_id))''')


def _fail(message):
    raise RequestValidationError(message)


def _number(value, lo, hi):
    if type(value) not in (int, float) or not lo <= value <= hi:
        _fail('Coordinate or radius outside supported range.')
    return float(value)


def _point(value):
    if not isinstance(value, list) or len(value) != 2:
        _fail('Use longitude, latitude coordinate pairs.')
    return [_number(value[0], -180, 180), _number(value[1], -85, 85)]


def _cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def _intersects(a, b, c, d):
    def on(p, q, r):
        return (min(p[0], q[0]) <= r[0] <= max(p[0], q[0]) and
                min(p[1], q[1]) <= r[1] <= max(p[1], q[1]))
    x, y, z, w = _cross(a,b,c), _cross(a,b,d), _cross(c,d,a), _cross(c,d,b)
    return ((x*y < 0 and z*w < 0) or (x == 0 and on(a,b,c)) or
            (y == 0 and on(a,b,d)) or (z == 0 and on(c,d,a)) or (w == 0 and on(c,d,b)))


def geometry(shape):
    """Normalize bounded geometry and derive a closed display ring (lon, lat)."""
    if not isinstance(shape, dict):
        _fail('Enter a circle or polygon.')
    if shape.get('type') == 'circle' and set(shape) == {'type','center','radius_m'}:
        center = _point(shape['center'])
        radius = _number(shape['radius_m'], 5, 100000)
        lon, lat = map(math.radians, center)
        delta = radius/EARTH_RADIUS_M
        ring = []
        for i in range(96):
            bearing = -2*math.pi*i/96
            phi = math.asin(math.sin(lat)*math.cos(delta)+math.cos(lat)*math.sin(delta)*math.cos(bearing))
            lam = lon + math.atan2(math.sin(bearing)*math.sin(delta)*math.cos(lat), math.cos(delta)-math.sin(lat)*math.sin(phi))
            ring.append(_point([math.degrees(lam), math.degrees(phi)]))
        clean = dict(type='circle',center=center,radius_m=radius)
    elif shape.get('type') == 'polygon' and set(shape) == {'type','vertices'}:
        vertices = shape['vertices']
        if not isinstance(vertices, list) or not 3 <= len(vertices) <= VERTICES:
            _fail('Use 3–64 distinct polygon vertices, without repeating the first.')
        ring = [_point(p) for p in vertices]
        if len(set(map(tuple,ring))) != len(ring):
            _fail('Polygon vertices must be distinct.')
        n = len(ring)
        for i in range(n):
            if _cross(ring[i-1],ring[i],ring[(i+1)%n]) == 0:
                _fail('Remove redundant collinear or overlapping polygon vertices.')
            for j in range(i+1,n):
                if j == i+1 or (i == 0 and j == n-1):
                    continue
                if _intersects(ring[i],ring[(i+1)%n],ring[j],ring[(j+1)%n]):
                    _fail('Polygon edges must not cross or touch.')
        clean = dict(type='polygon',vertices=ring[:])
    else:
        _fail('Invalid safe-zone shape or fields.')
    if max(p[0] for p in ring)-min(p[0] for p in ring) >= 180:
        _fail('Safe zones crossing the antimeridian are not supported.')
    return clean, ring + [ring[0]]


def listing(db):
    result = []
    for row in db.execute('SELECT * FROM animal_safe_zones ORDER BY id DESC LIMIT ?', (LIMIT,)):
        shape, ring = geometry(json.loads(row['shape_json']))
        members = [r[0] for r in db.execute('SELECT animal_id FROM animal_safe_zone_members WHERE zone_id=? ORDER BY animal_id', (row['id'],))]
        result.append(dict(id=row['id'], revision=row['revision'], name=row['name'], shape=shape,
                           ring=ring, animal_ids=members, updated_at_utc=row['updated_at_utc']))
    return result


def change(repo, body):
    base = {'action','confirm'}
    identity = {'id','revision'}
    fields = {'name','shape','animal_ids'}
    if not isinstance(body, dict) or body.get('confirm') is not True:
        _fail('Confirm the private safe-zone change.')
    action = body.get('action')
    if (action == 'create' and set(body) == base|fields or
            action == 'update' and set(body) == base|fields|identity):
        name = body['name']
        if not isinstance(name,str) or not name.strip() or len(name)>80 or any(unicodedata.category(c).startswith('C') for c in name):
            _fail('Enter a safe-zone name of up to 80 plain-text characters.')
        shape, _ = geometry(body['shape'])
        members = body['animal_ids']
        if not isinstance(members,list) or len(members)>128 or any(type(v) is not int or not 1 <= v < 2**53-1 for v in members) or len(set(members)) != len(members):
            _fail('Select distinct saved animals.')
        values = (name.strip(),json.dumps(shape,allow_nan=False),now_iso())
    elif action != 'delete' or set(body) != base|identity:
        _fail('Invalid safe-zone operation or fields.')
    if action != 'create':
        ident, revision = body['id'],body['revision']
        if any(type(v) is not int or not 1 <= v < 2**53-1 for v in (ident,revision)):
            _fail('Invalid safe-zone identity or revision.')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if action == 'delete':
            if db.execute('DELETE FROM animal_safe_zones WHERE id=? AND revision=?',(ident,revision)).rowcount != 1:
                _fail('Safe zone changed or missing; refresh before retrying.')
        else:
            known = {r[0] for r in db.execute('SELECT id FROM animal_profiles')}
            if not set(members) <= known:
                _fail('An assigned animal no longer exists; refresh before retrying.')
            if action == 'create':
                if db.execute('SELECT count(*) FROM animal_safe_zones').fetchone()[0] >= LIMIT:
                    _fail('Safe-zone limit reached.')
                ident = db.execute('INSERT INTO animal_safe_zones(name,shape_json,updated_at_utc) VALUES(?,?,?)',values).lastrowid
            elif db.execute('UPDATE animal_safe_zones SET name=?,shape_json=?,updated_at_utc=?,revision=revision+1 WHERE id=? AND revision=?',(*values,ident,revision)).rowcount != 1:
                _fail('Safe zone changed or missing; refresh before retrying.')
            db.execute('DELETE FROM animal_safe_zone_members WHERE zone_id=?',(ident,))
            db.executemany('INSERT INTO animal_safe_zone_members(zone_id,animal_id) VALUES(?,?)',[(ident,v) for v in members])
        return dict(kind='OPENRF_ANIMAL_SAFE_ZONES',schema_version=1,zones=listing(db))
