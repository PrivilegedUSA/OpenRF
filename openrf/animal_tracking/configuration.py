"""Experimental direct-USB collar configuration; no remote administration."""
import re
import secrets
import time
from ..request_errors import RequestValidationError
from .positions import receiver_scope

MIN_INTERVAL = 120
MAX_INTERVAL = 86400


class CollarConfiguration:
    def __init__(self):
        self.ticket = None
        self.attempt = None
        self.blocked_generation = None

    def operate(self, manager, repo, body):
        action = body.get('action')
        keys = {'action', 'confirm', 'animal_id', 'assignment_id', 'revision'}
        if action == 'apply':
            keys |= {'ticket', 'interval_seconds'}
        if (action not in ('read', 'apply') or set(body) != keys or body.get('confirm') is not True
                or any(type(body[k]) is not int or not 0 < body[k] < 2**53 for k in ('animal_id', 'assignment_id', 'revision'))):
            raise RequestValidationError('Confirm a specific authorized collar configuration operation.')
        if action == 'apply' and (type(body['interval_seconds']) is not int or not MIN_INTERVAL <= body['interval_seconds'] <= MAX_INTERVAL
                                  or not isinstance(body['ticket'], str) or not re.fullmatch(r'[0-9a-f]{32}', body['ticket'])):
            raise RequestValidationError('Choose a position broadcast interval of 120–86400 seconds and read first.')
        if not manager._operation_lock.acquire(blocking=False):
            raise RequestValidationError('Mesh connection is busy; retry after it finishes.')
        try:
            with manager._lock:
                manager._collar_config_busy = True
                bridge, generation = manager._bridge, manager._generation
                if manager._closed or manager._state != 'CONNECTED' or manager._mode != 'normal':
                    raise RequestValidationError('Connect the authorized collar directly by USB in Normal mode.')
                scope = receiver_scope(getattr(bridge, 'interface', None))
                with repo._lock, repo._connect() as db:
                    row = db.execute('''SELECT a.collar_id FROM animal_collar_assignments a
                        JOIN animal_profiles p ON p.id=a.animal_id WHERE a.id=? AND a.animal_id=?
                        AND p.revision=? AND a.retired_at_utc IS NULL''',
                        (body['assignment_id'], body['animal_id'], body['revision'])).fetchone()
                if not row or scope != 'meshtastic-' + row['collar_id'][1:]:
                    raise RequestValidationError('Assignment changed or connected USB node is not the selected collar.')
                collar = row['collar_id']
                identity = (body['animal_id'], body['assignment_id'], collar)
                if self.blocked_generation == generation:
                    raise RequestValidationError('A write was attempted on this connection. Disconnect and reconnect the same collar to read back.')
                if not callable(getattr(bridge, 'collar_position_config', None)) or not callable(getattr(bridge, 'write_collar_interval', None)):
                    raise RequestValidationError('This receiver driver does not support direct collar configuration.')
            # No manager/repository lock across SDK calls; connection changes are serialized by operation_lock.
            try:
                current, fingerprint = bridge.collar_position_config(collar)
            except (Exception, SystemExit) as exc:
                self.ticket = None
                raise RequestValidationError('Position configuration unavailable from this SDK/device. No write attempted.') from exc
            result = dict(kind='OPENRF_COLLAR_CONFIGURATION', collar_id=collar, animal_id=identity[0],
                          assignment_id=identity[1], interval_seconds=current, requested_seconds=None,
                          state='CONNECTION_SNAPSHOT', ticket=None, identity_verified=False)
            if action == 'read':
                if self.attempt and self.attempt[0] == identity and self.attempt[1] != generation:
                    requested = self.attempt[2]
                    result.update(requested_seconds=requested, state='RECONNECTED_MATCH' if current == requested else 'RECONNECTED_MISMATCH')
                    self.attempt = None
                token = secrets.token_hex(16)
                self.ticket = (token, identity, body['revision'], generation, fingerprint, time.monotonic()+60)
                result['ticket'] = token
                return result
            ticket, self.ticket = self.ticket, None
            if (not ticket or not secrets.compare_digest(ticket[0], body['ticket']) or
                    ticket[1:5] != (identity, body['revision'], generation, fingerprint) or time.monotonic() > ticket[5]):
                raise RequestValidationError('Configuration review expired or changed. Read again before applying.')
            requested = body['interval_seconds']
            if requested == current:
                result.update(state='UNCHANGED', requested_seconds=requested)
                return result
            # Recheck authorization after SDK snapshot before any write. Do not hold repo lock during SDK callbacks.
            with manager._lock, repo._lock, repo._connect() as db:
                if manager._mode != 'normal' or not db.execute('''SELECT 1 FROM animal_collar_assignments a JOIN animal_profiles p ON p.id=a.animal_id
                    WHERE a.id=? AND a.animal_id=? AND a.collar_id=? AND p.revision=? AND a.retired_at_utc IS NULL''',
                    (identity[1], identity[0], collar, body['revision'])).fetchone():
                    raise RequestValidationError('Assignment or mode changed. No write attempted.')
                self.blocked_generation = generation
                self.attempt = (identity, generation, requested)
            result.update(state='REQUESTED_UNVERIFIED', requested_seconds=requested)
            try:
                bridge.write_collar_interval(collar, fingerprint, requested)
            except (Exception, SystemExit):
                result['state'] = 'WRITE_OUTCOME_UNKNOWN'
            return result
        finally:
            with manager._lock:
                manager._collar_config_busy = False
            manager._operation_lock.release()
