"""Bounded participant-only service; never dispatches to the owner HTTP handler.

Imported lazily by Sharing to reuse its TLS, connection and deadline controls.
"""
from contextlib import closing
from hashlib import sha256
from html import escape
import base64
import errno
from email import policy
from email.parser import BytesParser
import hmac
import os
import stat
import json
import re
import secrets
import sqlite3
import threading
from typing import NamedTuple
import time
from urllib.parse import parse_qs

from .request_errors import RequestValidationError
from .community import Community, REACTIONS, GRANT as COMMUNITY_GRANT
from .community_messages import Messages
from . import community_media
from .community_management import Management
from .community_albums import Albums
from .community_polls import Polls
from .community_games import Games
from .community_events import Events
from .rsvp_sync import RSVPSync, SyncConflict, SyncUnavailable, SyncCapacity
from .shared_route_revision import route_revision
from .guest_mobile import render_page, capabilities
from .companion_trust import public_profile
from .companion_discovery import PortDiscovery
from .survival_sharing import GuestHandler, GuestServer, private_address, session_clock
from .survival_qr import connection_qr, _render_png
from .survival_tls import session_context, private_directory, public_certificate

LIMIT = 128
TOKEN = re.compile(r'[A-Za-z0-9_-]{43}\Z')
INVITE = re.compile(r'[A-Za-z0-9_-]{32}\Z')
GRANT = 'profile:read:self'


def digest(value):
    return sha256(value.encode('ascii')).hexdigest()


class Invitation(NamedTuple):
    code: str
    name: str
    deadline: float
    recovery: str | None
    community: bool
    ticket: str
    image: str


def phone_invitation(host, fingerprint, label, name, community, recovery, clock, deadline):
    # All fields contribute to the existing guest v1 redemption code.
    # No participant key, owner credential or public browser URL is encoded.
    def field(value):
        return base64.urlsafe_b64encode(value.encode()).decode().rstrip('=')

    now = clock()
    until = min(deadline, now + 300)
    fields = ('ORF1', host, fingerprint.replace(':', '').lower(),
              str(int(time.time() + until - now)), secrets.token_urlsafe(24),
              field(label), field(name), '1' if community else '0', recovery or '-')
    ticket = '|'.join(fields)
    code = base64.urlsafe_b64encode(sha256(ticket.encode('ascii')).digest()[:24]).decode()
    return Invitation(code, name, until, recovery, community, ticket, _render_png(ticket))


class Participants:
    """Dedicated private authorization database, excluded from content archives."""
    def __init__(self, path):
        # Deliberately do not import C1 credentials from restorable library content.
        self.directory = private_directory(path.parent / ('.' + path.name + '.guest-security'))
        path = self.directory / 'participants.sqlite3'
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or info.st_nlink != 1):
                raise RequestValidationError('Guest authorization database must be private')
        finally:
            os.close(fd)
        self.uri = path.absolute().as_uri() + '?mode=rw'
        with closing(self.connect()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS guest_participants_v2 (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, secret_hash TEXT NOT NULL UNIQUE,
                revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN (0,1)),
                enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)))''')

            db.execute("""CREATE TABLE IF NOT EXISTS guest_endpoint_v1 (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                address TEXT NOT NULL, fingerprint TEXT NOT NULL,
                preferred_port INTEGER NOT NULL CHECK(preferred_port=0 OR preferred_port BETWEEN 1024 AND 65535),
                bound_port INTEGER NOT NULL CHECK(bound_port BETWEEN 1 AND 65535))""")

    def last_endpoint(self):
        with closing(self.connect()) as db:
            row = db.execute("""SELECT address, fingerprint, preferred_port, bound_port
                                FROM guest_endpoint_v1 WHERE singleton=1""").fetchone()
        if not row:
            return None
        return dict(address=private_address(row[0]), fingerprint=row[1],
                    preferred_port=row[2], bound_port=row[3])

    def remember_endpoint(self, address, fingerprint, preferred, bound):
        # Deliberately outside the content backup. Never save codes, profiles or keys.
        with closing(self.connect()) as db, db:
            db.execute("""INSERT OR REPLACE INTO guest_endpoint_v1
                          (singleton,address,fingerprint,preferred_port,bound_port)
                          VALUES (1,?,?,?,?)""", (address, fingerprint, preferred, bound))

    def connect(self):
        return sqlite3.connect(self.uri, uri=True, timeout=.2)

    @staticmethod
    def public(row):
        return {'id': row[0], 'name': row[1], 'permissions': [GRANT] if not row[2] and row[3] else [], 'revoked': bool(row[2]), 'enabled': bool(row[3]) and not row[2], 'recovery_required': bool(len(row) > 4 and row[4]) and not row[2]}

    def list(self):
        with closing(self.connect()) as db:
            return [self.public(r) for r in db.execute('SELECT id,name,revoked,enabled,secret_hash LIKE \'recovery:%\' FROM guest_participants_v2 ORDER BY name,id LIMIT ?', (LIMIT,))]

    def create(self, name, *, community=False):
        token = secrets.token_urlsafe(32)
        ident = secrets.token_hex(16)
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT count(*) FROM guest_participants_v2').fetchone()[0] >= LIMIT:
                raise RequestValidationError('Participant capacity reached')
            db.execute('INSERT INTO guest_participants_v2 VALUES (?,?,?,0,1)', (ident, name, digest(token)))
            if community:
                db.execute('INSERT INTO community_grants VALUES (?)', (ident,))
        return self.public((ident, name, 0, 1)), token

    def begin_recovery(self, ident):
        # Immediately destroy the old credential; cancel/expiry cannot restore it.
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT name FROM guest_participants_v2 WHERE id=? AND revoked=0', (ident,)).fetchone()
            if not row:
                raise RequestValidationError('No unrevoked participant with that ID')
            db.execute('UPDATE guest_participants_v2 SET secret_hash=?,enabled=0 WHERE id=?', ('recovery:' + digest(secrets.token_urlsafe(32)), ident))
            return row[0]

    def finish_recovery(self, ident):
        token = secrets.token_urlsafe(32)
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT name FROM guest_participants_v2 WHERE id=? AND revoked=0 AND enabled=0 AND secret_hash LIKE \'recovery:%\'', (ident,)).fetchone()
            if not row:
                raise RequestValidationError('Recovery is no longer available')
            db.execute('UPDATE guest_participants_v2 SET secret_hash=?,enabled=1 WHERE id=?', (digest(token), ident))
        return self.public((ident, row[0], 0, 1)), token

    def authenticate(self, token):
        if not isinstance(token, str) or not TOKEN.fullmatch(token):
            return None
        with closing(self.connect()) as db:
            row = db.execute('SELECT id,name,revoked,enabled,secret_hash LIKE \'recovery:%\' FROM guest_participants_v2 WHERE secret_hash=? AND revoked=0 AND enabled=1', (digest(token),)).fetchone()
        return self.public(row) if row else None

    def revoke(self, ident):
        with closing(self.connect()) as db, db:
            if not db.execute('UPDATE guest_participants_v2 SET revoked=1 WHERE id=? AND revoked=0', (ident,)).rowcount:
                raise RequestValidationError('No active participant with that ID')

    def permission(self, ident, enabled):
        with closing(self.connect()) as db, db:
            if not db.execute('UPDATE guest_participants_v2 SET enabled=? WHERE id=? AND revoked=0 AND (?=0 OR secret_hash NOT LIKE \'recovery:%\')', (int(enabled), ident, int(enabled))).rowcount:
                raise RequestValidationError('No eligible participant; issue a recovery invitation if the key was reset')

    def revoke_all(self):
        with closing(self.connect()) as db, db:
            db.execute('UPDATE guest_participants_v2 SET revoked=1 WHERE revoked=0')

    def forget(self, ident):
        with closing(self.connect()) as db, db:
            if not db.execute('DELETE FROM guest_participants_v2 WHERE id=? AND revoked=1', (ident,)).rowcount:
                raise RequestValidationError('Only revoked participants can be removed')

    def active(self, ident):
        with closing(self.connect()) as db:
            row = db.execute('SELECT id,name,revoked,enabled,secret_hash LIKE \'recovery:%\' FROM guest_participants_v2 WHERE id=? AND revoked=0 AND enabled=1', (ident,)).fetchone()
        return self.public(row) if row else None


def stopped_endpoint(path):
    # Do not provision participant storage on a visit to the owner Feed.
    directory = path.parent / ('.' + path.name + '.guest-security')
    if not (directory / 'participants.sqlite3').exists():
        return None
    previous = Participants(path).last_endpoint()
    if previous:
        previous.pop('fingerprint')
    return previous


class PairingServer(GuestServer):
    # Permit a rapid rebind after a previous session's sockets enter TIME_WAIT.
    # SO_REUSEPORT stays off. An occupied listening socket must fail the start.
    allow_reuse_address = True


class PairingSession:
    def __init__(self, library, address, minutes, pairing_port=None):
        self.clock = session_clock()
        self.until_stopped = minutes == 'until_stopped'
        self.deadline = float('inf') if self.until_stopped else self.clock() + minutes * 60
        self.ended = threading.Event()
        self.stop_lock = threading.Lock()
        self.lock = threading.RLock()
        self.complete = False
        self.base_label = "OpenRF"
        self.invite = None
        self.browser = {}
        self.id = secrets.token_hex(16)
        self.path = '/guest/' + self.id + '/'
        self.store = Participants(library.db_path)
        previous = self.store.last_endpoint()
        if pairing_port is None:
            pairing_port = previous['preferred_port'] if previous else 0
        self.community = Community(self.store)
        self.messages = Messages(self.community)
        self.media = community_media.Media(self.community)
        self.albums = Albums(self.community)
        self.polls = Polls(self.community)
        self.games = Games(self.community)
        self.events = Events(self.community)
        self.rsvp_sync = RSVPSync(self.events,self.clock,self.deadline)
        self.photo_slot = threading.BoundedSemaphore(1)
        self.management = Management(self.store)
        self.retention_preview = None
        self.community_enabled = False
        identity = self.store.directory / ('tls-' + address + '.pem')
        context, self.fingerprint = session_context(address, identity)
        self.certificate = public_certificate(identity, self.fingerprint)
        try:
            self.server = PairingServer((address, pairing_port), self, context, handler=PairingHandler)
        except OSError as exc:
            if exc.errno == errno.EADDRINUSE:
                raise RequestValidationError(
                    'HTTPS port is in use. Choose another port or clear the field for Automatic. No session started.') from exc
            if exc.errno in (errno.EADDRNOTAVAIL, errno.ENODEV):
                raise RequestValidationError(
                    'This address is no longer assigned. Reconnect Wi-Fi, refresh and choose the current local address.') from exc
            if exc.errno in (errno.EACCES, errno.EPERM):
                raise RequestValidationError(
                    'Permission denied for this address or port. Choose an available local port or Automatic.') from exc
            raise
        try:
            port = self.server.server_port
            change = 'first'
            if previous:
                if previous['address'] != address:
                    change = 'address'
                elif previous['fingerprint'] != self.fingerprint:
                    change = 'certificate'
                elif previous['bound_port'] != port:
                    change = 'port'
                else:
                    change = 'unchanged'
            self.endpoint = dict(address=address, preferred_port=pairing_port,
                                 bound_port=port, change=change)
            self.host = f'{address}:{port}'
            self.origin = 'https://' + self.host
            self.discovery = PortDiscovery(address, self.server.server_port, self.alive)
            self.qr = connection_qr(self.origin + '/')
            self.worker = threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': .2}, daemon=True)
            self.monitor = threading.Thread(target=self.watch, daemon=True)
        except BaseException:
            self.server.server_close()
            raise

    def alive(self):
        return not self.ended.is_set() and self.clock() < self.deadline

    def launch(self):
        self.worker.start()
        self.monitor.start()
        self.store.remember_endpoint(self.endpoint['address'], self.fingerprint,
                                     self.endpoint['preferred_port'], self.endpoint['bound_port'])

    def watch(self):
        while self.alive():
            self.ended.wait(min(1, max(0, self.deadline-self.clock())))
        while not self.stop():
            time.sleep(1)

    def stop(self, timeout=2):
        with self.stop_lock:
            if not self.complete:
                self.ended.set()
                discovery_stopped = self.discovery.stop()
                self.server.disconnect()
                if self.worker.is_alive():
                    self.server.shutdown()
                self.server.server_close()
                if not self.server.drain(timeout) or not discovery_stopped:
                    return False
                with self.lock:
                    self.invite = None
                    self.browser.clear()
                self.complete = True
        if self.monitor is not threading.current_thread() and self.monitor.ident is not None:
            self.monitor.join(timeout=timeout)
            if self.monitor.is_alive():
                return False
        return True

    def moderate(self, session_id, action, value):
        with self.lock:
            if session_id != self.id or not self.alive():
                raise RequestValidationError('Pairing session ended; refresh status')
            if action == 'pair_discovery':
                if type(value) is not bool:
                    raise RequestValidationError('Discovery setting must be boolean')
                if value:
                    self.discovery.enable()
                elif not self.discovery.stop():
                    raise RequestValidationError('Discovery is still stopping; refresh status')
            elif action in ('pair_invite', 'pair_invite_phone'):
                community = False
                label = self.base_label
                if action == 'pair_invite_phone':
                    if (not isinstance(value, dict) or set(value) != {'name', 'label', 'community'}
                            or type(value['community']) is not bool
                            or not isinstance(value['label'], str) or not value['label'].isprintable()
                            or not 1 <= len(value['label'].strip()) <= 32):
                        raise RequestValidationError('Check community name and invitation permissions')
                    community, label, value = value['community'], value['label'].strip(), value['name']
                if (not isinstance(value, str) or not 1 <= len(value.strip()) <= 48
                        or not value.isprintable()):
                    raise RequestValidationError('Enter a participant name (1–48 printable characters)')
                self.invite = phone_invitation(self.host, self.fingerprint, label, value.strip(),
                                               community, None, self.clock, self.deadline)
                self.base_label = label
            elif action == 'pair_cancel':
                self.invite = None
            elif action in ('pair_revoke', 'pair_suspend', 'pair_resume', 'pair_forget', 'pair_recover'):
                if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{32}', value):
                    raise RequestValidationError('Invalid participant ID')
                if action == 'pair_recover':
                    name = self.store.begin_recovery(value)
                    self.invite = None
                    self.invite = phone_invitation(self.host, self.fingerprint, self.base_label, name,
                                                   value in self.community.grants(), value, self.clock, self.deadline)
                elif action == 'pair_revoke':
                    self.store.revoke(value)
                elif action == 'pair_forget':
                    self.store.forget(value)
                    self.community.forget(value)
                    self.messages.forget(value)
                else:
                    self.store.permission(value, action == 'pair_resume')
                if action != 'pair_recover' and self.invite and self.invite[3] == value:
                    self.invite = None
                self.browser = {key: ident for key, ident in self.browser.items() if ident != value}
            elif action == 'community_enable':
                if type(value) is not bool:
                    raise RequestValidationError('Community setting must be boolean')
                self.community_enabled = value
                self.retention_preview = None
            elif action in ('community_grant', 'community_ungrant'):
                if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{32}', value):
                    raise RequestValidationError('Invalid participant ID')
                self.community.grant(value, action == 'community_grant')
                if self.invite and self.invite.recovery == value:
                    self.invite = None
            elif action == 'community_remove':
                self.community.delete(value)
            elif action == 'community_remove_comment':
                self.community.delete_comment(value)
            elif action in ('community_dismiss_report', 'community_remove_reported_message'):
                self.messages.resolve(value, action == 'community_remove_reported_message')
            elif action == 'community_photo_preview':
                raw = self.media.read(value)
                if raw is None:
                    raise RequestValidationError('Photo unavailable')
                return {'photo': {'id': value, 'jpeg_base64': base64.b64encode(raw).decode('ascii')}}
            elif action in ('community_photo_approve', 'community_photo_remove'):
                self.media.moderate(value, action == 'community_photo_approve')
            elif action == 'community_album_remove':
                self.albums.change(None, value)
            elif action == 'community_poll_create':
                if not self.community_enabled:
                    raise RequestValidationError('Enable Community before publishing a poll')
                return {'poll_id': self.polls.create(value)}
            elif action in ('community_poll_close','community_poll_remove'):
                self.polls.change(value, remove=action=='community_poll_remove')
            elif action == 'community_event_create':
                if not self.community_enabled:
                    raise RequestValidationError('Enable Community before publishing an event')
                return {'event_id': self.events.create(value)}
            elif action in ('community_event_cancel','community_event_remove'):
                self.events.change(value, remove=action=='community_event_remove')
            elif action in ('community_event_checkins_open','community_event_checkins_close'):
                opened = action == 'community_event_checkins_open'
                if opened and not self.community_enabled:
                    raise RequestValidationError('Enable Community before opening check-ins')
                self.events.checkin_window(value,opened)
            elif action == 'community_event_route_set':
                if not self.community_enabled:
                    raise RequestValidationError('Enable Community before sharing a route')
                self.events.set_route(value['id'],value['trail'])
            elif action == 'community_event_route_get':
                route = self.events.route(value)
                if route is None:
                    raise RequestValidationError('Shared route unavailable')
                return {'route':route}
            elif action == 'community_event_route_remove':
                self.events.remove_route(value)
            elif action == 'community_export':
                if value is not True:
                    raise RequestValidationError('Explicit feed export confirmation required')
                return {'export': self.management.export_feed()}
            elif action == 'community_retention_preview':
                self.retention_preview = None
                if self.community_enabled:
                    raise RequestValidationError('Pause Community before retention cleanup')
                cutoff, snapshot = self.management.preview(value)
                token = secrets.token_urlsafe(24)
                self.retention_preview = (token, self.clock()+120, cutoff, snapshot)
                return {'preview': {'token': token, 'cutoff': cutoff, 'counts': self.management.counts(snapshot), 'expires_seconds': 120}}
            elif action == 'community_retention_apply':
                preview, self.retention_preview = self.retention_preview, None
                if (self.community_enabled or not preview or self.clock() >= preview[1]
                        or not isinstance(value, str) or not INVITE.fullmatch(value)
                        or not hmac.compare_digest(value, preview[0])):
                    raise RequestValidationError('Retention preview expired or invalid; pause Community and preview again')
                return {'removed': self.management.apply(preview[2], preview[3])}
            elif action == 'pair_revoke_all':
                self.store.revoke_all()
                self.invite = None
                self.browser.clear()
            else:
                raise RequestValidationError('Not a participant action')
            return self.status()

    def pair(self, code):
        with self.lock:
            if not self.alive() or not INVITE.fullmatch(code) or not self.invite:
                return None
            expected, name, expires, recovery_id = self.invite[:4]
            if self.clock() >= expires or not hmac.compare_digest(code, expected):
                return None
            profile, token = self.store.finish_recovery(recovery_id) if recovery_id else self.store.create(name, community=self.invite.community)
            self.invite = None
            return profile, token

    def new_browser(self, profile):
        with self.lock:
            if not self.alive() or not self.store.active(profile['id']):
                raise RequestValidationError('Participant access no longer available')
            # One live browser session per participant. Never store the durable key in a cookie.
            self.browser = {key: ident for key, ident in self.browser.items() if ident != profile['id']}
            token = secrets.token_urlsafe(32)
            self.browser[digest(token)] = profile['id']
            return f'openrf_guest={token}; Path={self.path}; Secure; HttpOnly; SameSite=Strict'

    def browser_profile(self, token):
        if not TOKEN.fullmatch(token):
            return None
        with self.lock:
            ident = self.browser.get(digest(token))
            return self.store.active(ident) if ident else None

    def sign_out(self, token):
        with self.lock:
            if TOKEN.fullmatch(token):
                self.browser.pop(digest(token), None)
        return f'openrf_guest=; Path={self.path}; Max-Age=0; Secure; HttpOnly; SameSite=Strict'

    def status(self):
        if not self.alive():
            return {'state': 'stopped' if self.complete else 'stopping',
                    'pairing_expired': self.clock() >= self.deadline}
        with self.lock:
            invite = self.invite if self.invite and self.clock() < self.invite[2] else None
            grants = self.community.grants()
            return {'state': 'running', 'mode': 'pairing', 'transport': 'https', 'url': self.origin+'/',
                    'pairing_endpoint': dict(self.endpoint),
                    'certificate_sha256': self.fingerprint, 'certificate_persistent': True, 'certificate_public_pem': self.certificate,
                    'companion_profile': public_profile(self.origin+'/', self.fingerprint, self.certificate),
                    'qr_png': self.qr, 'file_count': 0,
                    'until_stopped': self.until_stopped,
                    'remaining_seconds': None if self.until_stopped else max(0, int(self.deadline-self.clock())),
                    'pairing': {
                        'session_id': self.id, 'invitation_expired': self.invite is not None and invite is None,
                        'discovery': self.discovery.status(), 'participants': [dict(p, community_granted=p['id'] in grants and not p['revoked']) for p in self.store.list()],
                        'community': {'enabled': self.community_enabled, **self.community.feed(), 'reports': self.messages.reports(), 'counts': self.management.summary(), 'photos': self.media.listing(), 'albums': self.albums.listing(), 'polls': self.polls.listing(), 'game_invite_count': self.games.count(), 'events': self.events.listing(), 'photo_upload_available': community_media.available()},
                        'base_label': self.base_label,
                        'invitation': {'ticket': invite.ticket, 'qr_png': invite.image, 'community': invite.community,
                                       'code': invite[0], 'name': invite[1], 'recovery': bool(invite[3]), 'remaining_seconds': max(0, int(invite[2]-self.clock()))} if invite else None}}


class PairingHandler(GuestHandler):
    guest_csp = GuestHandler.guest_csp + "; img-src 'self'"
    def permitted(self):
        s = self.server.session
        origins = self.headers.get_all('Origin', [])
        sites = self.headers.get_all('Sec-Fetch-Site', [])
        if (self.headers.get_all('Host', []) != [s.host] or (origins and origins != [s.origin])
                or (sites and sites not in (['same-origin'], ['none']))):
            self.reply(403, b'Forbidden')
            return False
        try:
            private_address(self.client_address[0])
        except ValueError:
            self.reply(403, b'Forbidden')
            return False
        if not s.alive():
            self.reply(410, b'Session ended')
            return False
        return True

    def json_reply(self, status, data):
        if not self.server.session.alive():
            return self.reply(410, b'Session ended')
        return self.reply(status, json.dumps(data, ensure_ascii=True).encode(), mime='application/json')

    def page(self, content, extra=(), *, profile=None, community=False, section='', title=None):
        if not self.server.session.alive():
            return self.reply(410, b'Session ended')
        return self.reply(200, render_page(content, path=self.server.session.path,
                                          profile=profile, community=community,
                                          section=section, title=title), extra,
                          mime='text/html; charset=utf-8', referrer='same-origin')

    def cookie_token(self):
        cookies = self.headers.get_all('Cookie', [])
        matches = re.findall(r'(?:^|;\s*)openrf_guest=([^;]*)', cookies[0]) if len(cookies)==1 else []
        return matches[0] if len(matches)==1 else ''

    def participant(self, api):
        s = self.server.session
        if not api:
            return s.browser_profile(self.cookie_token())
        auth = self.headers.get_all('Authorization', [])
        return s.store.authenticate(auth[0][7:]) if len(auth)==1 and auth[0].startswith('Bearer ') else None

    def community_page(self, profile, before=None):
        s = self.server.session
        result = s.community.feed(profile['id'], before)
        content = '<h1>Community</h1><p class="notice">Shared with authorized participants on this base. Posts persist after sharing stops. Not emergency dispatch.</p>'
        content += '<form class="composer" method="post" action="'+s.path+'community/post"><label>New post<textarea name="text" required maxlength="1000" rows="3" placeholder="Share something with the group"></textarea></label><button>Publish to Community</button></form><p><a href="'+s.path+'">Refresh latest posts</a></p>'
        if not result['posts']:
            content += '<div class="panel"><p>No posts yet. Share the first update with the group.</p></div>'
        photos = {p['post_id']:p for p in s.media.listing(profile['id'])}
        for post in result['posts']:
            content += '<article><strong>'+escape(post['author_name'])+'</strong> <small>'+escape(post['created_at'])+'</small><p style="white-space:pre-wrap;overflow-wrap:anywhere">'+escape(post['text'])+'</p>'
            hidden = '<input type="hidden" name="id" value="'+post['id']+'">'
            def form(action, fields, label):
                return '<form method="post" action="'+s.path+'community/'+action+'">'+fields+'<button>'+label+'</button></form>'
            photo = photos.get(post['id'])
            if photo:
                content += '<p>'+('Approved photo' if photo['approved'] else 'Pending host review — visible only to you and host')+'</p><img alt="Shared photo" loading="lazy" style="max-width:100%;height:auto" src="'+s.path+'community/photo/'+photo['id']+'">'
                if post['author_id']==profile['id']:
                    content += form('delete_photo','<input type="hidden" name="id" value="'+photo['id']+'">','Remove photo')
            elif post['author_id']==profile['id'] and community_media.available():
                content += '<details><summary>Attach photo for host review</summary><p>JPEG or PNG, up to 4 MiB and 8 megapixels. Shared copy is resized and metadata removed.</p><form method="post" enctype="multipart/form-data" action="'+s.path+'community/upload/'+post['id']+'"><label>Choose photo<input type="file" name="photo" accept="image/jpeg,image/png" required></label><button>Submit photo</button></form></details>'
            if post['edited_at']:
                content += '<p><small>Edited '+escape(post['edited_at'])+'</small></p>'
            if post['author_id']==profile['id']:
                content += '<details><summary>Edit or delete my post</summary>'+form('edit',hidden+'<label>Edit post<textarea name="text" required maxlength="1000" rows="3">'+escape(post['text'])+'</textarea></label>','Save edit')+form('delete',hidden,'Delete my post and its comments')+'</details>'
            content += '<p>Reactions: '+', '.join(r.title()+': '+str(post['reactions'][r]) for r in REACTIONS)+'. Yours: '+escape(post['my_reaction'] or 'none')+'</p>'
            options = ''.join('<option value="'+r+'"'+(' selected' if r==(post['my_reaction'] or 'none') else '')+'>'+r.title()+'</option>' for r in ('none',*REACTIONS))
            content += form('react',hidden+'<label>Reaction <select name="reaction">'+options+'</select></label>','Save reaction')
            content += '<details><summary>Comments ('+str(len(post['comments']))+')</summary>'
            for comment in post['comments']:
                content += '<p><strong>'+escape(comment['author_name'])+'</strong> <small>'+escape(comment['created_at'])+'</small></p><p style="white-space:pre-wrap;overflow-wrap:anywhere">'+escape(comment['text'])+'</p>'
                if comment['author_id']==profile['id']:
                    content += form('delete_comment','<input type="hidden" name="id" value="'+comment['id']+'">','Delete my comment')
            content += form('comment',hidden+'<label>Comment<textarea name="text" required maxlength="500" rows="2"></textarea></label>','Add comment')+'</details>'
            content += '</article>'
        if result['next_before']:
            content += '<p><a href="'+s.path+'?before='+result['next_before']+'">Older posts</a></p>'
        return content

    def message_page(self, profile, before=None):
        s = self.server.session
        ident = profile['id']
        result = s.messages.inbox(ident,before)
        content = '<h1>Direct messages</h1><p>Only sender and recipient can view messages through the guest API. Stored unencrypted on the host device, not end-to-end encrypted. Reporting shares the selected message with the host. Not emergency dispatch.</p>'
        def form(action,fields,label):
            return '<form method="post" action="'+s.path+'community/'+action+'">'+fields+'<button>'+label+'</button></form>'
        def hidden(name,value):
            return '<input type="hidden" name="'+name+'" value="'+escape(value,quote=True)+'">'
        options = ''.join('<option value="'+p['id']+'">'+escape(p['name'])+' · '+p['id'][:8]+'</option>' for p in result['peers'] if p['id'] not in result['blocked'])
        if options:
            content += form('send_message','<label>Recipient <select name="peer">'+options+'</select></label><label>Message<textarea name="text" required maxlength="1000" rows="4"></textarea></label>','Send message')
        content += '<details><summary>Manage blocks</summary><p>Blocking prevents new messages in both directions; existing history remains.</p>'
        for p in result['peers']:
            if p['id'] not in result['blocked']:
                content += form('block',hidden('peer',p['id']),'Block '+escape(p['name'])+' · '+p['id'][:8])
        for peer in result['blocked']:
            name = next((p['name'] for p in result['peers'] if p['id']==peer),peer[:8])
            content += form('unblock',hidden('peer',peer),'Unblock '+escape(name)+' · '+peer[:8])
        content += '</details><p><a href="'+s.path+'messages">Refresh messages</a></p>'
        if not result['messages']:
            content += '<div class="panel"><p>No direct messages yet.</p></div>'
        for m in result['messages']:
            content += '<article><strong>'+escape(m['sender_name'])+' → '+escape(m['recipient_name'])+'</strong> <small>'+escape(m['created_at'])+'</small><p style="white-space:pre-wrap;overflow-wrap:anywhere">'+escape(m['text'])+'</p>'
            if m['recipient']==ident:
                content += '<details><summary>Report to host</summary><p>This discloses this message and both identities to the host.</p>'+form('report_message',hidden('id',m['id']),'Share this message with host')+'</details>'
            else:
                content += '<details><summary>Remove sent message</summary><p>Removes from both histories unless reported; copies already seen cannot be recalled.</p>'+form('delete_message',hidden('id',m['id']),'Remove message')+'</details>'
            content += '</article>'
        if result['next_before']:
            content += '<a href="'+s.path+'messages?before='+result['next_before']+'">Older messages</a>'
        return content

    def album_page(self, profile, query):
        s = self.server.session
        ident = profile['id']
        albums = s.albums.listing(ident)
        content = '<h1>Shared albums</h1>'
        def form(action, fields, label):
            return '<form method="post" action="'+s.path+'community/'+action+'">'+fields+'<button>'+label+'</button></form>'
        if query:
            params = parse_qs(query, strict_parsing=True, max_num_fields=2)
            if set(params) != {'id','slide'} or any(len(v)!=1 for v in params.values()):
                raise ValueError('Invalid slideshow')
            aid, slide = params['id'][0], params['slide'][0]
            if not re.fullmatch(r'[0-9]{1,2}',slide):
                raise ValueError('Invalid slide')
            album = next((a for a in albums if a['id']==aid),None)
            if not album or not 0 <= int(slide) < len(album['photos']):
                raise ValueError('Slide unavailable')
            i = int(slide)
            content += '<p><a href="'+s.path+'albums">All albums</a></p><h3>'+escape(album['title'])+'</h3><p>Photo '+str(i+1)+' of '+str(len(album['photos']))+'</p><img alt="Shared album photo" style="max-width:100%;height:auto" src="'+s.path+'community/photo/'+album['photos'][i]+'"><p>'
            for index,label in ((i-1,'Previous'),(i+1,'Next')):
                if 0<=index<len(album['photos']):
                    content += '<a style="display:inline-block;padding:12px" href="'+s.path+'albums?id='+aid+'&amp;slide='+str(index)+'">'+label+'</a> '
            return content+'</p>'
        content += form('album_create','<label>Album title<input name="title" required maxlength="80"></label>','Create shared album')
        if not albums:
            content += '<div class="panel"><p>No shared albums yet.</p></div>'
        own = s.albums.own_photos(ident)
        own_ids = {p[0] for p in own}
        for album in albums:
            aid = album['id']
            hidden = '<input type="hidden" name="id" value="'+aid+'">'
            content += '<article><h3>'+escape(album['title'])+'</h3><p>'+str(len(album['photos']))+' approved photos</p>'
            if album['photos']:
                content += '<p><a href="'+s.path+'albums?id='+aid+'&amp;slide=0">Start slideshow</a></p>'
            for i,photo in enumerate(album['photos']):
                content += '<a href="'+s.path+'albums?id='+aid+'&amp;slide='+str(i)+'">Photo '+str(i+1)+'</a>'
                if album['creator_id']==ident or photo in own_ids:
                    content += form('album_remove_photo',hidden+'<input type="hidden" name="photo" value="'+photo+'">','Remove from album')
            for photo,post in own:
                if photo not in album['photos']:
                    content += form('album_add',hidden+'<input type="hidden" name="photo" value="'+photo+'">','Add my approved photo from post #'+str(post))
            if album['creator_id']==ident:
                content += form('album_delete',hidden,'Delete album (keep original posts/photos)')
            content += '</article>'
        return content

    def poll_page(self, profile):
        s = self.server.session
        content = '<h1>Polls &amp; movie night</h1><p>One ballot per paired identity. Results are shared; the host chooses playback.</p>'
        polls = s.polls.listing(profile['id'])
        if not polls:
            content += '<div class="panel"><p>No polls published by the host yet.</p></div>'
        for poll in polls:
            content += '<article><h3>'+escape(poll['title'])+'</h3><p>'+('Closed' if poll['closed'] else 'Open')+'</p>'
            for i,choice in enumerate(poll['choices']):
                content += '<p>'+escape(choice)+' · '+str(poll['counts'][i])+' votes'+(' (your vote)' if poll['my_vote']==i else '')+'</p>'
                if not poll['closed']:
                    content += '<form method="post" action="'+s.path+'community/poll_vote"><input type="hidden" name="id" value="'+poll['id']+'"><input type="hidden" name="choice" value="'+str(i)+'"><button>Vote for '+escape(choice)+'</button></form>'
            if not poll['closed'] and poll['my_vote'] is not None:
                content += '<form method="post" action="'+s.path+'community/poll_vote"><input type="hidden" name="id" value="'+poll['id']+'"><input type="hidden" name="choice" value="withdraw"><button>Withdraw vote</button></form>'
            content += '</article>'
        return content

    def events_page(self, profile):
        s = self.server.session
        content = '<h1>Group events</h1><p>Times are UTC. RSVPs are plans, not verified attendance or location. Ask the host for route and safety information.</p>'
        events = s.events.listing(profile['id'])
        if not events:
            content += '<div class="panel"><p>No group events published by the host yet.</p></div>'
        for event in events:
            content += '<article><h3>'+escape(event['title'])+'</h3><p>'+escape(event['kind'])+' · '+escape(event['start_utc'])+' · '+('Cancelled' if event['cancelled'] else 'Scheduled')+'</p><p>Meeting: '+escape(event['meeting'])+'</p><p>'+escape(event['details'])+'</p>'
            content += '<p>'+escape(' · '.join(f'{k}: {v}' for k,v in event['counts'].items()))+'</p><p>Your RSVP: '+escape(event['my_rsvp'] or 'None')+'</p>'
            if event.get('route'):
                route=event['route']
                content += '<p>Shared route: '+escape(route['name'])+' · '+str(route['distance_m'])+' m · Unverified GPX. Source: '+escape(route['attribution'])+'</p><p><a href="'+s.path+'community/event_route/'+event['id']+'">Download GPX for offline use</a>. Keep a private copy; check trail access and conditions independently.</p>'
            if not event['cancelled']:
                for choice in ('going','maybe','declined','withdraw'):
                    content += '<form method="post" action="'+s.path+'community/event_rsvp"><input type="hidden" name="id" value="'+event['id']+'"><input type="hidden" name="choice" value="'+choice+'"><button>'+choice.capitalize()+'</button></form>'
            mine = event['my_checkin']
            content += '<p>Voluntary attendance: '+('Open' if event['checkins_open'] else 'Closed')+'. Only the host sees your named record. No location is collected; this is not verified attendance or emergency monitoring.</p>'
            if mine:
                content += '<p>Your self-report: arrived '+escape(mine['arrived_at'])+(' · completed '+escape(mine['completed_at']) if mine['completed_at'] else '')+'</p>'
            choices = []
            if event['checkins_open']:
                if not mine:
                    choices.append(('arrive','Report arrival'))
                elif not mine['completed_at']:
                    choices.append(('complete','Report completion'))
            if mine:
                choices.append(('withdraw','Withdraw attendance report'))
            for choice,label in choices:
                content += '<form method="post" action="'+s.path+'community/event_checkin"><input type="hidden" name="id" value="'+event['id']+'"><input type="hidden" name="choice" value="'+choice+'"><button>'+label+'</button></form>'
            content += '</article>'
        return content

    def games_page(self, profile):
        s = self.server.session
        data = s.games.listing(profile['id'])
        content = '<h1>Camp game invitations</h1><p>Coordinate chess or tic-tac-toe with a paired player. Prepare an ORF1 invitation in OpenRF Camp games, paste it here, and wait for consent. After acceptance, the recipient copies the code into Camp games and follows the existing manual direct-message exchange for acceptance and moves. This page does not play games or transmit radio messages.</p>'
        def form(action, fields, caption):
            return '<form method="post" action="'+s.path+'community/'+action+'">'+fields+'<button>'+caption+'</button></form>'
        if data['peers']:
            options = ''.join('<option value="'+p['id']+'">'+escape(p['name'])+'</option>' for p in data['peers'])
            content += form('game_invite','<label>Player<select name="peer">'+options+'</select></label><label>ORF1 invitation<input name="code" required maxlength="33" autocapitalize="none" spellcheck="false"></label>','Invite player')
        if not data['invites']:
            content += '<div class="panel"><p>No game invitations yet.</p></div>'
        for item in data['invites']:
            content += '<article><h3>'+escape(item['game'])+' · '+('To ' if item['outgoing'] else 'From ')+escape(item['peer_name'])+'</h3><p>'+escape(item['state'])+'</p>'
            hidden = '<input type="hidden" name="id" value="'+item['id']+'">'
            if item['code']:
                content += '<p>Manual handoff: <code>'+escape(item['code'])+'</code></p>'
            if item['state']=='pending':
                if item['outgoing']: content += form('game_change',hidden+'<input type="hidden" name="choice" value="cancel">','Cancel invitation')
                else:
                    if item['peer_available']: content += form('game_change',hidden+'<input type="hidden" name="choice" value="accept">','Accept invitation')
                    content += form('game_change',hidden+'<input type="hidden" name="choice" value="decline">','Decline invitation')
            else: content += form('game_change',hidden+'<input type="hidden" name="choice" value="remove">','Remove invitation for both players')
            content += '</article>'
        return content

    def community_post(self, api, action):
        s = self.server.session
        if not api and self.headers.get_all('Origin', []) != [s.origin]:
            return self.reply(403, b'Forbidden')
        lengths = self.headers.get_all('Content-Length', [])
        mime = 'application/json' if api else 'application/x-www-form-urlencoded'
        if (self.headers.get_all('Transfer-Encoding', []) or len(lengths)!=1 or not re.fullmatch(r'[0-9]{1,5}', lengths[0])
                or not 0 < int(lengths[0]) <= 16000 or self.headers.get_all('Content-Type', []) != [mime]):
            return self.reply(400, b'Invalid request')
        try:
            raw = self.rfile.read(int(lengths[0]))
            if len(raw)!=int(lengths[0]):
                raise ValueError()
            fields = {'post': {'text'}, 'delete': {'id'}, 'edit': {'id','text'}, 'comment': {'id','text'}, 'delete_comment': {'id'}, 'react': {'id','reaction'}, 'send_message': {'peer','text'}, 'block': {'peer'}, 'unblock': {'peer'}, 'report_message': {'id'}, 'delete_message': {'id'}, 'delete_photo': {'id'}, 'album_create': {'title'}, 'album_add': {'id','photo'}, 'album_remove_photo': {'id','photo'}, 'album_delete': {'id'}, 'poll_vote': {'id','choice'}, 'game_invite': {'peer','code'}, 'game_change': {'id','choice'}, 'event_rsvp': {'id','choice'}, 'event_checkin': {'id','choice'}}[action]
            if api:
                def unique(pairs):
                    if len(pairs)!=len(dict(pairs)):
                        raise ValueError()
                    return dict(pairs)
                data = json.loads(raw, object_pairs_hook=unique)
                if not isinstance(data,dict) or set(data)!=fields or not all(isinstance(v,str) for v in data.values()):
                    raise ValueError()
            else:
                data = parse_qs(raw.decode('ascii'), strict_parsing=True, max_num_fields=len(fields), errors='strict')
                if set(data)!=fields or not all(len(v)==1 for v in data.values()):
                    raise ValueError()
                data = {k:v[0].replace('\r\n','\n') if k=='text' else v[0] for k,v in data.items()}
            with s.lock:
                if not s.alive():
                    return self.reply(410,b'Session ended')
                profile = self.participant(api)
                if not profile:
                    return self.reply(401,b'Participant credential required')
                if not s.community_enabled or not s.community.allowed(profile['id']):
                    return self.reply(403,b'Community access required')
                ident = profile['id']
                if action=='post':
                    result=s.community.publish(ident,data['text'])
                elif action=='edit':
                    result=s.community.edit(ident,data['id'],data['text'])
                elif action=='comment':
                    result=s.community.comment(ident,data['id'],data['text'])
                elif action=='react':
                    result=s.community.react(ident,data['id'],data['reaction'])
                elif action=='send_message':
                    result=s.messages.send(ident,data['peer'],data['text'])
                elif action in ('block','unblock'):
                    s.messages.block(ident,data['peer'],action=='block'); result={'updated':True}
                elif action=='report_message':
                    s.messages.report(ident,data['id']); result={'reported':True}
                elif action=='delete_message':
                    s.messages.delete(ident,data['id']); result={'deleted':True}
                elif action=='game_invite':
                    result=s.games.create(ident,data['peer'],data['code'])
                elif action=='game_change':
                    result=s.games.change(ident,data['id'],data['choice'])
                elif action=='event_rsvp':
                    result=s.events.rsvp(ident,data['id'],data['choice'])
                elif action=='event_checkin':
                    result=s.events.checkin(ident,data['id'],data['choice'])
                elif action=='poll_vote':
                    result=s.polls.vote(ident,data['id'],data['choice'])
                elif action=='album_create':
                    result=s.albums.create(ident,data['title'])
                elif action in ('album_add','album_remove_photo','album_delete'):
                    result=s.albums.change(ident,data['id'],data.get('photo'),add=action=='album_add')
                elif action=='delete_photo':
                    s.media.moderate(data['id'],ident=ident); result={'deleted':True}
                elif action=='delete_comment':
                    s.community.delete_comment(data['id'],ident); result={'deleted':True}
                else:
                    s.community.delete(data['id'],ident); result={'deleted':True}
            if api:
                return self.json_reply(201 if action in ('post','comment','send_message','album_create','game_invite') else 200,result)
            return self.reply(303,b'Community updated',[('Location',s.path+'messages' if action in ('send_message','block','unblock','report_message','delete_message') else s.path+'albums' if action.startswith('album_') else s.path+'polls' if action=='poll_vote' else s.path+'games' if action.startswith('game_') else s.path+'events' if action in ('event_rsvp','event_checkin') else s.path)])
        except PermissionError:
            return self.reply(403,b'Community access required')
        except (ValueError, UnicodeError, TypeError, RecursionError):
            return self.reply(400,b'Invalid post or capacity reached')
        except sqlite3.Error:
            return self.reply(503,b'Community storage unavailable')

    def photo_route(self, path, kind):
        s = self.server.session
        for api, prefix in ((True, '/api/guest/v1/community/'), (False, s.path+'community/')):
            prefix += kind+'/'
            if path.startswith(prefix):
                return api, path[len(prefix):]
        return None

    def photo_get(self, api, photo):
        s = self.server.session
        with s.lock:
            if not s.alive():
                return self.reply(410,b'Session ended')
            profile = self.participant(api)
            if not profile:
                return self.reply(401,b'Participant credential required')
            if not s.community_enabled or not s.community.allowed(profile['id']):
                return self.reply(403,b'Community access required')
            raw = s.media.read(photo, profile['id'])
        if raw is None:
            return self.reply(404,b'Photo unavailable')
        return self.reply(200,raw,mime='image/jpeg')

    def photo_upload(self, api, post):
        s = self.server.session
        if not api and self.headers.get_all('Origin', []) != [s.origin]:
            return self.reply(403,b'Forbidden')
        lengths = self.headers.get_all('Content-Length', [])
        types = self.headers.get_all('Content-Type', [])
        if (self.headers.get_all('Transfer-Encoding', []) or len(lengths)!=1 or not re.fullmatch(r'[0-9]{1,8}', lengths[0])
                or not 0<int(lengths[0])<=community_media.MAX_UPLOAD+(0 if api else 4096) or len(types)!=1):
            return self.reply(400,b'Invalid upload size or framing')
        mime = types[0]
        if (api and mime not in ('image/jpeg','image/png')) or (not api and not re.fullmatch(r'multipart/form-data; boundary=(?:[A-Za-z0-9_-]{1,70}|"[A-Za-z0-9_-]{1,70}")',mime)):
            return self.reply(400,b'Invalid photo content type')
        try:
            s.community.post_id(post)
            with s.lock:
                if not s.alive():
                    return self.reply(410,b'Session ended')
                profile = self.participant(api)
                if not profile:
                    return self.reply(401,b'Participant credential required')
                if not s.community_enabled or not s.community.allowed(profile['id']):
                    return self.reply(403,b'Community access required')
            if not community_media.available():
                return self.reply(503,b'Optional Pillow photo support unavailable')
            # Only this authenticated endpoint expands the inherited header budget.
            self.rfile.raw.remaining = int(lengths[0])
            self.rfile.raw.deadline = time.monotonic() + 20
            raw = self.rfile.read(int(lengths[0]))
            if len(raw)!=int(lengths[0]):
                raise ValueError()
            if not api:
                boundary = mime.split('boundary=',1)[1].strip('"').encode('ascii')
                start = b'--'+boundary+b'\r\n'
                end = b'\r\n--'+boundary+b'--'
                if raw.endswith(end+b'\r\n'):
                    end += b'\r\n'
                if not raw.startswith(start) or not raw.endswith(end):
                    raise ValueError()
                head, sep, payload = raw[len(start):-len(end)].partition(b'\r\n\r\n')
                if not sep or len(head)>2048 or b'\r\n--'+boundary in payload:
                    raise ValueError()
                part = BytesParser(policy=policy.default).parsebytes(head+b'\r\n\r\n', headersonly=True)
                if (part.defects or len(part.get_all('Content-Disposition', []))!=1
                        or part.get_content_disposition()!='form-data' or part.get_param('name',header='content-disposition')!='photo'
                        or part.get('Content-Transfer-Encoding') is not None):
                    raise ValueError()
                raw = payload
            if not s.photo_slot.acquire(blocking=False):
                return self.reply(503,b'Photo processing busy; retry later')
            try:
                normalized = community_media.sanitize(raw)
            finally:
                s.photo_slot.release()
            with s.lock:
                if not s.alive():
                    return self.reply(410,b'Session ended')
                current = self.participant(api)
                if not current or current['id']!=profile['id']:
                    return self.reply(401,b'Participant credential required')
                if not s.community_enabled or not s.community.allowed(current['id']):
                    return self.reply(403,b'Community access required')
                result = s.media.upload(current['id'],post,normalized)
            return self.json_reply(201,result) if api else self.reply(303,b'Photo submitted',[('Location',s.path)])
        except PermissionError:
            return self.reply(403,b'Community access required')
        except (ValueError,TypeError,UnicodeError,RecursionError):
            return self.reply(400,b'Invalid photo or capacity reached')
        except sqlite3.Error:
            return self.reply(503,b'Community storage unavailable')

    def rsvp_operation(self, action, receipt=None):
        """Guest-only bearer-authenticated narrow RSVP protocol."""
        s = self.server.session
        try:
            data = None
            if action != 'lookup':
                lengths = self.headers.get_all('Content-Length', [])
                if (self.headers.get_all('Transfer-Encoding', []) or len(lengths)!=1
                        or not re.fullmatch(r'[0-9]{1,4}',lengths[0]) or not 0<int(lengths[0])<=2048
                        or self.headers.get_all('Content-Type',[])!=['application/json']):
                    return self.reply(400,b'Invalid request')
                raw = self.rfile.read(int(lengths[0]))
                if len(raw)!=int(lengths[0]):
                    return self.reply(400,b'Invalid request')
                def unique(pairs):
                    if len(pairs)!=len(dict(pairs)):
                        raise ValueError()
                    return dict(pairs)
                data = json.loads(raw,object_pairs_hook=unique)
            with s.lock:
                if not s.alive():
                    return self.reply(410,b'Session ended')
                profile = self.participant(True)
                if not profile:
                    return self.reply(401,b'Participant credential required')
                if not s.community_enabled or not s.community.allowed(profile['id']):
                    return self.reply(403,b'Community access required')
                ident = profile['id']
                if action == 'prepare':
                    result = {'intent':s.rsvp_sync.prepare(ident,data)}
                elif action == 'submit':
                    result = {'receipt':s.rsvp_sync.submit(ident,data)}
                else:
                    result = {'receipt':s.rsvp_sync.lookup(ident,*receipt)}
                return self.json_reply(200,result)
        except PermissionError:
            return self.reply(403,b'Community access required')
        except SyncConflict:
            return self.reply(409,b'RSVP intent conflict or authorization expired')
        except SyncUnavailable:
            return self.reply(404,b'RSVP event or receipt unavailable')
        except SyncCapacity:
            return self.reply(503,b'RSVP receipt capacity reached')
        except (ValueError,TypeError,UnicodeError,RecursionError):
            return self.reply(400,b'Invalid RSVP request')
        except sqlite3.Error:
            return self.reply(503,b'RSVP storage unavailable')

    def do_GET(self):
        if not self.permitted():
            return
        s = self.server.session
        try:
            path, sep, query = self.path.partition('?')
            receipt = re.fullmatch(r'/api/guest/v1/community/rsvp_receipt/([0-9a-f]{32})/([0-9a-f]{32})',path)
            if receipt and not sep:
                return self.rsvp_operation('lookup',receipt.groups())
            photo = self.photo_route(path,'photo')
            if photo and not sep:
                return self.photo_get(*photo)
            shared_route = self.photo_route(path,'event_route')
            if shared_route and not sep:
                api, eid = shared_route
                with s.lock:
                    profile = self.participant(api)
                    if not profile:
                        return self.reply(401,b'Participant credential required')
                    if not s.community_enabled or not s.community.allowed(profile['id']):
                        return self.reply(403,b'Community access required')
                    route = s.events.route(eid,profile['id'])
                    if route is None:
                        return self.reply(404,b'Shared route unavailable')
                    if api:
                        return self.json_reply(200,{'route':route,'revision':route_revision(route)})
                    return self.reply(200,s.events.gpx(route),[('Content-Disposition','attachment; filename="openrf-shared-hike.gpx"')],mime='application/gpx+xml')
            if path in ('/api/guest/v1/community/polls','/api/guest/v1/community/games','/api/guest/v1/community/events') and not sep:
                with s.lock:
                    profile = self.participant(True)
                    if not profile:
                        return self.reply(401,b'Participant credential required')
                    if not s.community_enabled or not s.community.allowed(profile['id']):
                        return self.reply(403,b'Community access required')
                    return self.json_reply(200,s.games.listing(profile['id']) if path.endswith('/games') else {'events':s.events.listing(profile['id'])} if path.endswith('/events') else {'polls':s.polls.listing(profile['id'])})
            if path == '/api/guest/v1/community/albums' and not sep:
                with s.lock:
                    profile = self.participant(True)
                    if not profile:
                        return self.reply(401,b'Participant credential required')
                    if not s.community_enabled or not s.community.allowed(profile['id']):
                        return self.reply(403,b'Community access required')
                    return self.json_reply(200,{'albums':s.albums.listing(profile['id'])})
            if path == '/api/guest/v1/community/photos' and not sep:
                with s.lock:
                    profile = self.participant(True)
                    if not profile:
                        return self.reply(401,b'Participant credential required')
                    if not s.community_enabled or not s.community.allowed(profile['id']):
                        return self.reply(403,b'Community access required')
                    return self.json_reply(200,{'photos':s.media.listing(profile['id']), 'upload_available':community_media.available()})
            if path in ('/api/guest/v1/me', '/api/guest/v1/capabilities', '/api/guest/v1/community/feed','/api/guest/v1/community/messages'):
                with s.lock:
                    profile = self.participant(True)
                    if not profile:
                        return self.reply(401,b'Participant credential required')
                    allowed = s.community_enabled and s.community.allowed(profile['id'])
                    if path.endswith('/capabilities') and not sep:
                        return self.json_reply(200, capabilities(allowed, allowed and community_media.available()))
                    if path.endswith('/me') and not sep:
                        if allowed:
                            profile['permissions'].append(COMMUNITY_GRANT)
                        return self.json_reply(200,profile)
                    if not path.endswith(('/feed','/messages')):
                        return self.reply(404,b'Not found')
                    if not allowed:
                        return self.reply(403,b'Community access required')
                    before = s.community.post_id(query[7:]) if sep and query.startswith('before=') else None
                    if sep and before is None:
                        return self.reply(400,b'Invalid cursor')
                    return self.json_reply(200,s.messages.inbox(profile['id'],before) if path.endswith('/messages') else s.community.feed(profile['id'],before))
            if self.path == '/':
                return self.reply(303, b'Guest portal', [('Location', s.path)])
            if path not in (s.path,s.path+'messages',s.path+'albums',s.path+'polls',s.path+'games',s.path+'events'):
                return self.reply(404, b'Not found')
            with s.lock:
                profile = self.participant(False)
                if profile:
                    if path in (s.path+'polls',s.path+'games',s.path+'events'):
                        if not s.community_enabled or not s.community.allowed(profile['id']):
                            return self.reply(403,b'Community access required')
                        if sep:
                            return self.reply(400,b'Invalid query')
                        section = path[len(s.path):]
                        content = self.games_page(profile) if section == 'games' else self.events_page(profile) if section == 'events' else self.poll_page(profile)
                        return self.page(content, profile=profile, community=True, section=section)
                    if path == s.path+'albums':
                        if not s.community_enabled or not s.community.allowed(profile['id']):
                            return self.reply(403,b'Community access required')
                        return self.page(self.album_page(profile,query), profile=profile, community=True, section='albums')
                    before = s.community.post_id(query[7:]) if sep and query.startswith('before=') else None
                    if sep and before is None:
                        return self.reply(400,b'Invalid cursor')
                    allowed = s.community_enabled and s.community.allowed(profile['id'])
                    section = path[len(s.path):]
                    content = (self.message_page(profile,before) if section == 'messages' else self.community_page(profile,before)) if allowed else '<div class="panel"><h2>Community unavailable</h2><p>Community access is not enabled for this session or participant. Ask the host.</p></div>'
                    return self.page(content, profile=profile, community=allowed, section=section)
            return self.page('<p>Verify the HTTPS certificate fingerprint with the host before entering any credential. Ask the host for a one-time invitation, including for lost-key recovery, or use your saved participant key. If your saved key no longer works, ask the host to verify your identity in person and issue a recovery invitation. Do not send your old key.</p><form class="panel" method="post" action="'+s.path+'pair"><h2>New participant</h2><label>Invitation code<input name="code" required maxlength="32" autocomplete="off" autocapitalize="none" spellcheck="false"></label><button>Join OpenRF</button></form><form class="panel" method="post" action="'+s.path+'login"><h2>Returning participant</h2><label>Participant key<input type="password" name="key" required maxlength="43" autocomplete="off" autocapitalize="none" spellcheck="false"></label><button>Reconnect</button></form>')
        except (ValueError, PermissionError):
            return self.reply(400,b'Invalid request')
        except sqlite3.Error:
            return self.reply(503, b'Participant storage unavailable')

    def do_POST(self):
        if not self.permitted():
            return
        s = self.server.session
        if self.path in ('/api/guest/v1/community/rsvp_prepare','/api/guest/v1/community/rsvp_submit'):
            return self.rsvp_operation('prepare' if self.path.endswith('_prepare') else 'submit')
        upload = self.photo_route(self.path,'upload')
        if upload:
            return self.photo_upload(*upload)
        for action in ('post','delete','edit','comment','delete_comment','react','send_message','block','unblock','report_message','delete_message','delete_photo','album_create','album_add','album_remove_photo','album_delete','poll_vote','game_invite','game_change','event_rsvp','event_checkin'):
            if self.path in (s.path+'community/'+action, '/api/guest/v1/community/'+action):
                return self.community_post(self.path.startswith('/api/'),action)
        api = self.path == '/api/guest/v1/pair'
        if not api and self.path not in (s.path+'pair', s.path+'login', s.path+'logout'):
            return self.reply(404, b'Not found')
        if not api and self.headers.get_all('Origin', []) != [s.origin]:
            return self.reply(403, b'Forbidden')
        if self.path == s.path+'logout':
            if (self.headers.get_all('Transfer-Encoding', []) or
                    self.headers.get_all('Content-Length', []) not in ([], ['0'])):
                return self.reply(400, b'Invalid request')
            return self.reply(303, b'Signed out', [('Location', s.path), ('Set-Cookie', s.sign_out(self.cookie_token()))])
        lengths = self.headers.get_all('Content-Length', [])
        mime = 'application/json' if api else 'application/x-www-form-urlencoded'
        if (self.headers.get_all('Transfer-Encoding', []) or len(lengths)!=1 or not re.fullmatch(r'[0-9]{1,4}', lengths[0])
                or not 0 < int(lengths[0]) <= 512 or self.headers.get_all('Content-Type', []) != [mime]):
            return self.reply(400, b'Invalid request')
        try:
            raw = self.rfile.read(int(lengths[0]))
            if len(raw) != int(lengths[0]):
                raise ValueError()
            field = 'key' if self.path == s.path+'login' else 'code'
            if api:
                def unique(pairs):
                    if len(pairs) != len(dict(pairs)):
                        raise ValueError()
                    return dict(pairs)
                data = json.loads(raw, object_pairs_hook=unique)
                if not isinstance(data,dict) or set(data)!={field} or not isinstance(data[field],str):
                    raise ValueError()
                value = data[field]
            else:
                data = parse_qs(raw.decode('ascii'), strict_parsing=True, max_num_fields=1, errors='strict')
                if set(data)!={field} or len(data[field])!=1:
                    raise ValueError()
                value = data[field][0]
            if field == 'key':
                profile = s.store.authenticate(value)
                if not profile:
                    return self.reply(401, b'Invalid or revoked credential')
                cookie = s.new_browser(profile)
                return self.reply(303, b'Signed in', [('Location', s.path), ('Set-Cookie', cookie)])
            result = s.pair(value)
            if not result:
                return self.reply(401, b'Invalid, expired or used invitation')
            profile, token = result
            if api:
                return self.json_reply(201, {'participant': profile, 'key': token})
            return self.page('<p>Joined as <strong>'+escape(profile['name'])+'</strong>.</p><p>Save this private participant key securely to reconnect after the host restarts the service. It is shown only once. Do not share it.</p><p><code>'+escape(token)+'</code></p><p><a href="'+s.path+'">Open participant profile / Community</a></p>', [('Set-Cookie', s.new_browser(profile))], profile=profile, title='Joined OpenRF')
        except (ValueError, UnicodeError, TypeError, IndexError, KeyError, OSError):
            return self.reply(400, b'Invalid request')
        except sqlite3.Error:
            return self.reply(503, b'Participant storage unavailable')
