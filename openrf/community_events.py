"""Bounded local group events and self-reported RSVPs, not location tracking."""
from contextlib import closing
from datetime import datetime, timezone
import re
import json
from xml.etree import ElementTree as ET
from .offline_trails import MAX_POINTS, MAX_SEGMENTS, _meters
import secrets
from .community import Community
from .community_media import Media
from .request_errors import RequestValidationError
from .shared_route_revision import route_revision

MAX_EVENTS = 32
MAX_RSVPS = 128
CHOICES = ('going', 'maybe', 'declined')


def text(value, limit):
    if not isinstance(value, str) or not value.isprintable() or not 1 <= len(value.strip()) <= limit:
        raise RequestValidationError('Invalid event text')
    try:
        value.encode('utf-8')
    except UnicodeError as exc:
        raise RequestValidationError('Invalid event text') from exc
    return value.strip()


def event_time(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)', value):
        raise RequestValidationError('Use a date and time with explicit UTC offset')
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(timezone.utc).isoformat(timespec='minutes')
    except (ValueError, OverflowError) as exc:
        raise RequestValidationError('Invalid event time') from exc


class Events:
    def __init__(self, community):
        self.community = community
        self.store = community.store
        with closing(self.store.connect()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS community_events (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL,
                start_utc TEXT NOT NULL, meeting TEXT NOT NULL, details TEXT NOT NULL,
                created_at TEXT NOT NULL, cancelled INTEGER NOT NULL DEFAULT 0)''')
            db.execute('''CREATE TABLE IF NOT EXISTS community_event_rsvps (
                event_id TEXT NOT NULL, participant_id TEXT NOT NULL, choice TEXT NOT NULL,
                PRIMARY KEY(event_id,participant_id))''')
            db.execute('''CREATE TABLE IF NOT EXISTS community_rsvp_revisions (
                event_id TEXT NOT NULL, participant_id TEXT NOT NULL, revision TEXT NOT NULL,
                PRIMARY KEY(event_id,participant_id))''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_rsvp_revision_event_cleanup AFTER DELETE ON community_events
                BEGIN DELETE FROM community_rsvp_revisions WHERE event_id=OLD.id; END''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_rsvp_revision_participant_cleanup AFTER DELETE ON guest_participants_v2
                BEGIN DELETE FROM community_rsvp_revisions WHERE participant_id=OLD.id; END''')
            db.execute('CREATE TABLE IF NOT EXISTS community_event_windows (event_id TEXT PRIMARY KEY)')
            db.execute('''CREATE TABLE IF NOT EXISTS community_event_checkins (
                event_id TEXT NOT NULL, participant_id TEXT NOT NULL,
                arrived_at TEXT NOT NULL, completed_at TEXT,
                PRIMARY KEY(event_id,participant_id))''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_event_checkin_cleanup AFTER DELETE ON community_events
                BEGIN DELETE FROM community_event_checkins WHERE event_id=OLD.id;
                DELETE FROM community_event_windows WHERE event_id=OLD.id; END''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_event_checkin_forget AFTER DELETE ON guest_participants_v2
                BEGIN DELETE FROM community_event_checkins WHERE participant_id=OLD.id; END''')
            db.execute('CREATE TABLE IF NOT EXISTS community_event_routes (event_id TEXT PRIMARY KEY, route_json TEXT NOT NULL)')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_event_route_cleanup AFTER DELETE ON community_events
                BEGIN DELETE FROM community_event_routes WHERE event_id=OLD.id; END''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_event_cleanup AFTER DELETE ON community_events
                BEGIN DELETE FROM community_event_rsvps WHERE event_id=OLD.id; END''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_event_forget AFTER DELETE ON guest_participants_v2
                BEGIN DELETE FROM community_event_rsvps WHERE participant_id=OLD.id; END''')

    def set_route(self, eid, trail):
        """Store only the explicitly selected geometry and public labels, not private IDs."""
        Media.validate_id(eid)
        name, attribution = text(trail['name'], 100), text(trail['attribution'], 240)
        segments = trail['segments']
        if not isinstance(segments, list) or not 1 <= len(segments) <= MAX_SEGMENTS:
            raise RequestValidationError('Invalid trail segments')
        points = []
        normalized = []
        for segment in segments:
            if not isinstance(segment, list) or len(segment) < 2 or len(points)+len(segment)>MAX_POINTS:
                raise RequestValidationError('Invalid trail point count')
            group = []
            for point in segment:
                if (not isinstance(point, list) or len(point)!=2 or
                    any(type(v) not in (int,float) for v in point) or
                    not -180 <= point[0] <= 180 or not -90 <= point[1] <= 90):
                    raise RequestValidationError('Invalid trail coordinates')
                group.append([round(v,7) for v in point])
            points.extend(group)
            normalized.append(group)
        route = dict(name=name, attribution=attribution, segments=normalized, point_count=len(points),
                     distance_m=round(sum(_meters(a,b) for group in normalized for a,b in zip(group,group[1:]))),
                     bounds=[min(p[0] for p in points),min(p[1] for p in points),max(p[0] for p in points),max(p[1] for p in points)],
                     source='USER_IMPORTED_GPX_UNVERIFIED', shared_at=Community.now())
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT kind,cancelled FROM community_events WHERE id=?',(eid,)).fetchone()
            if not row or row[0]!='hike' or row[1]:
                raise RequestValidationError('Only active hikes accept shared routes')
            db.execute('INSERT INTO community_event_routes VALUES (?,?) ON CONFLICT(event_id) DO UPDATE SET route_json=excluded.route_json',(eid,json.dumps(route,allow_nan=False,separators=(',',':'))))

    def route(self, eid, ident=None):
        Media.validate_id(eid)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN')
            if ident is not None and not self.community._allowed(db,ident):
                raise PermissionError('Community access required')
            row = db.execute('SELECT r.route_json,e.cancelled FROM community_event_routes r JOIN community_events e ON e.id=r.event_id WHERE e.id=?',(eid,)).fetchone()
            if not row or (ident is not None and row[1]):
                return None
            return json.loads(row[0])

    def remove_route(self, eid):
        Media.validate_id(eid)
        with closing(self.store.connect()) as db, db:
            if not db.execute('DELETE FROM community_event_routes WHERE event_id=?',(eid,)).rowcount:
                raise RequestValidationError('Shared route unavailable')

    @staticmethod
    def gpx(route):
        root=ET.Element('gpx', {'version':'1.1','creator':'OpenRF','xmlns':'http://www.topografix.com/GPX/1/1'})
        track=ET.SubElement(root,'trk')
        ET.SubElement(track,'name').text=route['name']
        ET.SubElement(track,'desc').text='Unverified shared route. Source: '+route['attribution']
        for group in route['segments']:
            segment=ET.SubElement(track,'trkseg')
            for lon,lat in group:
                ET.SubElement(segment,'trkpt',{'lat':str(lat),'lon':str(lon)})
        return ET.tostring(root,encoding='utf-8',xml_declaration=True)

    def create(self, value):
        if not isinstance(value, dict) or set(value) != {'title','kind','start','meeting','details'} or value['kind'] not in ('gathering','hike'):
            raise RequestValidationError('Invalid event')
        title, meeting = text(value['title'],80), text(value['meeting'],160)
        details = '' if value['details'] == '' else text(value['details'],500)
        start = event_time(value['start'])
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT count(*) FROM community_events').fetchone()[0] >= MAX_EVENTS:
                raise RequestValidationError('Event capacity reached; remove an old event')
            eid = secrets.token_hex(16)
            db.execute('INSERT INTO community_events VALUES (?,?,?,?,?,?,?,0)', (eid,title,value['kind'],start,meeting,details,Community.now()))
            return eid

    def listing(self, ident=None):
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN')
            if ident is not None and not self.community._allowed(db, ident):
                raise PermissionError('Community access required')
            result = []
            for eid,title,kind,start,meeting,details,created,cancelled in db.execute('SELECT * FROM community_events ORDER BY start_utc,id'):
                counts = dict.fromkeys(CHOICES,0)
                own = None
                for voter,choice in db.execute('SELECT participant_id,choice FROM community_event_rsvps WHERE event_id=?',(eid,)):
                    counts[choice] += 1
                    if voter == ident:
                        own = choice
                item = dict(id=eid,title=title,kind=kind,start_utc=start,meeting=meeting,details=details,created_at=created,cancelled=bool(cancelled),counts=counts)
                route = db.execute('SELECT route_json FROM community_event_routes WHERE event_id=?',(eid,)).fetchone()
                if route and (ident is None or not cancelled):
                    shared = json.loads(route[0])
                    item['route'] = {k:v for k,v in shared.items() if k!='segments'}
                    if ident is not None:
                        item['route']['revision'] = route_revision(shared)
                item['checkins_open'] = not cancelled and bool(db.execute(
                    'SELECT 1 FROM community_event_windows WHERE event_id=?',(eid,)).fetchone())
                if ident is not None:
                    item['my_rsvp'] = own
                    checkin = db.execute('SELECT arrived_at,completed_at FROM community_event_checkins WHERE event_id=? AND participant_id=?',(eid,ident)).fetchone()
                    item['my_checkin'] = dict(arrived_at=checkin[0],completed_at=checkin[1]) if checkin else None
                else:
                    item['attendance'] = [dict(name=name,arrived_at=arrival,completed_at=completion,access_active=bool(active))
                        for name,arrival,completion,active in db.execute('''SELECT p.name,c.arrived_at,c.completed_at,
                        p.enabled=1 AND p.revoked=0 AND g.participant_id IS NOT NULL
                        FROM community_event_checkins c JOIN guest_participants_v2 p ON p.id=c.participant_id
                        LEFT JOIN community_grants g ON g.participant_id=p.id
                        WHERE c.event_id=? ORDER BY c.arrived_at,p.id''',(eid,))]
                result.append(item)
            return result

    def _rsvp_state(self, db, ident, eid):
        """Current own RSVP version, including withdrawal tombstones."""
        if not self.community._allowed(db, ident):
            raise PermissionError('Community access required')
        row = db.execute('SELECT cancelled FROM community_events WHERE id=?',(eid,)).fetchone()
        if not row or row[0]:
            raise RequestValidationError('Event unavailable or cancelled')
        row = db.execute('SELECT choice FROM community_event_rsvps WHERE event_id=? AND participant_id=?',(eid,ident)).fetchone()
        version = db.execute('SELECT revision FROM community_rsvp_revisions WHERE event_id=? AND participant_id=?',(eid,ident)).fetchone()
        return row[0] if row else None, version[0] if version else '0'*32

    def _rsvp_apply(self, db, ident, eid, choice):
        # Caller has validated choice and obtained a write transaction.
        current, _revision = self._rsvp_state(db, ident, eid)
        if choice == 'withdraw':
            db.execute('DELETE FROM community_event_rsvps WHERE event_id=? AND participant_id=?',(eid,ident))
        else:
            if current is None and db.execute('SELECT count(*) FROM community_event_rsvps WHERE event_id=?',(eid,)).fetchone()[0] >= MAX_RSVPS:
                raise RequestValidationError('Event RSVP capacity reached')
            db.execute('INSERT INTO community_event_rsvps VALUES (?,?,?) ON CONFLICT(event_id,participant_id) DO UPDATE SET choice=excluded.choice',(eid,ident,choice))
        revision = secrets.token_hex(16)
        db.execute('INSERT INTO community_rsvp_revisions VALUES (?,?,?) ON CONFLICT(event_id,participant_id) DO UPDATE SET revision=excluded.revision',(eid,ident,revision))
        return revision

    def rsvp(self, ident, eid, choice):
        Media.validate_id(eid)
        if choice not in (*CHOICES, 'withdraw'):
            raise RequestValidationError('Invalid RSVP')
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self._rsvp_apply(db, ident, eid, choice)
            return {'updated':True}

    def checkin_window(self, eid, opened):
        Media.validate_id(eid)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT cancelled FROM community_events WHERE id=?',(eid,)).fetchone()
            if not row or (opened and row[0]):
                raise RequestValidationError('Event unavailable or cancelled')
            if opened:
                db.execute('INSERT OR IGNORE INTO community_event_windows VALUES (?)',(eid,))
            else:
                db.execute('DELETE FROM community_event_windows WHERE event_id=?',(eid,))

    def checkin(self, ident, eid, choice):
        Media.validate_id(eid)
        if choice not in ('arrive','complete','withdraw'):
            raise RequestValidationError('Invalid check-in choice')
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not self.community._allowed(db,ident):
                raise PermissionError('Community access required')
            row = db.execute('SELECT cancelled FROM community_events WHERE id=?',(eid,)).fetchone()
            if not row:
                raise RequestValidationError('Event unavailable')
            if choice == 'withdraw':
                db.execute('DELETE FROM community_event_checkins WHERE event_id=? AND participant_id=?',(eid,ident))
                return {'updated':True}
            if row[0] or not db.execute('SELECT 1 FROM community_event_windows WHERE event_id=?',(eid,)).fetchone():
                raise RequestValidationError('Check-ins are closed')
            existing = db.execute('SELECT arrived_at,completed_at FROM community_event_checkins WHERE event_id=? AND participant_id=?',(eid,ident)).fetchone()
            if choice == 'arrive' and not existing:
                if db.execute('SELECT count(*) FROM community_event_checkins WHERE event_id=?',(eid,)).fetchone()[0] >= MAX_RSVPS:
                    raise RequestValidationError('Check-in capacity reached')
                db.execute('INSERT INTO community_event_checkins VALUES (?,?,?,NULL)',(eid,ident,Community.now()))
            elif choice == 'complete':
                if not existing:
                    raise RequestValidationError('Report arrival first')
                if existing[1] is None:
                    db.execute('UPDATE community_event_checkins SET completed_at=? WHERE event_id=? AND participant_id=?',(Community.now(),eid,ident))
            return {'updated':True}

    def change(self, eid, *, remove=False):
        Media.validate_id(eid)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            cur = db.execute('DELETE FROM community_events WHERE id=?' if remove else 'UPDATE community_events SET cancelled=1 WHERE id=?',(eid,))
            if not cur.rowcount:
                raise RequestValidationError('Event unavailable')
            if not remove:
                db.execute('DELETE FROM community_event_windows WHERE event_id=?',(eid,))
