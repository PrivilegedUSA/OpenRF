"""Manual selective exchange with RoamRF v0.1.25's v5 profile-store JSON.

Imported metadata is not receiver evidence. Never import retained fixes into live state.
"""
import hashlib
import json
import math
import re
import uuid
from ..request_errors import RequestValidationError
from ..storage import now_iso
from . import profiles, zones, direct_wifi

MAX_BYTES = 2 * 1024 * 1024


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS animal_exchange_receipts (
        source_id TEXT PRIMARY KEY, imported_at_utc TEXT NOT NULL)''')


def fail(message):
    raise RequestValidationError(message)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail('Duplicate JSON field.')
        result[key] = value
    return result


def invalid_constant(value):
    fail('Nonfinite JSON number.')


def ident(value):
    try:
        if not isinstance(value, str) or str(uuid.UUID(value)) != value:
            raise ValueError
    except ValueError:
        fail('Invalid RoamRF profile or zone UUID.')
    return value


def array(value, limit):
    if not isinstance(value, list) or len(value) > limit:
        fail('Invalid or oversized RoamRF list.')
    return value


def obj(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys.split()):
        fail('Unsupported RoamRF object fields.')
    return value


def text(value, limit):
    value = profiles._text(value, limit, True)
    if len(value.encode('utf-16-le')) // 2 > limit:
        fail('Text exceeds RoamRF length limit.')
    return value


def compatible_polygon(points):
    # RoamRF additionally evaluates edges in a Mercator plane and limits extent.
    if (len(points)>32 or any(abs(x)>=180 or abs(y)>=85 for x,y in points) or
            any(max(p[i] for p in points)-min(p[i] for p in points)>1 for i in (0,1))):
        fail('Polygon exceeds RoamRF coordinate or extent limits.')
    projected = [(x, math.degrees(math.asinh(math.tan(math.radians(y))))) for x,y in points]
    n = len(points)
    eps = 1e-12
    def on(a,b,c):
        return abs(zones._cross(a,b,c))<=eps and all(min(a[i],b[i])-eps<=c[i]<=max(a[i],b[i])+eps for i in (0,1))
    for i in range(n):
        j=(i+1)%n
        x,y=points[i]; xx,yy=points[j]
        dlat=math.radians(yy-y); dlon=math.radians(xx-x)
        h=math.sin(dlat/2)**2+math.cos(math.radians(y))*math.cos(math.radians(yy))*math.sin(dlon/2)**2
        if 2*zones.EARTH_RADIUS_M*math.asin(min(1,math.sqrt(h)))<1 or abs(zones._cross(projected[i],projected[j],projected[(j+1)%n]))<=eps:
            fail('Polygon has a short or redundant edge for RoamRF.')
        for k in range(i+1,n):
            m=(k+1)%n
            if j==k or m==i:
                continue
            a,b,c,d=projected[i],projected[j],projected[k],projected[m]
            if zones._intersects(a,b,c,d) or on(a,b,c) or on(a,b,d) or on(c,d,a) or on(c,d,b):
                fail('Polygon edges touch or cross in RoamRF projection.')


def zone(value, shared=False):
    obj(value, 'name lat lon radiusMeters vertices' + (' id' if shared else ''))
    name = text(value['name'], 48)
    vertices = array(value['vertices'], 32)
    center = zones._point([value['lon'], value['lat']])
    radius = value['radiusMeters']
    if type(radius) is not int:
        fail('Invalid RoamRF radius.')
    if vertices:
        points = [[p['lon'], p['lat']] for p in (obj(v, 'lat lon') for v in vertices)]
        if radius != 0 or center != points[0]:
            fail('Invalid RoamRF polygon center or radius.')
        shape = dict(type='polygon', vertices=points)
    else:
        if not 25 <= radius <= 50000:
            fail('Unsupported RoamRF circle radius.')
        shape = dict(type='circle', center=center, radius_m=radius)
    clean, _ = zones.geometry(shape)
    if vertices:
        compatible_polygon(clean['vertices'])
    return dict(name=name, shape=clean, members=[])


def decode(raw, scope):
    if not isinstance(raw, str) or len(raw.encode('utf-8', errors='replace')) > MAX_BYTES:
        fail('RoamRF JSON must be at most 2 MiB.')
    try:
        root = json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=invalid_constant)
    except (ValueError, RecursionError):
        fail('Invalid RoamRF JSON.')
    obj(root, 'version profiles sharedZones retainedFixes autoRetain')
    if type(root['version']) is not int or root['version'] != 5 or type(root['autoRetain']) is not bool:
        fail('Only RoamRF profile-store version 5 is supported.')
    shared = {}
    for item in array(root['sharedZones'], 100):
        z = zone(item, True)
        key = ident(item['id'])
        if key in shared or any(x['name'].casefold() == z['name'].casefold() for x in shared.values()):
            fail('Duplicate shared zone.')
        shared[key] = z
    all_zones = list(shared.values())
    animals = []
    ids, names, collars = set(), set(), set()
    for item in array(root['profiles'], 100):
        obj(item, 'id name species collar safeZones')
        key = ident(item['id'])
        name, species = text(item['name'], 64), text(item['species'], 40)
        collar = item['collar']
        if collar is not None:
            if not isinstance(collar, str):
                fail('Invalid collar node ID.')
            if not collar.startswith('!'):
                collar = '!' + collar
            if not scope or scope in direct_wifi.UUID_SCOPES:
                fail('Specify the destination Meshtastic receiver scope for assigned collars.')
            _, collar = profiles._assignment(dict(receiver_scope=scope, collar_id=collar))
        if key in ids or name.casefold() in names or (collar is not None and collar in collars):
            fail('Duplicate source profile, name or collar.')
        ids.add(key); names.add(name.casefold())
        if collar is not None:
            collars.add(collar)
        animals.append(dict(id=key, name=name, species=species, collar=collar))
        zone_names = set()
        for item_zone in array(item['safeZones'], 8):
            if isinstance(item_zone, dict) and set(item_zone) == {'sharedId'}:
                z = shared.get(ident(item_zone['sharedId']))
                if z is None:
                    fail('Missing shared zone reference.')
            else:
                z = zone(item_zone)
                all_zones.append(z)
            if z['name'].casefold() in zone_names:
                fail('Duplicate safe-zone name for an animal.')
            zone_names.add(z['name'].casefold())
            z['members'].append(key)
    retained = array(root['retainedFixes'], 100)
    # Deliberately do not parse or ingest any coordinates from the retained-fix store.
    return animals, all_zones, len(retained)


def _plan(db, raw, scope):
    animals, area, omitted = decode(raw, scope)
    local = list(db.execute('SELECT id,name FROM animal_profiles'))
    names = {r['name'].casefold() for r in local}
    assigned = {r[0] for r in db.execute('SELECT collar_id FROM animal_collar_assignments WHERE retired_at_utc IS NULL')}
    receipts = {r[0] for r in db.execute('SELECT source_id FROM animal_exchange_receipts')}
    local_zones = {r[0].casefold() for r in db.execute('SELECT name FROM animal_safe_zones')}
    conflicts = []
    for a in animals:
        if a['id'] in receipts or a['name'].casefold() in names or a['collar'] in assigned:
            conflicts.append('Existing or previously imported animal: ' + a['name'])
    for z in area:
        if z['name'].casefold() in local_zones:
            conflicts.append('Existing safe-zone name: ' + z['name'])
    if (len(local)+len(animals)>profiles.LIMIT or len(receipts)+len(animals)>4096 or
            len(area)+db.execute('SELECT count(*) FROM animal_safe_zones').fetchone()[0]>zones.LIMIT or
            sum(a['collar'] is not None for a in animals)+db.execute('SELECT count(*) FROM animal_collar_assignments').fetchone()[0]>profiles.ASSIGNMENT_LIMIT):
        conflicts.append('Local profile, assignment, receipt or zone limit would be exceeded.')
    preview = dict(kind='OPENRF_ROAMRF_PREVIEW', animals=animals, zones=area,
                   retained_fixes_omitted=omitted, conflicts=conflicts, receiver_scope=scope)
    digest = hashlib.sha256(json.dumps([raw, preview], sort_keys=True, ensure_ascii=True).encode()).hexdigest()
    preview['digest'] = digest
    return preview


def operate(repo, body):
    if not isinstance(body, dict):
        fail('Invalid exchange request.')
    action = body.get('action')
    if action == 'export' and set(body) == {'action','confirm'} and body['confirm'] is True:
        with repo._connect() as db:
            db.execute('BEGIN')
            return export(db)
    expected = {'action','raw','receiver_scope'} | ({'digest','confirm'} if action == 'import' else set())
    if action not in ('preview','import') or set(body) != expected or (action == 'import' and body['confirm'] is not True):
        fail('Review and explicitly confirm the private exchange.')
    scope = body['receiver_scope']
    if scope != '':
        if not isinstance(scope,str) or not re.fullmatch(r'meshtastic-[0-9a-f]{8}',scope) or int(scope[11:],16) in (0,0xffffffff):
            fail('Enter the connected receiver scope, for example meshtastic-a1b2c3d4.')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE' if action == 'import' else 'BEGIN')
        preview = _plan(db, body['raw'], scope)
        if action == 'preview':
            return preview
        if preview['conflicts'] or body['digest'] != preview['digest']:
            fail('Import conflicts or preview changed. No records imported; review again.')
        stamp = now_iso()
        ids = {}
        for a in preview['animals']:
            aid = db.execute('INSERT INTO animal_profiles(name,species,notes,updated_at_utc) VALUES(?,?,?,?)',
                             (a['name'], a['species'], '', stamp)).lastrowid
            ids[a['id']] = aid
            db.execute('INSERT INTO animal_exchange_receipts VALUES(?,?)', (a['id'], stamp))
            if a['collar']:
                db.execute('INSERT INTO animal_collar_assignments(animal_id,receiver_scope,collar_id,assigned_at_utc) VALUES(?,?,?,?)',
                           (aid, scope, a['collar'], stamp))
        for z in preview['zones']:
            zid = db.execute('INSERT INTO animal_safe_zones(name,shape_json,updated_at_utc) VALUES(?,?,?)',
                             (z['name'], json.dumps(z['shape'], allow_nan=False), stamp)).lastrowid
            db.executemany('INSERT INTO animal_safe_zone_members VALUES(?,?)', [(zid, ids[a]) for a in z['members']])
        return dict(kind='OPENRF_ROAMRF_IMPORTED', animals=len(ids), zones=len(preview['zones']), retained_fixes_omitted=preview['retained_fixes_omitted'])


def export(db):
    """Produce compatible metadata; fail rather than silently alter geometry."""
    rows = list(db.execute('''SELECT p.*, a.receiver_scope,a.collar_id FROM animal_profiles p
        LEFT JOIN animal_collar_assignments a ON a.animal_id=p.id AND a.retired_at_utc IS NULL ORDER BY p.id'''))
    if len(rows)>100:
        fail('RoamRF supports at most 100 profiles.')
    animals = {}
    collars, names = set(), set()
    for r in rows:
        name, species = text(r['name'],64), text(r['species'],40)
        collar = r['collar_id']
        if r['receiver_scope'] in direct_wifi.UUID_SCOPES:
            collar = None
        if name.casefold() in names or (collar and collar in collars):
            fail('Resolve duplicate names or collar IDs before export.')
        names.add(name.casefold())
        if collar:
            collars.add(collar)
        animals[r['id']] = dict(id=str(uuid.uuid4()), name=name, species=species, collar=collar, safeZones=[])
    shared, zone_names = [], set()
    for z in zones.listing(db):
        name, shape = text(z['name'],48), z['shape']
        if name.casefold() in zone_names:
            fail('Resolve duplicate safe-zone names before export.')
        zone_names.add(name.casefold())
        key = str(uuid.uuid4())
        if shape['type']=='circle':
            if not 25<=shape['radius_m']<=50000 or not float(shape['radius_m']).is_integer():
                fail('RoamRF circles require integer radii of 25–50000 m.')
            lon, lat = shape['center']
            radius, vertices = int(shape['radius_m']), []
        else:
            compatible_polygon(shape['vertices'])
            lon, lat = shape['vertices'][0]
            radius, vertices = 0, [dict(lat=y,lon=x) for x,y in shape['vertices']]
        shared.append(dict(id=key,name=name,lat=lat,lon=lon,radiusMeters=radius,vertices=vertices))
        for aid in z['animal_ids']:
            animals[aid]['safeZones'].append(dict(sharedId=key))
            if len(animals[aid]['safeZones'])>8:
                fail('RoamRF supports at most eight zones per animal.')
    return dict(version=5, profiles=list(animals.values()), sharedZones=shared, retainedFixes=[], autoRetain=False)
