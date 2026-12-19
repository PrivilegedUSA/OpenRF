"""Survival Library HTTP routes reconciled from the v0.2.289 library branch."""
from ..request_errors import RequestValidationError, request_int
import sqlite3
import logging
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse, quote
from ..router import Route
from ..response_security import DOCUMENT_MEDIA_POLICY, send_security_headers
from .. import survival_portable, survival_ai, survival_models, survival_education, survival_ai_history
from .. import survival_documents as documents
from .. import survival_peer_sync

def library_get_document(self, body):
    path = urlparse(self.path).path
    if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin','none'):
        return self._error(403, 'Personal documents require same-origin access')
    library = self.server.survival_library
    if library is None:
        return self._error(503, 'Survival Library unavailable')
    try:
        params = parse_qs(urlparse(self.path).query)
        relative = params.get('file',[''])[0]
        revision = params.get('revision',[''])[0]
        if not re.fullmatch(r'[0-9a-f]{64}',revision):raise RequestValidationError('Refresh document selection')
        if path.endswith('/media'):
            with documents.indexed(library, relative, revision) as (stream,row,_):
                mime = documents.MEDIA.get(Path(relative).suffix.lower())
                if not mime or row['format'] not in ('pdf','audio','video'):
                    raise RequestValidationError('This format is not streamable')
                if row['format']=='pdf':
                    if stream.read(5)!=b'%PDF-': raise RequestValidationError('Invalid PDF header')
                    stream.seek(0)
                size = row['size_bytes']
                header = self.headers.get('Range')
                try: start,end = documents.byte_range(header,size)
                except RequestValidationError:
                    return self._send(416,b'', 'text/plain', {'Content-Range':f'bytes */{size}'})
                self.send_response(206 if header else 200)
                self.send_header('Content-Type',mime)
                self.send_header('Content-Length',str(max(0,end-start+1)))
                self.send_header('Accept-Ranges','bytes')
                if header: self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
                self.send_header('Content-Disposition',('attachment' if params.get('download')==['1'] else 'inline')+"; filename*=UTF-8''"+quote(Path(relative).name,safe=''))
                send_security_headers(self, DOCUMENT_MEDIA_POLICY)
                self.send_header('Cache-Control','no-store')
                self.end_headers()
                try:
                    stream.seek(start);remaining=end-start+1
                    while remaining>0:
                        chunk=stream.read(min(65536,remaining))
                        if not chunk:break
                        self.wfile.write(chunk);remaining-=len(chunk)
                except OSError:self.close_connection=True
                return
        return self._json(200,documents.preview(library,relative,request_int(params.get('chapter',['0'])[0], 'Invalid chapter'),revision))
    except RequestValidationError as exc:
        return self._error(400,str(exc))
    except (OSError,sqlite3.Error):
        return self._error(404,'Personal document unavailable; rescan')


def library_get_education(self, body):
    path = urlparse(self.path).path
    if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):
        return self._error(403,'Education management requires same-origin access')
    if self.server.survival_education is None:
        return self._error(503, 'Education module unavailable')
    return self._json(200,self.server.survival_education.status())


def library_get_ai_models(self, body):
    path = urlparse(self.path).path
    if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin','none'):
        return self._error(403, 'Local model management requires same-origin access')
    return self._json(200, survival_models.status())


def library_get_ai_history(self, body):
    path = urlparse(self.path).path
    if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):
        return self._error(403,'Local AI history requires same-origin access')
    try: return self._json(200,survival_ai_history.listing(self.server.survival_library))
    except (RequestValidationError,OSError,sqlite3.Error): return self._error(503,'Saved answers unavailable')


def library_get_ai_status(self, body):
    path = urlparse(self.path).path
    if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin','none'):
        return self._error(403, 'Local AI requires same-origin access')
    return self._json(200, survival_ai.status())


def library_get_migration(self, body):
    path = urlparse(self.path).path
    if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none') or not self._allowed_origin():
        return self._error(403,'Library migration requires same-origin access')
    manager = getattr(self.server,'survival_migration',None)
    return self._json(200,manager.status()) if manager else self._error(503,'Library migration unavailable')


def library_get_sharing(self, body):
    views = parse_qs(urlparse(self.path).query, keep_blank_values=True).get('view')
    if views is not None and views not in (['library'], ['pairing']):
        raise RequestValidationError('Choose the library or pairing view')
    manager = self.server.survival_sharing
    try:
        return self._json(200, manager.status(views[0] if views else None)) if manager else self._error(503,'Library sharing unavailable')
    except (OSError, sqlite3.Error):
        return self._error(503, 'Local participant or library storage unavailable')


def reader_saved(self, body):
    path = urlparse(self.path).path
    try:
        reader = self.server.survival_reader
        if reader is None:
            return self._error(503, 'Survival reader unavailable')
        return self._json(200, reader.reading.list())
    except (OSError, sqlite3.Error):
        return self._error(503, 'Reading list unavailable')


def downloads(self, body):
    path = urlparse(self.path).path
    manager = self.server.survival_downloads
    if manager is None:
        return self._error(503, 'Survival downloads unavailable')
    return self._json(200, {'jobs': manager.jobs(), 'active': manager.active})


def catalog(self, body):
    path = urlparse(self.path).path
    try:
        catalog = self.server.survival_catalog
        if catalog is None:
            return self._error(503, 'Survival catalog unavailable')
        params = parse_qs(urlparse(self.path).query)
        def param(name, default=''):
            return params.get(name, [default])[0]
        maximum = param('max_bytes')
        return self._json(200, catalog.browse(param('q'), param('language'), param('category'),
            request_int(maximum, 'Invalid maximum size') if maximum else None, request_int(param('offset','0'), 'Invalid page offset')))
    except RequestValidationError as exc:
        return self._error(400, str(exc))
    except (OSError, sqlite3.Error):
        return self._error(503, 'Survival catalog unavailable')


def library(self, body):
    path = urlparse(self.path).path
    try:
        query = parse_qs(urlparse(self.path).query)
        q = query.get('q', [''])[0]
        offset = request_int(query.get('offset', ['0'])[0], 'Invalid page offset')
        if len(q) > 120 or not 0 <= offset <= 10000:
            raise RequestValidationError('Invalid search or page')
        library = self.server.survival_library
        if library is None:
            return self._error(503, 'Survival Library index unavailable')
        reader = self.server.survival_reader.status()
        with library.lock:
            category = query.get('category',[''])[0]
            fmt = query.get('format',[''])[0]
            if category not in ('',*documents.CATEGORIES) or fmt not in ('',*set(documents.FORMATS.values())):
                raise RequestValidationError('Invalid document filter')
            items = library.resources(q, limit=101, offset=offset, category=category, format_filter=fmt)
            return self._json(200, {'status': library.status(), 'reader': reader, 'resources': items[:100], 'offset': offset, 'has_more': len(items) > 100})
    except RequestValidationError as exc:
        return self._error(400, str(exc))
    except (OSError, sqlite3.Error):
        return self._error(503, 'Survival Library storage unavailable')


def library_post_education_inventory(self, body):
    path = urlparse(self.path).path
    if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):
        return self._error(403,'Education management requires same-origin access')
    if self.server.survival_education is None:
        return self._error(503, 'Education module unavailable')
    try:
        body=self._decode_body();action=path.rsplit('/',1)[-1]
        if action=='import':return self._json(202,self.server.survival_education.start(body))
        if action=='inventory' and body=={'confirm':True} and body.get('confirm') is True:
            return self._json(200,self.server.survival_education.inventory())
        if action=='scan' and isinstance(body,dict) and set(body)=={'path'}:
            return self._json(200,survival_education.scan(body['path']))
        raise RequestValidationError('Invalid education request')
    except RequestValidationError as exc:return self._error(400,str(exc))
    except OSError:return self._error(503,'Kolibri operation unavailable; check installation, media and native logs')


def library_post_ai_models_pull(self, body):
    path = urlparse(self.path).path
    if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin','none'):
        return self._error(403, 'Local model management requires same-origin access')
    try:
        handler = survival_models.start if path.endswith('/pull') else survival_models.remove
        return self._json(200, handler(self._decode_body()))
    except RequestValidationError as exc:
        return self._error(400, str(exc))
    except (OSError, survival_models.HTTPException):
        return self._error(503, 'Local model operation not confirmed; refresh inventory')


def library_post_ai_history_save(self, body):
    path = urlparse(self.path).path
    if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):
        return self._error(403,'Local AI history requires same-origin access')
    try: return self._json(200,survival_ai_history.action(self.server.survival_library,path.rsplit('/',1)[-1],self._decode_body()))
    except RequestValidationError as exc: return self._error(400,str(exc))
    except (OSError,sqlite3.Error): return self._error(503,'Saved answers unavailable')


def library_post_ai_ask(self, body):
    path = urlparse(self.path).path
    if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin','none'):
        return self._error(403, 'Local AI requires same-origin access')
    try:
        handler = {'ask':survival_ai.ask,'search':survival_ai.search,'clear-index':survival_ai.clear_index}[path.rsplit('/',1)[-1]]
        body=self._decode_body()
        result=handler(self.server.survival_library,body)
        if path.endswith('/ask') and result.get('state')=='answered':
            try:
                saved=survival_ai_history.auto_save(self.server.survival_library,body['question'],body['model'],result)
                if saved: result['saved_id']=saved
            except Exception as exc:
                # Saving is secondary: preserve the completed answer, but log unexpected faults.
                if not isinstance(exc, (RequestValidationError, OSError, sqlite3.Error)):
                    logging.warning('OpenRF automatic answer saving failed (%s)', type(exc).__name__)
                result['save_error']='Answer generated, but automatic saving failed. Try Save response or check saved-answer storage.'
        return self._json(200,result)
    except RequestValidationError as exc:
        return self._error(400, str(exc))
    except (OSError, sqlite3.Error):
        return self._error(503, 'Local AI or selected reference unavailable; check service and rescan')


def library_post_migration_preview(self, body):
    path = urlparse(self.path).path
    if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):
        return self._error(403,'Library migration requires same-origin access')
    manager=getattr(self.server,'survival_migration',None)
    if manager is None:return self._error(503,'Library migration unavailable')
    try:
        body=self._decode_body();action=path.rsplit('/',1)[-1]
        keys={'confirm','path','files','all_files'} if action in ('preview','start') else {'confirm'}
        if action=='start':keys.add('token')
        if not isinstance(body,dict) or set(body)!=keys or body['confirm'] is not True:raise RequestValidationError('Explicit migration confirmation required')
        if action=='preview':return self._json(200,manager.preview(body['path'],body['files'],body['all_files']))
        if action=='start':return self._json(202,manager.start(body['path'],body['files'],body['all_files'],body['token']))
        return self._json(200,getattr(manager,action)())
    except RequestValidationError as exc:return self._error(400,str(exc))
    except (OSError,sqlite3.Error):return self._error(503,'Migration storage unavailable')


def _sharing_body(self, required, optional=()):
    body = self._decode_body()
    if (not isinstance(body, dict) or not required <= set(body) <= required | set(optional)
            or body['confirm'] is not True):
        raise RequestValidationError('Explicit confirmation required')
    return body


def library_post_sharing_start(self, body):
    manager = self.server.survival_sharing
    if self.server.survival_library is None or manager is None:
        return self._error(503, 'Survival Library unavailable')
    body = _sharing_body(self, {'confirm', 'address', 'files', 'minutes'}, {'transport', 'confirm_cleartext', 'enable_board', 'bulletin', 'allow_posts', 'pairing_only', 'pairing_port'})
    if 'pairing_port' in body and type(body['pairing_port']) is not int:
        raise RequestValidationError('Pairing port must be an integer')
    try:
        return self._json(200, manager.start(body['address'], body['files'], body['minutes'],
            body.get('transport', 'https'), confirm_cleartext=body.get('confirm_cleartext', False),
            enable_board=body.get('enable_board', False), bulletin=body.get('bulletin', ''),
            allow_posts=body.get('allow_posts', True), pairing_only=body.get('pairing_only', False),
            pairing_port=body.get('pairing_port')))
    except (OSError, sqlite3.Error):
        return self._error(503, 'Local address, file or storage unavailable')


def library_post_sharing_moderate(self, body):
    manager = self.server.survival_sharing
    if self.server.survival_library is None or manager is None:
        return self._error(503, 'Survival Library unavailable')
    body = _sharing_body(self, {'confirm', 'session_id', 'action'}, {'value'})
    action = body['action']
    if (not isinstance(action, str) or action not in ('set_posting', 'set_notice', 'remove', 'clear', 'pair_invite', 'pair_invite_phone', 'pair_discovery', 'pair_revoke', 'pair_cancel', 'pair_suspend', 'pair_resume', 'pair_forget', 'pair_recover', 'pair_revoke_all', 'community_enable', 'community_grant', 'community_ungrant', 'community_remove', 'community_remove_comment', 'community_dismiss_report', 'community_remove_reported_message', 'community_photo_preview', 'community_photo_approve', 'community_photo_remove', 'community_album_remove', 'community_poll_create', 'community_poll_close', 'community_poll_remove', 'community_event_create', 'community_event_cancel', 'community_event_remove', 'community_event_route_set', 'community_event_route_get', 'community_event_route_remove', 'community_event_checkins_open', 'community_event_checkins_close', 'community_export', 'community_retention_preview', 'community_retention_apply')
            or ('value' in body) != (action not in ('clear', 'pair_cancel', 'pair_revoke_all'))):
        raise RequestValidationError('Invalid moderation fields')
    value = body.get('value')
    try:
        if action == 'community_event_route_set':
            if not isinstance(value, dict) or set(value) != {'id','trail_id'}:
                raise RequestValidationError('Select an imported trail and event')
            trail = self.server.trail_store.get(value['trail_id'])
            value = {'id':value['id'],'trail':trail}
        return self._json(200, manager.moderate(body['session_id'], action, value))
    except (OSError, sqlite3.Error):
        return self._error(503, 'Local participant or board storage unavailable')


def library_post_sharing_recover(self, body):
    manager = self.server.survival_sharing
    if self.server.survival_library is None or manager is None:
        return self._error(503, 'Survival Library unavailable')
    body = _sharing_body(self, {'confirm', 'address'})
    try:
        return self._json(200, manager.recover_identity(body['address']))
    except (OSError, sqlite3.Error):
        return self._error(503, 'Guest recovery incomplete; credentials may already be revoked. Keep sharing stopped and retry or consult the recovery guide.')


def library_post_sharing_stop(self, body):
    manager = self.server.survival_sharing
    if self.server.survival_library is None or manager is None:
        return self._error(503, 'Survival Library unavailable')
    body = _sharing_body(self, {'confirm'}, {'listener_id'})
    if 'listener_id' in body and (not isinstance(body['listener_id'], str)
                                  or not re.fullmatch(r'[0-9a-f]{32}', body['listener_id'])):
        raise RequestValidationError('Invalid sharing session. Refresh and try again.')
    try:
        return self._json(200, manager.stop(body.get('listener_id')))
    except (OSError, sqlite3.Error):
        return self._error(503, 'Local address, file or storage unavailable')


def library_post_portable_export(self, body):
    library = self.server.survival_library
    if library is None or self.server.survival_sharing is None:
        return self._error(503, 'Survival Library unavailable')
    body = _sharing_body(self, {'confirm', 'files'})
    try:
        return self._json(200, survival_portable.export(library, body['files']))
    except (OSError, sqlite3.Error):
        return self._error(503, 'Local address, file or storage unavailable')


def library_post_portable_restore(self, body):
    library = self.server.survival_library
    if library is None or self.server.survival_sharing is None:
        return self._error(503, 'Survival Library unavailable')
    body = _sharing_body(self, {'confirm', 'manifest'})
    try:
        return self._json(200, survival_portable.restore(library, body['manifest']))
    except (OSError, sqlite3.Error):
        return self._error(503, 'Local address, file or storage unavailable')


def library_post_peer_manifest(self, body):
    library = self.server.survival_library
    if library is None or self.server.survival_sharing is None:
        return self._error(503, 'Survival Library unavailable')
    exporting = urlparse(self.path).path == '/api/emergency/survival-library/peer/export'
    body = _sharing_body(self, {'confirm', 'files' if exporting else 'manifest'})
    try:
        result = (survival_peer_sync.export(library, body['files']) if exporting else
                  survival_peer_sync.compare(library, body['manifest']))
        return self._json(200, result)
    except (OSError, sqlite3.Error):
        return self._error(503, 'Local library storage unavailable')


def library_post_document_import(self, body):
    path = urlparse(self.path).path
    library = self.server.survival_library
    if library is None:return self._error(503,'Survival Library unavailable')
    try:
        if path.endswith('/import'):
            if self.headers.get('Content-Type')!='application/octet-stream' or self.headers.get('X-OpenRF-Import')!='confirmed' or self.headers.get('Transfer-Encoding'):
                return self._error(415,'Explicit raw file import required')
            params=parse_qs(urlparse(self.path).query)
            length=request_int(self.headers.get('Content-Length','0'), 'Invalid import length')
            self.connection.settimeout(30)
            try:return self._json(201,documents.import_file(library,params.get('name',[''])[0],length,self.rfile))
            finally:self.close_connection=True
        body=self._decode_body()
        if not isinstance(body,dict) or set(body)!={'confirm','file','title','category','notes','revision'} or body['confirm'] is not True:
            raise RequestValidationError('Explicit document metadata required')
        return self._json(200,documents.set_metadata(library,body['file'],body['title'],body['category'],body['notes'],body['revision'] if isinstance(body['revision'],str) else ''))
    except RequestValidationError as exc:return self._error(400,str(exc))
    except (OSError,sqlite3.Error):return self._error(503,'Personal document operation failed; verify storage and rescan')


def reader_action(self, body):
    path = urlparse(self.path).path
    try:
        if self.headers.get('Content-Type','').split(';')[0].lower() != 'application/json':
            return self._error(415, 'JSON required')
        body = self._decode_body()
        action = path.rsplit('/',1)[-1]
        expected = {'search':{'query','offset'},'favorite':{'archive'},'history':{'enabled','clear'}}.get(action,{'entry'})
        if not isinstance(body,dict) or set(body) != expected | {'confirm'} or body['confirm'] is not True:
            raise RequestValidationError('Explicit confirmation and valid reader parameters required')
        reader = self.server.survival_reader
        if reader is None:
            return self._error(503, 'Survival reader unavailable')
        if action == 'search':
            return self._json(200, reader.search(body['query'],body['offset']))
        if action == 'history':
            if body['enabled'] is not None and type(body['enabled']) is not bool or type(body['clear']) is not bool:
                raise RequestValidationError('Invalid history settings')
            return self._json(200, reader.reading.settings(enabled=body['enabled'],clear=body['clear']))
        if action == 'favorite':
            return self._json(200, reader.location_action('bookmark',reader.archive_entry(body['archive'])))
        return self._json(200, reader.location_action(action,body['entry']))
    except RequestValidationError as exc:
        return self._error(400,str(exc))
    except (OSError,sqlite3.Error):
        return self._error(503,'Survival reader or storage unavailable')


def library_post_packs_preview(self, body):
    path = urlparse(self.path).path
    try:
        if self.headers.get('Content-Type','').split(';')[0].lower() != 'application/json':
            return self._error(415,'JSON required')
        body = self._decode_body()
        stage = path.endswith('/stage')
        required = {'packs','profile','confirm','token'} if stage else {'packs','profile'}
        if not isinstance(body,dict) or set(body)!=required or (stage and body['confirm'] is not True):
            raise RequestValidationError('Invalid pack request or missing explicit confirmation')
        manager = self.server.survival_downloads
        if manager is None: return self._error(503,'Survival downloads unavailable')
        return self._json(202 if stage else 200, manager.stage_pack(body['packs'],body['profile'],body['token']) if stage else manager.pack_plan(body['packs'],body['profile']))
    except RequestValidationError as exc:
        return self._error(400,str(exc))
    except (OSError,sqlite3.Error):
        return self._error(503,'Survival pack storage unavailable')


def download_action(self, body):
    path = urlparse(self.path).path
    try:
        if self.headers.get('Content-Type','').split(';')[0].lower() != 'application/json':
            return self._error(415,'JSON required')
        body = self._decode_body()
        if not isinstance(body,dict) or set(body) != {'confirm','id'} or body['confirm'] is not True:
            raise RequestValidationError('Explicit confirmation and ID required')
        manager = self.server.survival_downloads
        if manager is None: return self._error(503,'Survival downloads unavailable')
        action = path.rsplit('/',1)[-1]
        return self._json(202, manager.start(body['id']) if action=='start' else manager.action(action,body['id']))
    except RequestValidationError as exc:
        return self._error(400,str(exc))
    except (OSError,sqlite3.Error):
        return self._error(503,'Survival download storage unavailable')


def refresh_catalog(self, body):
    path = urlparse(self.path).path
    try:
        body = self._decode_body()
        if not isinstance(body, dict) or set(body) != {'confirm'} or body['confirm'] is not True:
            raise RequestValidationError('Explicit confirmation required')
        if self.server.survival_catalog is None:
            return self._error(503, 'Survival catalog unavailable')
        return self._json(202, self.server.survival_catalog.start())
    except RequestValidationError as exc:
        return self._error(400, str(exc))
    except OSError:
        return self._error(503, 'Survival catalog worker unavailable')


def reader_control(self, body):
    path = urlparse(self.path).path
    try:
        body = self._decode_body()
        start = path.endswith('/start')
        if not isinstance(body, dict) or set(body) != ({'confirm', 'archive'} if start else {'confirm'}) or body['confirm'] is not True:
            raise RequestValidationError('Explicit confirmation required')
        library = self.server.survival_library
        reader = self.server.survival_reader
        if library is None or reader is None:
            return self._error(503, 'Survival Library unavailable')
        if path.endswith('/default-storage'):
            from contextlib import nullcontext
            manager = self.server.survival_downloads
            with manager.lock if manager else nullcontext():
                if manager and manager.active: raise RequestValidationError('Pause the download before changing storage')
                if self.server.survival_sharing.stop()['state'] != 'stopped':
                    raise RequestValidationError('Sharing is still stopping; retry before changing storage')
                reader.stop()
                default = library.db_path.parent / 'survival-library'
                default.mkdir(mode=0o700, exist_ok=True)
                if default.is_symlink() or not default.is_dir():
                    raise RequestValidationError('Default library folder is not a regular directory')
                return self._json(200, library.set_root(default.resolve()))
        if start:
            with reader.lock:
                state = reader.start(body['archive'])
                entry = reader.archive_entry(body['archive'])
                reader.reading.put(**entry,opened=True)
                return self._json(200,state)
        return self._json(200,reader.stop())
    except RequestValidationError as exc:
        return self._error(400, str(exc))
    except (OSError, sqlite3.Error):
        return self._error(503, 'Survival Library reader or storage unavailable')


def storage_control(self, body):
    path = urlparse(self.path).path
    try:
        body = self._decode_body()
        storage = path.endswith('/storage')
        if not isinstance(body, dict) or set(body) != ({'confirm', 'path'} if storage else {'confirm'}) or body['confirm'] is not True:
            raise RequestValidationError('Explicit confirmation required')
        library = self.server.survival_library
        if library is None:
            return self._error(503, 'Survival Library index unavailable')
        if storage:
            from contextlib import nullcontext
            manager = self.server.survival_downloads
            with manager.lock if manager else nullcontext():
                if manager and manager.active: raise RequestValidationError('Pause the download before changing storage')
                if self.server.survival_sharing.stop()['state'] != 'stopped':
                    raise RequestValidationError('Sharing is still stopping; retry before changing storage')
                self.server.survival_reader.stop()
                return self._json(200, library.set_root(body['path']))
        return self._json(200, library.scan())
    except RequestValidationError as exc:
        return self._error(400, str(exc))
    except (FileNotFoundError, NotADirectoryError):
        return self._error(400, 'Choose an existing library directory')
    except (OSError, sqlite3.Error):
        return self._error(503, 'Survival Library storage unavailable')


ROUTES = (
    Route('GET', '/api/emergency/survival-library/document', library_get_document),
    Route('GET', '/api/emergency/survival-library/document/media', library_get_document),
    Route('GET', '/api/emergency/survival-library/education', library_get_education),
    Route('GET', '/api/emergency/survival-library/ai/models', library_get_ai_models),
    Route('GET', '/api/emergency/survival-library/ai/history', library_get_ai_history),
    Route('GET', '/api/emergency/survival-library/ai/status', library_get_ai_status),
    Route('GET', '/api/emergency/survival-library/migration', library_get_migration),
    Route('GET', '/api/emergency/survival-library/sharing', library_get_sharing),
    Route('GET', '/api/emergency/survival-library/reader/saved', reader_saved),
    Route('GET', '/api/emergency/survival-library/downloads', downloads),
    Route('GET', '/api/emergency/survival-library/catalog', catalog),
    Route('GET', '/api/emergency/survival-library', library),
    Route('POST', '/api/emergency/survival-library/education/inventory', library_post_education_inventory, stage='early'),
    Route('POST', '/api/emergency/survival-library/education/scan', library_post_education_inventory, stage='early'),
    Route('POST', '/api/emergency/survival-library/education/import', library_post_education_inventory, stage='early'),
    Route('POST', '/api/emergency/survival-library/ai/models/pull', library_post_ai_models_pull, stage='early'),
    Route('POST', '/api/emergency/survival-library/ai/models/remove', library_post_ai_models_pull, stage='early'),
    Route('POST', '/api/emergency/survival-library/ai/history/save', library_post_ai_history_save, stage='early'),
    Route('POST', '/api/emergency/survival-library/ai/history/settings', library_post_ai_history_save, stage='early'),
    Route('POST', '/api/emergency/survival-library/ai/history/open', library_post_ai_history_save, stage='early'),
    Route('POST', '/api/emergency/survival-library/ai/history/delete', library_post_ai_history_save, stage='early'),
    Route('POST', '/api/emergency/survival-library/ai/ask', library_post_ai_ask, stage='early'),
    Route('POST', '/api/emergency/survival-library/ai/search', library_post_ai_ask, stage='early'),
    Route('POST', '/api/emergency/survival-library/ai/clear-index', library_post_ai_ask, stage='early'),
    Route('POST', '/api/emergency/survival-library/migration/preview', library_post_migration_preview, stage='early'),
    Route('POST', '/api/emergency/survival-library/migration/start', library_post_migration_preview, stage='early'),
    Route('POST', '/api/emergency/survival-library/migration/pause', library_post_migration_preview, stage='early'),
    Route('POST', '/api/emergency/survival-library/migration/resume', library_post_migration_preview, stage='early'),
    Route('POST', '/api/emergency/survival-library/migration/abandon', library_post_migration_preview, stage='early'),
    Route('POST', '/api/emergency/survival-library/sharing/start', library_post_sharing_start, stage='early'),
    Route('POST', '/api/emergency/survival-library/sharing/moderate', library_post_sharing_moderate, stage='early'),
    Route('POST', '/api/emergency/survival-library/sharing/recover', library_post_sharing_recover, stage='early'),
    Route('POST', '/api/emergency/survival-library/sharing/stop', library_post_sharing_stop, stage='early'),
    Route('POST', '/api/emergency/survival-library/portable/export', library_post_portable_export, stage='early'),
    Route('POST', '/api/emergency/survival-library/portable/restore', library_post_portable_restore, stage='early'),
    Route('POST', '/api/emergency/survival-library/peer/export', library_post_peer_manifest, stage='early'),
    Route('POST', '/api/emergency/survival-library/peer/compare', library_post_peer_manifest, stage='early'),
    Route('POST', '/api/emergency/survival-library/document/import', library_post_document_import, stage='early'),
    Route('POST', '/api/emergency/survival-library/document/metadata', library_post_document_import, stage='early'),
    Route('POST', '/api/emergency/survival-library/reader/search', reader_action, stage='early'),
    Route('POST', '/api/emergency/survival-library/reader/open', reader_action, stage='early'),
    Route('POST', '/api/emergency/survival-library/reader/bookmark', reader_action, stage='early'),
    Route('POST', '/api/emergency/survival-library/reader/remove', reader_action, stage='early'),
    Route('POST', '/api/emergency/survival-library/reader/favorite', reader_action, stage='early'),
    Route('POST', '/api/emergency/survival-library/reader/history', reader_action, stage='early'),
    Route('POST', '/api/emergency/survival-library/packs/preview', library_post_packs_preview, stage='early'),
    Route('POST', '/api/emergency/survival-library/packs/stage', library_post_packs_preview, stage='early'),
    Route('POST', '/api/emergency/survival-library/downloads/start', download_action, stage='early'),
    Route('POST', '/api/emergency/survival-library/downloads/pause', download_action, stage='early'),
    Route('POST', '/api/emergency/survival-library/downloads/resume', download_action, stage='early'),
    Route('POST', '/api/emergency/survival-library/downloads/cancel', download_action, stage='early'),
    Route('POST', '/api/emergency/survival-library/catalog/refresh', refresh_catalog, stage='early'),
    Route('POST', '/api/emergency/survival-library/reader/start', reader_control, stage='early'),
    Route('POST', '/api/emergency/survival-library/reader/stop', reader_control, stage='early'),
    Route('POST', '/api/emergency/survival-library/default-storage', reader_control, stage='early'),
    Route('POST', '/api/emergency/survival-library/storage', storage_control, stage='early'),
    Route('POST', '/api/emergency/survival-library/scan', storage_control, stage='early'),
)
