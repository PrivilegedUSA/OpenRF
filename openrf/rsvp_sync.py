"""H6: atomic, session-fenced idempotent RSVP receipts, never a general queue."""
from contextlib import closing
from hashlib import sha256
import hmac
import json
import re
import secrets

from .community import Community
from .community_events import CHOICES
from .request_errors import RequestValidationError

ID = re.compile(r'[0-9a-f]{32}')
PROOF = re.compile(r'[0-9a-f]{64}')
TTL_SECONDS = 300
MAX_RECEIPTS = 4096
MAX_PARTICIPANT_RECEIPTS = 64
PREPARE_FIELDS = {'event_id', 'operation_id', 'choice'}
INTENT_FIELDS = PREPARE_FIELDS | {'epoch', 'participant_id', 'expected_revision', 'prior_choice',
                                 'expires_tick', 'proof'}
RECEIPT_FIELDS = {'epoch', 'participant_id', 'operation_id', 'event_id', 'choice',
                  'expected_revision', 'revision', 'committed_at', 'outcome'}


class SyncConflict(ValueError):
    """Expired, fenced, conflicting or unsupported current operation."""


class SyncUnavailable(ValueError):
    """Receipt not available to the current authorized participant."""


class SyncCapacity(ValueError):
    """Ledger full; do not evict accepted operations within the epoch."""


def _id(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def validate_prepare(value):
    if (not isinstance(value, dict) or set(value) != PREPARE_FIELDS
            or not _id(value['event_id']) or not _id(value['operation_id'])
            or value['choice'] not in (*CHOICES, 'withdraw')):
        raise ValueError('Invalid RSVP prepare request')
    return value


def validate_intent(value):
    if (not isinstance(value, dict) or set(value) != INTENT_FIELDS
            or not all(_id(value[key]) for key in ('epoch','participant_id','event_id','operation_id','expected_revision'))
            or value['choice'] not in (*CHOICES, 'withdraw')
            or value['prior_choice'] not in (*CHOICES, None)
            or type(value['expires_tick']) is not int or not 0 <= value['expires_tick'] < 2**63
            or not isinstance(value['proof'], str) or not PROOF.fullmatch(value['proof'])):
        raise ValueError('Invalid RSVP intent')
    return value


def validate_receipt(value, intent):
    from datetime import datetime, timezone
    if (not isinstance(value, dict) or set(value) != RECEIPT_FIELDS or value['outcome'] != 'applied'
            or not _id(value['revision']) or value['revision'] == intent['expected_revision']
            or any(value[k] != intent[k] for k in ('epoch','participant_id','operation_id','event_id','choice','expected_revision'))):
        raise ValueError('Unmatched RSVP receipt')
    stamp = value['committed_at']
    try:
        if (not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00',stamp)
                or datetime.fromisoformat(stamp).astimezone(timezone.utc).isoformat(timespec='seconds') != stamp):
            raise ValueError
    except (ValueError, OverflowError):
        raise ValueError('Invalid RSVP receipt timestamp') from None
    return value


class RSVPSync:
    """A new listener creates a new epoch; older requests cannot cross restart.

    Marker and receipts are in the same private DB as RSVP content, excluded
    from managed content backups. The proof key is never persisted.
    """
    def __init__(self, events, clock, deadline):
        self.events = events
        self.store = events.store
        self.clock = clock
        self.deadline = deadline
        self.epoch = secrets.token_hex(16)
        self.secret = secrets.token_bytes(32)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS community_rsvp_epoch (slot INTEGER PRIMARY KEY CHECK(slot=1), epoch TEXT NOT NULL)')
            db.execute('''CREATE TABLE IF NOT EXISTS community_rsvp_receipts (
                epoch TEXT NOT NULL, participant_id TEXT NOT NULL, operation_id TEXT NOT NULL,
                event_id TEXT NOT NULL, credential_tag TEXT NOT NULL, intent_digest TEXT NOT NULL,
                receipt_json TEXT NOT NULL, PRIMARY KEY(epoch,participant_id,operation_id))''')
            db.execute('''CREATE TRIGGER IF NOT EXISTS community_rsvp_receipt_forget AFTER DELETE ON guest_participants_v2
                BEGIN DELETE FROM community_rsvp_receipts WHERE participant_id=OLD.id; END''')
            db.execute('INSERT OR REPLACE INTO community_rsvp_epoch VALUES (1,?)',(self.epoch,))
            # Only after the persistent fence changes; no active epoch eviction.
            db.execute('DELETE FROM community_rsvp_receipts WHERE epoch<>?',(self.epoch,))

    def _active(self, db):
        row = db.execute('SELECT epoch FROM community_rsvp_epoch WHERE slot=1').fetchone()
        if not row or row[0] != self.epoch or self.clock() >= self.deadline:
            raise SyncConflict('RSVP operation epoch ended')

    def _credential(self, db, ident):
        if not self.events.community._allowed(db, ident):
            raise PermissionError('Community access required')
        row = db.execute('SELECT secret_hash FROM guest_participants_v2 WHERE id=?',(ident,)).fetchone()
        if not row:
            raise PermissionError('Community access required')
        return hmac.new(self.secret, b'credential:'+row[0].encode('ascii'), sha256).hexdigest()

    def _proof(self, intent, tag):
        content = {key: value for key,value in intent.items() if key != 'proof'}
        return hmac.new(self.secret, b'intent:'+tag.encode('ascii')+b':'+_canonical(content), sha256).hexdigest()

    def _existing(self, db, ident, operation_id):
        return db.execute('SELECT event_id,credential_tag,intent_digest,receipt_json FROM community_rsvp_receipts WHERE epoch=? AND participant_id=? AND operation_id=?',
                          (self.epoch,ident,operation_id)).fetchone()

    def _state(self, db, ident, event_id):
        try:
            return self.events._rsvp_state(db, ident, event_id)
        except RequestValidationError:
            raise SyncUnavailable('Event unavailable') from None

    def prepare(self, ident, value):
        validate_prepare(value)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN')
            self._active(db)
            tag = self._credential(db, ident)
            prior, revision = self._state(db, ident, value['event_id'])
            if self._existing(db, ident, value['operation_id']):
                raise SyncConflict('Operation ID already committed; look up receipt')
            expires = min(int(self.clock())+TTL_SECONDS,int(self.deadline))
            if expires <= self.clock():
                raise SyncConflict('RSVP authorization expired')
            intent = {**value, 'epoch':self.epoch,'participant_id':ident,'expected_revision':revision,
                      'prior_choice':prior,'expires_tick':expires}
            return {**intent,'proof':self._proof(intent,tag)}

    def submit(self, ident, intent):
        validate_intent(intent)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self._active(db)
            tag = self._credential(db, ident)
            if intent['epoch'] != self.epoch or intent['participant_id'] != ident:
                raise SyncConflict('RSVP identity or epoch changed')
            if self.clock() >= intent['expires_tick'] or not hmac.compare_digest(intent['proof'],self._proof(intent,tag)):
                raise SyncConflict('RSVP authorization expired or changed')
            prior, version = self._state(db, ident, intent['event_id'])
            intent_digest = sha256(_canonical(intent)).hexdigest()
            existing = self._existing(db, ident, intent['operation_id'])
            if existing:
                if existing[:3] != (intent['event_id'],tag,intent_digest):
                    raise SyncConflict('Operation ID already used for a different intent')
                return validate_receipt(json.loads(existing[3]),intent)
            if (prior, version) != (intent['prior_choice'],intent['expected_revision']):
                raise SyncConflict('RSVP changed; refresh before configuring a new intent')
            if (db.execute('SELECT count(*) FROM community_rsvp_receipts WHERE epoch=?',(self.epoch,)).fetchone()[0] >= MAX_RECEIPTS
                    or db.execute('SELECT count(*) FROM community_rsvp_receipts WHERE epoch=? AND participant_id=?',(self.epoch,ident)).fetchone()[0] >= MAX_PARTICIPANT_RECEIPTS):
                raise SyncCapacity('RSVP receipt capacity reached; existing receipts retained')
            revision = self.events._rsvp_apply(db, ident, intent['event_id'], intent['choice'])
            receipt = {key:intent[key] for key in ('epoch','participant_id','operation_id','event_id','choice','expected_revision')}
            receipt.update(revision=revision,committed_at=Community.now(),outcome='applied')
            # Mutation, version and receipt commit together; errors roll all back.
            db.execute('INSERT INTO community_rsvp_receipts VALUES (?,?,?,?,?,?,?)',
                       (self.epoch,ident,intent['operation_id'],intent['event_id'],tag,intent_digest,
                        _canonical(receipt).decode('ascii')))
            return receipt

    def lookup(self, ident, epoch, operation_id):
        if not _id(epoch) or not _id(operation_id):
            raise ValueError('Invalid RSVP receipt identifier')
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN')
            self._active(db)
            tag = self._credential(db, ident)
            if epoch != self.epoch:
                raise SyncConflict('RSVP receipt epoch ended; current outcome unknown')
            row = self._existing(db, ident, operation_id)
            if not row or not hmac.compare_digest(row[1],tag):
                raise SyncUnavailable('RSVP receipt unavailable')
            self._state(db, ident, row[0])
            return json.loads(row[3])
