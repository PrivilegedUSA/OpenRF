"""Explicit per-launch animal monitoring; sampled reports, not verified containment."""
import json
import logging
import math
import threading
import time
from datetime import datetime, timezone

from .. import automation_notifications as inbox
from ..request_errors import RequestValidationError
from . import positions, zones

INTERVAL = 5


def side(shape, lon, lat):
    """Return inside/outside, or None on boundary or unsupported coordinates."""
    if shape['type'] == 'circle':
        x, y = shape['center']
        a = math.sin(math.radians(lat-y)/2)**2 + math.cos(math.radians(lat))*math.cos(math.radians(y))*math.sin(math.radians(lon-x)/2)**2
        distance = 2*zones.EARTH_RADIUS_M*math.asin(math.sqrt(min(1, max(0, a))))
        if abs(distance-shape['radius_m']) < 0.01:
            return None
        return 'inside' if distance < shape['radius_m'] else 'outside'
    if abs(lat) > 85:
        return None
    vertices = shape['vertices']
    inside = False
    for a, b in zip(vertices, vertices[1:]+vertices[:1]):
        if abs(zones._cross(a,b,(lon,lat))) < 1e-12 and min(a[0],b[0]) <= lon <= max(a[0],b[0]) and min(a[1],b[1]) <= lat <= max(a[1],b[1]):
            return None
        if (a[1] > lat) != (b[1] > lat) and lon < (b[0]-a[0])*(lat-a[1])/(b[1]-a[1])+a[0]:
            inside = not inside
    return 'inside' if inside else 'outside'


class AnimalMonitor:
    """One bounded worker. Permissions and episode state are launch-local.

    A zone revision/assignment change establishes a new baseline. Two distinct
    fresh fixes on the opposite side are required; missing/conflicting fixes
    invalidate the baseline. Sampled latest reports may miss fast crossings.
    """
    def __init__(self, repo, *, clock=time.monotonic, wall=lambda: time.time_ns()//1_000_000):
        self.repo, self.clock, self.wall = repo, clock, wall
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.worker = None
        self.armed = False
        self.zone_enabled = self.gap_enabled = False
        self.gap_seconds = 900
        self.boundaries = {}
        self.gaps = {}
        self.last_wall = None
        self.dropped = 0
        self.error = False
        self.checked = None

    def listing(self):
        with self.lock:
            return dict(kind='OPENRF_ANIMAL_ALERTS', armed=self.armed, zone_enabled=self.zone_enabled,
                        gap_enabled=self.gap_enabled, gap_seconds=self.gap_seconds, interval_seconds=INTERVAL,
                        dropped=self.dropped, error=self.error, checked_utc=self.checked)

    def change(self, body):
        if not isinstance(body, dict) or body.get('confirm') is not True:
            raise RequestValidationError('Confirm local animal monitoring changes.')
        with self.lock:
            if self.stop.is_set():
                raise RequestValidationError('Monitor is shutting down.')
            action = body.get('action')
            if action == 'pause' and set(body) == {'action','confirm'}:
                self.armed = False
                self.boundaries.clear(); self.gaps.clear()
            elif action == 'arm' and set(body) == {'action','confirm','zone_enabled','gap_enabled','gap_seconds'}:
                if self.armed:
                    raise RequestValidationError('Pause monitoring before changing thresholds.')
                if any(type(body[k]) is not bool for k in ('zone_enabled','gap_enabled')) or not (body['zone_enabled'] or body['gap_enabled']) or type(body['gap_seconds']) is not int or not 180 <= body['gap_seconds'] <= 86400:
                    raise RequestValidationError('Select at least one alert type and a report gap of 180–86400 seconds.')
                self.zone_enabled, self.gap_enabled, self.gap_seconds = (body[k] for k in ('zone_enabled','gap_enabled','gap_seconds'))
                self.boundaries.clear(); self.gaps.clear()
                self.last_wall = None; self.checked = None; self.dropped = 0; self.error = False
                self.armed = True
                if self.worker is None or not self.worker.is_alive():
                    self.worker = threading.Thread(target=self._loop, name='openrf-animal-monitor', daemon=True)
                    self.worker.start()
            else:
                raise RequestValidationError('Invalid animal monitoring action.')
            return self.listing()

    def _loop(self):
        while not self.stop.wait(INTERVAL):
            try:
                self.tick()
            except Exception as exc:
                with self.lock:
                    self.error = True
                logging.warning('Animal monitor check failed (%s)', type(exc).__name__)

    def tick(self):
        with self.lock:
            if not self.armed or self.stop.is_set():
                return
            now, mono = self.wall(), self.clock()
            if self.last_wall is not None and now < self.last_wall:
                self.boundaries.clear(); self.gaps.clear()
                self.last_wall = now; self.error = True
                return
            checked = datetime.fromtimestamp(now/1000, timezone.utc).isoformat(timespec='seconds')
            next_bounds, next_gaps, dropped = {}, {}, self.dropped
            with self.repo._lock, self.repo._connect() as db:
                db.execute('BEGIN IMMEDIATE')
                def notify(title, message, severity):
                    nonlocal dropped
                    if not inbox.insert_animal_notice(db, title, message, severity, checked):
                        dropped = min(dropped+1, 2**53-1)
                rows = db.execute('''SELECT a.id, a.animal_id, p.name FROM animal_collar_assignments a
                    JOIN animal_profiles p ON p.id=a.animal_id WHERE a.retired_at_utc IS NULL''').fetchall()
                membership = {}
                if self.zone_enabled:
                    for row in db.execute('''SELECT z.*, m.animal_id FROM animal_safe_zones z
                        JOIN animal_safe_zone_members m ON m.zone_id=z.id'''):
                        membership.setdefault(row['animal_id'], []).append(row)
                for row in rows:
                    ident, name = row['id'], row['name']
                    pos = positions.snapshot(db, ident, now_ms=now)
                    if self.gap_enabled:
                        # Measurement timestamps, not packet receipt; no proof of direct contact.
                        stamps = []
                        if pos and pos['freshness'] in ('RECENT','STALE'):
                            stamps.append(pos['fix_utc_ms'])
                        tel = db.execute('SELECT * FROM animal_latest_telemetry WHERE assignment_id=?', (ident,)).fetchone()
                        if tel and not tel['conflict'] and tel['measured_utc_ms'] <= tel['received_utc_ms'] <= now:
                            stamps.append(tel['measured_utc_ms'])
                        stamp = max(stamps, default=0)
                        last, anchor, warned = self.gaps.get(ident, (stamp, mono, False))
                        if stamp > last and 0 <= now-stamp < self.gap_seconds*1000:
                            anchor = max(anchor, mono-(now-stamp)/1000) if not warned else mono-(now-stamp)/1000
                            warned = False
                        last = max(last, stamp)
                        if not warned and mono-anchor >= self.gap_seconds:
                            notify('Animal report gap', f'{name}: no newer eligible position or battery report within the configured {self.gap_seconds}s window. Receiver or collar may be offline; direct contact is unverified.', 'warning')
                            warned = True
                        next_gaps[ident] = (last, anchor, warned)
                    if not pos or pos['freshness'] != 'RECENT':
                        continue
                    for zone in membership.get(row['animal_id'], []):
                        key = (ident, zone['id'], zone['revision'])
                        current = side(json.loads(zone['shape_json']), pos['longitude'], pos['latitude'])
                        if current is None:
                            continue
                        stamp = pos['fix_utc_ms']
                        stable, previous, pending = self.boundaries.get(key, (current, stamp, False))
                        if stamp > previous:
                            if current == stable:
                                pending = False
                            elif pending:
                                notify('Possible safe-zone escape' if current == 'outside' else 'Reported safe-zone reentry',
                                       f'{name}: two sampled fresh fixes reported {current} {zone["name"]}. GPS accuracy and collar identity are unverified.',
                                       'warning' if current == 'outside' else 'info')
                                stable, pending = current, False
                            else:
                                pending = True
                            previous = stamp
                        next_bounds[key] = (stable, previous, pending)
            self.boundaries, self.gaps, self.dropped = next_bounds, next_gaps, dropped
            self.last_wall, self.checked, self.error = now, checked, False

    def close(self):
        self.stop.set()
        if self.worker is not None:
            self.worker.join(timeout=2)
            if self.worker.is_alive():
                return False
        with self.lock:
            self.armed = False
        return True
