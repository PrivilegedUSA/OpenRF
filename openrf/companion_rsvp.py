"""One explicit private reference RSVP intent; never auto-replay a submission."""
import json
import os
import secrets

from .companion_cache import _locked, _private, _scope
from .companion_trust import CompanionError, _json
from .rsvp_sync import validate_intent, validate_receipt

FILENAME = 'rsvp-intent-v1.json'
TEMPFILE = '.rsvp-intent-v1.tmp'
MAX_BYTES = 8192
FORMAT = 'openrf-companion-rsvp-intent'


def _load(fd):
    if fd is None:
        return None
    try:
        file = os.open(FILENAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    except FileNotFoundError:
        return None
    with os.fdopen(file,'rb') as stream:
        _private(os.fstat(stream.fileno()),directory=False)
        value = _json(stream.read(MAX_BYTES+1),MAX_BYTES)
    try:
        if (not isinstance(value,dict) or set(value)!={'format','version','scope','state','intent','receipt'}
                or value['format']!=FORMAT or type(value['version']) is not int or value['version']!=1
                or value['state'] not in ('READY','UNKNOWN','APPLIED')
                or not isinstance(value['scope'],dict)
                or set(value['scope'])!={'host','certificate_sha256','participant_id'}):
            raise ValueError
        validate_intent(value['intent'])
        if value['scope']['participant_id'] != value['intent']['participant_id']:
            raise ValueError
        if value['state']=='APPLIED':
            validate_receipt(value['receipt'],value['intent'])
        elif value['receipt'] is not None:
            raise ValueError
        return value
    except ValueError:
        raise CompanionError('Invalid private RSVP intent record; do not resend') from None


def _save(fd,value):
    raw = json.dumps(value,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')
    if len(raw)>MAX_BYTES:
        raise CompanionError('RSVP intent exceeds private storage bound')
    try:
        os.unlink(TEMPFILE,dir_fd=fd)
    except FileNotFoundError:
        pass
    file = os.open(TEMPFILE,os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,0o600,dir_fd=fd)
    try:
        with os.fdopen(file,'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(TEMPFILE,FILENAME,src_dir_fd=fd,dst_dir_fd=fd)
        os.fsync(fd)
    finally:
        try:
            os.unlink(TEMPFILE,dir_fd=fd)
        except FileNotFoundError:
            pass


def _match(record,scope):
    if not record:
        raise CompanionError('No saved RSVP intent')
    if record['scope']!=scope:
        raise CompanionError('RSVP intent belongs to another base or participant')


def _check_identity(client,key,scope):
    if client.me(key)['id']!=scope['participant_id']:
        raise CompanionError('Participant key does not match selected RSVP identity')


def _view(record):
    # Never print the proof or bearer. Receipt documents application then, not
    # current RSVP or arrival. Unknown remains unknown even when cleared.
    intent = record['intent']
    return {'state':record['state'],'scope':record['scope'],
            'operation_id':intent['operation_id'],'event_id':intent['event_id'],
            'choice':intent['choice'],'prior_choice':intent['prior_choice'],
            'receipt':record['receipt'],
            'warning':'RSVP intent or historical receipt only; current event and RSVP may have changed.'}


def prepare(path,client,key,participant_id,event_id,choice,*,consent=False):
    if consent is not True:
        raise CompanionError('Explicit consent to private RSVP intent retention required')
    scope = _scope(client,participant_id)
    with _locked(path,create=True) as fd:
        if _load(fd) is not None:
            raise CompanionError('Existing RSVP intent must be reconciled or explicitly cleared first')
        _check_identity(client,key,scope)
        intent = client.prepare_rsvp(key,event_id,choice,secrets.token_hex(16))
        if intent['participant_id']!=participant_id:
            raise CompanionError('RSVP intent identity mismatch')
        record = {'format':FORMAT,'version':1,'scope':scope,'state':'READY','intent':intent,'receipt':None}
        _save(fd,record)
        return _view(record)


def submit(path,client,key,participant_id,*,confirm=False):
    if confirm is not True:
        raise CompanionError('Explicit confirmation required to submit saved RSVP intent')
    scope = _scope(client,participant_id)
    with _locked(path) as fd:
        record = _load(fd)
        _match(record,scope)
        if record['state']!='READY':
            raise CompanionError('RSVP already attempted; look up receipt, never resend automatically')
        _check_identity(client,key,scope)
        # Persist uncertainty before any mutation bytes are sent. Failures,
        # even unconfirmed rejection, do not cause a second submit.
        record['state']='UNKNOWN'
        _save(fd,record)
        receipt = client.submit_rsvp(key,record['intent'])
        record.update(state='APPLIED',receipt=receipt)
        _save(fd,record)
        return _view(record)


def lookup(path,client,key,participant_id):
    scope = _scope(client,participant_id)
    with _locked(path) as fd:
        record = _load(fd)
        _match(record,scope)
        if record['state']=='READY':
            raise CompanionError('RSVP has not been attempted')
        _check_identity(client,key,scope)
        receipt = client.lookup_rsvp(key,record['intent'])
        record.update(state='APPLIED',receipt=receipt)
        _save(fd,record)
        return _view(record)


def status(path,client,participant_id):
    scope = _scope(client,participant_id)
    with _locked(path) as fd:
        record = _load(fd)
        _match(record,scope)
        return _view(record)


def clear(path,*,confirm=False):
    if confirm is not True:
        raise CompanionError('Explicit clear confirmation required; clearing does not undo a possible RSVP')
    with _locked(path) as fd:
        if fd is not None:
            for name in (FILENAME,TEMPFILE):
                try:
                    os.unlink(name,dir_fd=fd)
                except FileNotFoundError:
                    pass
            os.fsync(fd)
