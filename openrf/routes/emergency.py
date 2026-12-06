"""Existing emergency HTTP handlers, extracted from the private API dispatcher."""
from ..request_errors import RequestValidationError
from functools import partial
from ..router import Route
from ..transport_status import transport_status
from ..mesh import MeshError
from ..reticulum_lan import ReticulumError
from ..emergency_packs import STARTER_PACK
from ..emergency_backup import available as backup_crypto_available
from ..emergency_dashboard import build_dashboard
from ..emergency_protocol import compose_ack
from ..emergency_protocol import compose as compose_checkin_frame
from ..emergency_sos import compose_draft
from ..emergency_backup import inspect as inspect_emergency_backup
import json
from ..emergency_backup import create as make_emergency_backup
from ..emergency_protocol import parse as parse_checkin_frame
from urllib.parse import parse_qs
from urllib.parse import urlparse
from ..reticulum_lan import validate_message as validate_lxmf_message
from ..mesh import validate_send as validate_mesh_send

def get_emergency_outbox(self, body, path):
    return self._json(200,{'entries':self.server.emergency_store.outbox(),
        'note':'Local queue only; entries are NEVER sent automatically.'})


def get_emergency_teams(self, body, path):
    return self._json(200,{'members':self.server.emergency_store.team_members(),
        'note':'Saved locally; no location or message is automatically shared with a group.'})


def get_emergency_checkins(self, body, path):
    return self._json(200,{'checkins':self.server.emergency_store.checkins(),
        'note':'Locally saved self or secondhand reports, not authenticated live device positions.'})


def get_emergency_dashboard(self, body, path):
    store=self.server.emergency_store
    return self._json(200,build_dashboard(store.checkins(),store.inbox_candidates(),
        store.outbox(),store.team_members(),transport_status(self.server.mesh_manager),
        transport_status(self.server.reticulum_manager)))


def get_emergency_backup_status(self, body, path):
    return self._json(200,{'available':backup_crypto_available(),
        'max_database_bytes':16*1024*1024,'restore_available':False,
        'offline_restore_cli_available':True,
        'restore_preview_command':'python3 -m openrf.restore --preview --backup /path/to/backup.orfbak',
        'restore_command':'python3 -m openrf.restore --backup /path/to/backup.orfbak',
        'scope':'OpenRF primary SQLite database only; not map caches, external radio histories or local files',
        'note':'Mesh node history is stored separately and not included. Encryption requires optional cryptography library. Stop OpenRF fully before CLI restore; a safety copy is retained. Passphrase is never saved.'})


def get_emergency_preflight(self, body, path):
    return self._json(200,{'checks':self.server.emergency_store.preflight(),
        'note':'Manual confirmations are local and historical; not proof of live hardware readiness.'})


def get_emergency_inbox(self, body, path):
    candidates=self.server.emergency_store.inbox_candidates()
    for candidate in candidates:
        candidate['protocol']=parse_checkin_frame(candidate['body'])
    return self._json(200,{'candidates':candidates,
        'note':'Radio messages require review; no verified person or position.'})


def get_emergency_checkins_geojson(self, body, path):
    features=[]
    for row in self.server.emergency_store.checkins():
        if row['latitude'] is None or row['longitude'] is None:
            continue
        features.append({'type':'Feature','geometry':{'type':'Point',
            'coordinates':[row['longitude'],row['latitude']]},'properties':{
            'person':row['person'],'status':row['status'],'source':row['source'],
            'recorded_utc':row['recorded_utc'],'accuracy_m':row['accuracy_m'],
            'warning':'Stored reported position; NOT live or independently verified'}})
    return self._json(200,{'type':'FeatureCollection','features':features})


def get_emergency_transport_readiness(self, body, path):
    mesh=transport_status(self.server.mesh_manager)
    reticulum=transport_status(self.server.reticulum_manager)
    return self._json(200,{
        'meshtastic':{'service_available':mesh['service_available'],'ready_for_operator_send':mesh['connected'] and mesh['mode']=='normal',
                      'connected':mesh['connected'],'mode':mesh['mode'],
                      'note':'USB connection is not proof of RF reachability.'},
        'reticulum':{'service_available':reticulum['service_available'],'ready_for_operator_send':reticulum['enabled'],
                     'enabled':reticulum['enabled'],
                     'note':'An enabled Reticulum process is not proof of path or recipient delivery.'},
        'outbox_mode':'MANUAL_SEND_ONLY','automatic_retry':False})


def get_emergency_packs_starter(self, body, path):
    raw = json.dumps(STARTER_PACK,ensure_ascii=False,indent=2).encode('utf-8')
    return self._send(200,raw,'application/json; charset=utf-8',
                      {'Content-Disposition':'attachment; filename="openrf-field-readiness-starter.json"'})


def get_emergency_library(self, body, path):
    query = parse_qs(urlparse(self.path).query).get('q',[''])[0]
    try:
        return self._json(200, {'references':self.server.emergency_store.search_references(query),
                                'notice':'Locally saved user references; verify source, date and accuracy.'})
    except RequestValidationError as exc:
        return self._error(400,str(exc))


def get_emergency_records(self, body, path):
    return self._json(200, {'records': self.server.emergency_store.list(),
                            'transmission_available': False,
                            'message': 'SOS drafts are stored locally; no emergency transmission is configured.'})


def post_emergency_packs_install(self, body, path):
    return self._json(200, self.server.emergency_store.install_pack(body))


def post_emergency_sos_draft(self, body, path):
    return self._json(201, {'record':self.server.emergency_store.add(compose_draft(body)),
                            'transmitted':False})


def post_emergency_protocol_prepare(self, body, path):
    frame=compose_checkin_frame(body)
    record=self.server.emergency_store.add({'kind':'sos_draft',
        'title':f'ORF1 check-in · {body["person"].strip()}',
        'details':frame['text']})
    return self._json(201,{'frame':frame,'draft_id':record['id'],'sent':False,
        'note':'Prepared only; queue by explicit action, then send manually.'})


def post_emergency_protocol_ack(self, body, path):
    if set(body)!={'message_id'}:
        raise RequestValidationError('Provide message_id only')
    return self._json(200,{'text':compose_ack(body['message_id']),'sent':False,
        'note':'Text acknowledgment draft only; no reply transmitted.'})


def post_emergency_preflight(self, body, path):
    if set(body)!={'key','checked'}:
        raise RequestValidationError('Preflight requires key and checked only')
    return self._json(200,self.server.emergency_store.set_preflight(body['key'],body['checked']))


def post_emergency_backup_create(self, body, path):
    if set(body)!={'passphrase'}:
        raise RequestValidationError('Backup requires passphrase only')
    encrypted=make_emergency_backup(self.server.repository.path,body['passphrase'])
    return self._send(200,encrypted,'application/octet-stream',
        {'Content-Disposition':'attachment; filename="openrf-private-backup.orfbak"'})


def post_emergency_backup_inspect(self, body, path):
    if set(body)!={'passphrase','bundle'} or not isinstance(body['bundle'],str):
        raise RequestValidationError('Preview requires passphrase and encrypted bundle')
    return self._json(200,inspect_emergency_backup(body['bundle'].encode('utf-8'),body['passphrase']))


def post_emergency_outbox(self, body, path):
    if set(body)!={'draft_id','transport','destination','channel','text'}:
        raise RequestValidationError('Invalid offline queue fields')
    draft_id=body['draft_id']
    if type(draft_id) is not int or not 1<=draft_id<=2_147_483_647:
        raise RequestValidationError('Invalid SOS draft ID')
    if body['transport']=='meshtastic':
        if body['destination']=='^all':
            raise RequestValidationError('Emergency queue requires a direct recipient')
        try:
            selected=validate_mesh_send({'text':body['text'],'destination':body['destination'],'channel':body['channel']})
        except MeshError as exc:
            return self._error(exc.status,str(exc),exc.code)
    elif body['transport']=='reticulum':
        if body['channel'] is not None:
            raise RequestValidationError('Reticulum queue does not use a channel')
        try:
            selected=validate_lxmf_message({'text':body['text'],'destination':body['destination']})
        except ReticulumError as exc:
            return self._error(exc.status,str(exc),exc.code)
        selected['channel']=None
    else:
        raise RequestValidationError('Unknown emergency transport')
    return self._json(201,{'entry':self.server.emergency_store.queue_message(draft_id,body['transport'],
        selected['destination'],selected['channel'],selected['text']),
        'sent':False,'note':'Stored locally only. Requires an explicit later send.'})


def post_emergency_teams(self, body, path):
    if set(body)!={'group_name','alias','transport','destination','channel'}:
        raise RequestValidationError('Invalid team member fields')
    if body['transport']=='meshtastic':
        if body['destination']=='^all':
            raise RequestValidationError('Team members must have direct radio addresses')
        try:
            selected=validate_mesh_send({'text':'Team address check',
                'destination':body['destination'],'channel':body['channel']})
        except MeshError as exc:
            return self._error(exc.status,str(exc),exc.code)
    elif body['transport']=='reticulum':
        if body['channel'] is not None:
            raise RequestValidationError('Reticulum does not use channel indices')
        try:
            selected=validate_lxmf_message({'text':'Team address check','destination':body['destination']})
        except ReticulumError as exc:
            return self._error(exc.status,str(exc),exc.code)
        selected['channel']=None
    else:
        raise RequestValidationError('Unsupported group transport')
    return self._json(201,{'member':self.server.emergency_store.add_team_member(
        body['group_name'],body['alias'],body['transport'],selected['destination'],selected['channel'])})


def post_emergency_teams_queue(self, body, path):
    if set(body)!={'group_name','draft_id','text'} or type(body['draft_id']) is not int or not isinstance(body['text'],str):
        raise RequestValidationError('Invalid team queue fields')
    members=sorted((m for m in self.server.emergency_store.team_members() if m['group_name']==body['group_name']),key=lambda item:item['id'])
    deliveries=[{'member_id':member['id'],'text':body['text']} for member in members]
    return self._json(201,self.server.emergency_store.queue_team(body['draft_id'],body['group_name'],deliveries))


def post_emergency_checkins(self, body, path):
    return self._json(201,{'checkin':self.server.emergency_store.add_checkin(body),
                           'shared':False,'sent':False})


def post_emergency_inbox_scan(self, body, path):
    if body:
        raise RequestValidationError('Inbox scan requires an empty object')
    snapshots = {}
    unavailable = []
    for name, manager in (('meshtastic', self.server.mesh_manager),
                          ('reticulum', self.server.reticulum_manager)):
        if manager is None:
            unavailable.append(name)
        else:
            snapshots[name] = manager.messages()
    count = sum(self.server.emergency_store.import_radio_candidates(name, snapshot.get('messages', []))
                for name, snapshot in snapshots.items())
    return self._json(200,{'new_candidates':count,'sent':False,'automatic_monitoring':False,
                           'unavailable_transports':unavailable})


def post_emergency_sos_handoff(self, body, path):
    if set(body) != {'draft_id','transport','destination','channel','text'}:
        raise RequestValidationError('Invalid emergency handoff fields')
    draft_id=body['draft_id']
    if type(draft_id) is not int or draft_id<1 or draft_id>2_147_483_647:
        raise RequestValidationError('Invalid SOS draft ID')
    if not self.server.emergency_store.get_sos_draft(draft_id):
        return self._error(404,'Unsent SOS draft not found')
    transport=body['transport']
    destination=body['destination']
    if not isinstance(destination,str):
        raise RequestValidationError('Invalid recipient')
    if transport == 'meshtastic':
        if self.server.mesh_manager is None:
            return self._error(503, 'Meshtastic transport unavailable; no send attempted', 'feature_unavailable')
        if destination == '^all':
            raise RequestValidationError('Emergency handoff requires a specific Meshtastic node, not broadcast')
        try:
            validated=validate_mesh_send({'text':body['text'],'destination':destination,'channel':body['channel']})
        except MeshError as exc:
            return self._error(exc.status,str(exc),exc.code)
        try:
            result=self.server.mesh_manager.send(validated)
        except MeshError as exc:
            self.server.emergency_store.record_send_attempt(draft_id,transport,destination,'SEND_FAILED_NOT_DELIVERED',
                                                            text=validated['text'],channel=validated['channel'])
            return self._error(exc.status,str(exc),exc.code)
        status='SUBMITTED_TO_RADIO_NOT_DELIVERED' if result.get('submitted_to_radio') else 'SEND_FAILED_NOT_DELIVERED'
    elif transport == 'reticulum':
        if self.server.reticulum_manager is None:
            return self._error(503, 'Reticulum transport unavailable; no send attempted', 'feature_unavailable')
        if body['channel'] is not None:
            raise RequestValidationError('Reticulum handoff does not use a Meshtastic channel')
        try:
            validated=validate_lxmf_message({'text':body['text'],'destination':destination})
        except ReticulumError as exc:
            return self._error(exc.status,str(exc),exc.code)
        try:
            result=self.server.reticulum_manager.send(validated)
        except ReticulumError as exc:
            self.server.emergency_store.record_send_attempt(draft_id,transport,destination,'SEND_FAILED_NOT_DELIVERED',
                                                            text=validated['text'])
            return self._error(exc.status,str(exc),exc.code)
        status=result.get('status')
        if status not in ('QUEUED_WITH_LXMF_NOT_DELIVERED','PATH_REQUESTED_NOT_SENT','NO_RECALLED_IDENTITY_NOT_SENT'):
            status='SEND_FAILED_NOT_DELIVERED'
    else:
        raise RequestValidationError('Choose Meshtastic or Reticulum')
    attempt=self.server.emergency_store.record_send_attempt(draft_id,transport,destination,status,
        text=validated['text'],channel=validated['channel'] if transport=='meshtastic' else None,
        packet_id=result.get('packet_id') if transport=='meshtastic' else None)
    return self._json(202,{'attempt':attempt,'delivered_to_person':False,
                           'note':'Radio submission or LXMF queueing is NOT a confirmed human receipt.'})


def post_emergency_library(self, body, path):
    return self._json(201, {'reference':self.server.emergency_store.add_reference(body)})


def post_emergency_records(self, body, path):
    return self._json(201, {'record': self.server.emergency_store.add(body)})



def get_attempts(self, body, route_match):
    from ..mesh import MeshError
    import logging
    import sqlite3
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident=path.rsplit('/',1)[-1]
    if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
        return self._error(400,'Invalid emergency draft ID')
    try:
        if self.server.mesh_manager is not None:
            mesh_history=self.server.mesh_manager.messages()
            self.server.emergency_store.refresh_mesh_receipts(mesh_history.get('messages',[]))
    except (MeshError, OSError, sqlite3.Error):
        logging.warning('Could not reconcile emergency Meshtastic routing receipts')
    return self._json(200,{'attempts':self.server.emergency_store.send_attempts(int(ident)),
                           'note':'Meshtastic routing ACK is NOT recipient reading confirmation. Reticulum remains queue/route status only.'})


def post_inbox_review(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    parts=path.split('/')
    if len(parts)!=6 or not parts[4].isascii() or not parts[4].isdecimal() or len(parts[4])>10:
        raise RequestValidationError('Invalid inbox entry')
    return self._json(200,self.server.emergency_store.review_radio_candidate(int(parts[4]),parts[5],body))


def post_outbox_action(self, body, route_match):
    from ..mesh import MeshError
    from ..reticulum_lan import ReticulumError
    import logging
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    segments=path.split('/')
    if len(segments)!=6 or not segments[4].isascii() or not segments[4].isdecimal() or len(segments[4])>10:
        raise RequestValidationError('Invalid outbox request')
    entry_id=int(segments[4]);action=segments[5]
    if body:
        raise RequestValidationError('Outbox action requires an empty object')
    if action=='prepare-retry':
        changed=self.server.emergency_store.prepare_queued_retry(entry_id)
        return self._json(200 if changed else 409,{'ready':changed,'sent':False})
    if action!='send':
        return self._error(404,'Unknown outbox action')
    allowed = tuple(name for name, manager in (('meshtastic', self.server.mesh_manager),
                    ('reticulum', self.server.reticulum_manager)) if manager is not None)
    entry=self.server.emergency_store.claim_queued(entry_id, allowed_transports=allowed)
    if entry is None:
        return self._error(409,'Outbox item is not ready or its transport is unavailable. No transmission attempted.')
    status='SEND_FAILED_NOT_DELIVERED'
    result={}
    try:
        if entry['transport']=='meshtastic':
            result=self.server.mesh_manager.send({'text':entry['outbound_text'],
                'destination':entry['destination'],'channel':entry['channel']})
            status='SUBMITTED_TO_RADIO_NOT_DELIVERED' if result.get('submitted_to_radio') else status
        else:
            result=self.server.reticulum_manager.send({'text':entry['outbound_text'],
                'destination':entry['destination']})
            value=result.get('status')
            if value in ('QUEUED_WITH_LXMF_NOT_DELIVERED','PATH_REQUESTED_NOT_SENT','NO_RECALLED_IDENTITY_NOT_SENT'):
                status=value
    except (MeshError,ReticulumError) as exc:
        logging.info('Explicit emergency queued send failed: %s',exc.code)
    except Exception as exc:
        logging.warning('Unexpected emergency queued send failure (%s)', type(exc).__name__)
    self.server.emergency_store.finish_queued(entry_id,status)
    attempt=self.server.emergency_store.record_send_attempt(entry['draft_id'],entry['transport'],
        entry['destination'],status,text=entry['outbound_text'],channel=entry['channel'],
        packet_id=result.get('packet_id') if entry['transport']=='meshtastic' else None)
    return self._json(202,{'outbox_id':entry_id,'attempt':attempt,'delivered_to_person':False,
        'note':'Submission/queueing does not prove recipient delivery.'})


def post_checklist(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident = path.rsplit('/', 1)[-1]
    if not ident.isascii() or not ident.isdecimal() or len(ident) > 10 or set(body) != {'completed'}:
        raise RequestValidationError('Invalid checklist update')
    updated = self.server.emergency_store.complete(int(ident), body['completed'])
    return self._json(200 if updated else 404, {'updated': updated})

ROUTES = (
    Route('GET', '/api/emergency/outbox', partial(get_emergency_outbox, path='/api/emergency/outbox')),
    Route('GET', '/api/emergency/teams', partial(get_emergency_teams, path='/api/emergency/teams')),
    Route('GET', '/api/emergency/checkins', partial(get_emergency_checkins, path='/api/emergency/checkins')),
    Route('GET', '/api/emergency/dashboard', partial(get_emergency_dashboard, path='/api/emergency/dashboard')),
    Route('GET', '/api/emergency/backup/status', partial(get_emergency_backup_status, path='/api/emergency/backup/status')),
    Route('GET', '/api/emergency/preflight', partial(get_emergency_preflight, path='/api/emergency/preflight')),
    Route('GET', '/api/emergency/inbox', partial(get_emergency_inbox, path='/api/emergency/inbox')),
    Route('GET', '/api/emergency/checkins.geojson', partial(get_emergency_checkins_geojson, path='/api/emergency/checkins.geojson')),
    Route('GET', '/api/emergency/transport-readiness', partial(get_emergency_transport_readiness, path='/api/emergency/transport-readiness')),
    Route('GET', '/api/emergency/packs/starter', partial(get_emergency_packs_starter, path='/api/emergency/packs/starter')),
    Route('GET', '/api/emergency/library', partial(get_emergency_library, path='/api/emergency/library')),
    Route('GET', '/api/emergency/records', partial(get_emergency_records, path='/api/emergency/records')),
    Route('POST', '/api/emergency/packs/install', partial(post_emergency_packs_install, path='/api/emergency/packs/install'), requires_object=True),
    Route('POST', '/api/emergency/sos/draft', partial(post_emergency_sos_draft, path='/api/emergency/sos/draft'), requires_object=True),
    Route('POST', '/api/emergency/protocol/prepare', partial(post_emergency_protocol_prepare, path='/api/emergency/protocol/prepare'), requires_object=True),
    Route('POST', '/api/emergency/protocol/ack', partial(post_emergency_protocol_ack, path='/api/emergency/protocol/ack'), requires_object=True),
    Route('POST', '/api/emergency/preflight', partial(post_emergency_preflight, path='/api/emergency/preflight'), requires_object=True),
    Route('POST', '/api/emergency/backup/create', partial(post_emergency_backup_create, path='/api/emergency/backup/create'), requires_object=True),
    Route('POST', '/api/emergency/backup/inspect', partial(post_emergency_backup_inspect, path='/api/emergency/backup/inspect'), requires_object=True),
    Route('POST', '/api/emergency/outbox', partial(post_emergency_outbox, path='/api/emergency/outbox'), requires_object=True),
    Route('POST', '/api/emergency/teams', partial(post_emergency_teams, path='/api/emergency/teams'), requires_object=True),
    Route('POST', '/api/emergency/teams/queue', partial(post_emergency_teams_queue, path='/api/emergency/teams/queue'), requires_object=True),
    Route('POST', '/api/emergency/checkins', partial(post_emergency_checkins, path='/api/emergency/checkins'), requires_object=True),
    Route('POST', '/api/emergency/inbox/scan', partial(post_emergency_inbox_scan, path='/api/emergency/inbox/scan'), requires_object=True),
    Route('POST', '/api/emergency/sos/handoff', partial(post_emergency_sos_handoff, path='/api/emergency/sos/handoff'), requires_object=True),
    Route('POST', '/api/emergency/library', partial(post_emergency_library, path='/api/emergency/library'), requires_object=True),
    Route('POST', '/api/emergency/records', partial(post_emergency_records, path='/api/emergency/records'), requires_object=True),
    Route('GET', '/api/emergency/attempts/.*', get_attempts, pattern=True),
    Route('POST', '/api/emergency/inbox/.*', post_inbox_review, pattern=True, requires_object=True),
    Route('POST', '/api/emergency/outbox/.*', post_outbox_action, pattern=True, requires_object=True),
    Route('POST', '/api/emergency/checklists/.*', post_checklist, pattern=True, requires_object=True),
)
