"""Existing mesh HTTP handlers, extracted from the private API dispatcher."""
from ..request_errors import RequestValidationError
from functools import partial
from ..router import Route
from ..mesh import MeshError
from ..reticulum_lan import ReticulumError
from ..mesh_connections import connection_report
from ..transport_status import transport_status
from urllib.parse import parse_qs
from ..reticulum_lan import rnode_readiness
import sqlite3
import logging
from urllib.parse import urlparse

def get_mesh_public_reticulum_status(self, body, path):
    if self.server.public_reticulum is None:
        return self._error(503, 'Public mesh directory unavailable')
    return self._json(200, self.server.public_reticulum.download_status())


def get_mesh_public_reticulum(self, body, path):
    if self.server.public_reticulum is None:
        return self._error(503, 'Public mesh directory unavailable')
    return self._json(200, self.server.public_reticulum.snapshot())


def get_mesh_public_meshtastic_status(self, body, path):
    if self.server.public_meshtastic is None:
        return self._error(503, 'Public mesh directory unavailable')
    return self._json(200, self.server.public_meshtastic.download_status())


def get_mesh_public_meshtastic(self, body, path):
    if self.server.public_meshtastic is None:
        return self._error(503, 'Public mesh directory unavailable')
    return self._json(200, self.server.public_meshtastic.snapshot())


def get_mesh_public_status(self, body, path):
    if self.server.public_mesh is None:
        return self._error(503, 'Public mesh directory unavailable')
    return self._json(200, self.server.public_mesh.download_status())


def get_mesh_public(self, body, path):
    if self.server.public_mesh is None:
        return self._error(503, 'Public mesh directory unavailable')
    return self._json(200, self.server.public_mesh.snapshot())


def get_mesh_dashboard(self, body, path):
    from ..mesh_monitor import topology, SnapshotBusy
    try:
        result = self.server.mesh_snapshot()
    except SnapshotBusy:
        return self._error(503, 'Mesh inventory is busy; retry shortly')
    result['topology'] = topology(result['nodes'])
    try:
        if self.server.mesh_history is None:
            raise OSError('Mesh history unavailable')
        if self.server.mesh_monitor is None:
            result['history_error'] = 'Background history monitor unavailable'
        else:
            result['collector'] = self.server.mesh_monitor.status()
        result['history_usage'] = self.server.mesh_history.usage()
        result['history_settings'] = self.server.mesh_history.settings()
        if result['history_settings']['enabled'] and not result['history_settings']['background_enabled']:
            self.server.mesh_history.record(result['nodes'])
    except (OSError, sqlite3.Error):
        result['history_error'] = 'Local history storage unavailable'
    except ValueError as exc:
        logging.warning('OpenRF optional mesh history failed (%s)', type(exc).__name__)
        result['history_error'] = 'Local history unavailable'
    return self._json(200, result)


def get_mesh_dashboard_history(self, body, path):
    params = parse_qs(urlparse(self.path).query)
    protocol = params.get('protocol', [''])[0]
    ident = params.get('id', [''])[0]
    if protocol not in ('Meshtastic','MeshCore','Reticulum') or not ident or len(ident)>128:
        return self._error(400, 'Invalid node identity')
    try:
        if self.server.mesh_history is None: raise OSError('History unavailable')
        return self._json(200, self.server.mesh_history.history(protocol, ident))
    except (OSError, sqlite3.Error, ValueError):
        return self._error(503, 'Local mesh history unavailable')


def get_mesh_status(self, body, path):
    if self.server.mesh_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    return self._json(200, self.server.mesh_manager.status())


def get_mesh_connections(self, body, path):
    return self._json(200, connection_report(self.server.mesh_manager,
                                              self.server.reticulum_manager,
                                              self.server.meshcore_manager))


def get_mesh_messages(self, body, path):
    if self.server.mesh_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    return self._json(200, self.server.mesh_manager.messages())


def get_meshcore_status(self, body, path):
    if self.server.meshcore_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    return self._json(200, self.server.meshcore_manager.status())


def get_meshcore_contacts(self, body, path):
    if self.server.meshcore_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    return self._json(200, self.server.meshcore_manager.contacts())


def get_meshcore_messages(self, body, path):
    if self.server.meshcore_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    return self._json(200, self.server.meshcore_manager.messages())


def get_reticulum_status(self, body, path):
    if self.server.reticulum_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    return self._json(200, self.server.reticulum_manager.status())


def get_reticulum_rnode_readiness(self, body, path):
    return self._json(200, rnode_readiness())


def get_reticulum_diagnostics(self, body, path):
    if self.server.reticulum_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    try:
        return self._json(200, self.server.reticulum_manager.diagnostics())
    except ReticulumError as exc:
        return self._error(exc.status, str(exc), exc.code)


def get_reticulum_messages(self, body, path):
    if self.server.reticulum_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    try:
        return self._json(200, self.server.reticulum_manager.messages())
    except ReticulumError as exc:
        return self._error(exc.status, str(exc), exc.code)


def get_reticulum_files_status(self, body, path):
    if self.server.reticulum_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    try:
        return self._json(200, self.server.reticulum_manager.files_status())
    except ReticulumError as exc:
        return self._error(exc.status, str(exc), exc.code)


def get_reticulum_contacts(self, body, path):
    if self.server.reticulum_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    return self._json(200, self.server.reticulum_manager.contacts())


def get_reticulum_history(self, body, path):
    if self.server.reticulum_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    return self._json(200, self.server.reticulum_manager.history_status())


def get_mesh_nodes(self, body, path):
    if self.server.mesh_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    return self._json(200, self.server.mesh_manager.nodes())


def post_mesh_connect(self, body, path):
    if self.server.mesh_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    try:
        with self.server.messaging_port_lock:
            reticulum = transport_status(self.server.reticulum_manager)
            if (isinstance(body.get('port'), str) and reticulum['enabled'] and
                    body['port'] in reticulum.get('rnode_ports',
                                                [reticulum.get('rnode_port')])):
                raise MeshError('That USB port is already assigned to the running Reticulum RNode. Stop Reticulum first.',
                                'mesh_port_in_use_by_reticulum', 409)
            core = transport_status(self.server.meshcore_manager)
            if core.get('port') and body.get('port') == core['port'] and core['state'] != 'DISCONNECTED':
                raise MeshError('That USB port is reserved for MeshCore. Disconnect MeshCore first.',
                                'mesh_port_in_use_by_meshcore', 409)
            result = self.server.mesh_manager.connect(body)
        return self._json(200, result)
    except MeshError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_mesh_disconnect(self, body, path):
    if self.server.mesh_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    if body:
        raise RequestValidationError('Disconnect accepts an empty JSON object only')
    try:
        with self.server.messaging_port_lock:
            return self._json(200, self.server.mesh_manager.disconnect())
    except MeshError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_mesh_mode(self, body, path):
    if self.server.mesh_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    try:
        return self._json(200, self.server.mesh_manager.set_mode(body))
    except MeshError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_mesh_history(self, body, path):
    if self.server.mesh_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    try:
        return self._json(200, self.server.mesh_manager.set_history(body))
    except MeshError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_mesh_nodes_alias(self, body, path):
    if self.server.mesh_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    try:
        return self._json(200, self.server.mesh_manager.set_alias(body))
    except MeshError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_mesh_history_clear(self, body, path):
    if self.server.mesh_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    if body:
        raise RequestValidationError('Clear history accepts an empty object only.')
    return self._json(200, self.server.mesh_manager.clear_history())


def post_mesh_send(self, body, path):
    if self.server.mesh_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    try:
        return self._json(202, self.server.mesh_manager.send(body))
    except MeshError as exc:
        return self._error(exc.status, str(exc), exc.code)



def get_reticulum_attachment(self, body, route_match):
    if self.server.reticulum_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    from ..reticulum_lan import ReticulumError
    from urllib.parse import parse_qs
    from urllib.parse import quote
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    token = path[len('/api/reticulum/attachments/'):]
    try:
        attachment = self.server.reticulum_manager.attachment(token)
        name = attachment['filename']
        disposition = 'attachment' if parse_qs(urlparse(self.path).query).get('download', ['0'])[0]=='1' else 'inline'
        return self._send(200, attachment['data'], attachment['mime'], {
            'Content-Disposition': f"{disposition}; filename=\"openrf-attachment\"; filename*=UTF-8''{quote(name, safe='')}"})
    except ReticulumError as exc:
        return self._error(exc.status, str(exc), exc.code)


def get_reticulum_file(self, body, route_match):
    if self.server.reticulum_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    from ..reticulum_lan import ReticulumError
    from urllib.parse import quote
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident = path[len('/api/reticulum/files/download/'):]
    try:
        file = self.server.reticulum_manager.files_download(ident)
        return self._send(200, file['data'], 'application/octet-stream', {
            'Content-Disposition': f"attachment; filename=\"openrf-file\"; filename*=UTF-8''{quote(file['filename'], safe='')}"})
    except ReticulumError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_public_directory(self, body):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    directory = self.server.public_reticulum if '/reticulum/' in path else self.server.public_meshtastic if '/meshtastic/' in path else self.server.public_mesh
    if directory is None:
        return self._error(503, 'Public mesh directory unavailable')
    from ..public_mesh import DirectoryError
    try:
        body = self._decode_body()
        if not isinstance(body, dict) or set(body) != {'confirm'} or body['confirm'] is not True:
            raise RequestValidationError('Explicit confirmation required')
        result = directory.refresh() if path.endswith('/refresh') else directory.clear()
        return self._json(200, result)
    except RequestValidationError as exc:
        return self._error(400, str(exc))
    except DirectoryError as exc:
        return self._error(409, str(exc))
    except OSError:
        return self._error(503, 'Public directory storage unavailable')


def post_dashboard_history(self, body):
    import sqlite3
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    try:
        if self.server.mesh_history is None: raise OSError('History unavailable')
        data = self._decode_body()
        if path.endswith('/clear'):
            if not isinstance(data, dict) or set(data) != {'confirm'} or data['confirm'] is not True:
                raise RequestValidationError('Explicit confirmation required')
            return self._json(200, self.server.mesh_history.clear())
        return self._json(200, self.server.mesh_history.configure(data))
    except RequestValidationError as exc:
        return self._error(400, str(exc))
    except (OSError, sqlite3.Error):
        return self._error(503, 'Local mesh history unavailable')


def post_meshcore_action(self, body, route_match):
    if self.server.meshcore_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    from ..meshcore_radio import MeshCoreError
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    try:
        manager = self.server.meshcore_manager
        if path == '/api/meshcore/connect':
            with self.server.messaging_port_lock:
                port = body.get('port') if isinstance(body, dict) else None
                mesh = transport_status(self.server.mesh_manager)
                if mesh.get('port') and port == mesh['port'] and mesh.get('state', 'CONNECTED' if mesh.get('connected') else 'DISCONNECTED') != 'DISCONNECTED':
                    raise MeshCoreError('That USB port is already in use by Meshtastic. Disconnect it first.',
                                        'meshcore_port_in_use_by_meshtastic', 409)
                reticulum = transport_status(self.server.reticulum_manager)
                if (port and reticulum['enabled'] and
                        port in reticulum.get('rnode_ports', [reticulum.get('rnode_port')])):
                    raise MeshCoreError('That USB port is already assigned to a running Reticulum RNode. Stop Reticulum first.',
                                        'meshcore_port_in_use_by_reticulum', 409)
                result = manager.connect(body)
            return self._json(200, result)
        if path == '/api/meshcore/disconnect':
            if body != {}:
                raise MeshCoreError('Disconnect accepts an empty object.', 'meshcore_bad_request', 400)
            with self.server.messaging_port_lock:
                result = manager.disconnect()
            return self._json(200, result)
        if path == '/api/meshcore/refresh':
            return self._json(200, manager.refresh(body))
        if path == '/api/meshcore/send':
            return self._json(202, manager.send(body))
    except MeshCoreError as exc:
        return self._error(exc.status, str(exc), exc.code)
    return self._error(404, 'Not found')


def post_reticulum_action(self, body, route_match):
    if self.server.reticulum_manager is None:
        return self._error(503, 'Messaging transport unavailable', 'feature_unavailable')
    from ..reticulum_lan import ReticulumError
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    try:
        manager = self.server.reticulum_manager
        if path == '/api/reticulum/start':
            selected = body.get('rnode')
            selected_ports = [selected.get('port')] if isinstance(selected, dict) else []
            if isinstance(body.get('rnodes'), list):
                selected_ports.extend(item.get('port') for item in body['rnodes'] if isinstance(item, dict))
            with self.server.messaging_port_lock:
                mesh = transport_status(self.server.mesh_manager)
                if mesh.get('state', 'CONNECTED' if mesh.get('connected') else 'DISCONNECTED') != 'DISCONNECTED' and mesh.get('port') and mesh['port'] in selected_ports:
                    raise ReticulumError('That USB port is already in use by Meshtastic. Disconnect Mesh messages first.',
                                         'rnode_port_in_use_by_mesh', 409)
                core = transport_status(self.server.meshcore_manager)
                if core['state'] != 'DISCONNECTED' and core.get('port') and core['port'] in selected_ports:
                    raise ReticulumError('That USB port is reserved for MeshCore. Disconnect MeshCore first.',
                                         'rnode_port_in_use_by_meshcore', 409)
                result = manager.start(body)
            return self._json(200, result)
        if path == '/api/reticulum/stop':
            return self._json(200, manager.stop(body))
        if path == '/api/reticulum/announce':
            return self._json(200, manager.announce(body))
        if path == '/api/reticulum/send':
            return self._json(202, manager.send(body))
        if path == '/api/reticulum/files/announce':
            return self._json(200, manager.files_announce(body))
        if path == '/api/reticulum/files/arm':
            return self._json(200, manager.files_arm(body))
        if path == '/api/reticulum/files/send':
            return self._json(202, manager.files_send(body))
        if path == '/api/reticulum/files/cancel':
            return self._json(200, manager.files_cancel(body))
        if path == '/api/reticulum/contacts':
            return self._json(200, manager.save_contact(body))
        if path == '/api/reticulum/contacts/delete':
            return self._json(200, manager.delete_contact(body))
        if path == '/api/reticulum/history':
            return self._json(200, manager.set_history(body))
        if path == '/api/reticulum/history/clear':
            return self._json(200, manager.clear_history(body))
    except ReticulumError as exc:
        return self._error(exc.status, str(exc), exc.code)
    return self._error(404, 'Not found')

ROUTES = (
    Route('GET', '/api/mesh/public/reticulum/status', partial(get_mesh_public_reticulum_status, path='/api/mesh/public/reticulum/status')),
    Route('GET', '/api/mesh/public/reticulum', partial(get_mesh_public_reticulum, path='/api/mesh/public/reticulum')),
    Route('GET', '/api/mesh/public/meshtastic/status', partial(get_mesh_public_meshtastic_status, path='/api/mesh/public/meshtastic/status')),
    Route('GET', '/api/mesh/public/meshtastic', partial(get_mesh_public_meshtastic, path='/api/mesh/public/meshtastic')),
    Route('GET', '/api/mesh/public/status', partial(get_mesh_public_status, path='/api/mesh/public/status')),
    Route('GET', '/api/mesh/public', partial(get_mesh_public, path='/api/mesh/public')),
    Route('GET', '/api/mesh/dashboard', partial(get_mesh_dashboard, path='/api/mesh/dashboard')),
    Route('GET', '/api/mesh/dashboard/history', partial(get_mesh_dashboard_history, path='/api/mesh/dashboard/history')),
    Route('GET', '/api/mesh/status', partial(get_mesh_status, path='/api/mesh/status')),
    Route('GET', '/api/mesh/connections', partial(get_mesh_connections, path='/api/mesh/connections')),
    Route('GET', '/api/mesh/messages', partial(get_mesh_messages, path='/api/mesh/messages')),
    Route('GET', '/api/meshcore/status', partial(get_meshcore_status, path='/api/meshcore/status')),
    Route('GET', '/api/meshcore/contacts', partial(get_meshcore_contacts, path='/api/meshcore/contacts')),
    Route('GET', '/api/meshcore/messages', partial(get_meshcore_messages, path='/api/meshcore/messages')),
    Route('GET', '/api/reticulum/status', partial(get_reticulum_status, path='/api/reticulum/status')),
    Route('GET', '/api/reticulum/rnode/readiness', partial(get_reticulum_rnode_readiness, path='/api/reticulum/rnode/readiness')),
    Route('GET', '/api/reticulum/diagnostics', partial(get_reticulum_diagnostics, path='/api/reticulum/diagnostics')),
    Route('GET', '/api/reticulum/messages', partial(get_reticulum_messages, path='/api/reticulum/messages')),
    Route('GET', '/api/reticulum/files/status', partial(get_reticulum_files_status, path='/api/reticulum/files/status')),
    Route('GET', '/api/reticulum/contacts', partial(get_reticulum_contacts, path='/api/reticulum/contacts')),
    Route('GET', '/api/reticulum/history', partial(get_reticulum_history, path='/api/reticulum/history')),
    Route('GET', '/api/mesh/nodes', partial(get_mesh_nodes, path='/api/mesh/nodes')),
    Route('POST', '/api/mesh/connect', partial(post_mesh_connect, path='/api/mesh/connect'), requires_object=True),
    Route('POST', '/api/mesh/disconnect', partial(post_mesh_disconnect, path='/api/mesh/disconnect'), requires_object=True),
    Route('POST', '/api/mesh/mode', partial(post_mesh_mode, path='/api/mesh/mode'), requires_object=True),
    Route('POST', '/api/mesh/history', partial(post_mesh_history, path='/api/mesh/history'), requires_object=True),
    Route('POST', '/api/mesh/nodes/alias', partial(post_mesh_nodes_alias, path='/api/mesh/nodes/alias'), requires_object=True),
    Route('POST', '/api/mesh/history/clear', partial(post_mesh_history_clear, path='/api/mesh/history/clear'), requires_object=True),
    Route('POST', '/api/mesh/send', partial(post_mesh_send, path='/api/mesh/send'), requires_object=True),
    Route('GET', '/api/reticulum/attachments/.*', get_reticulum_attachment, pattern=True),
    Route('GET', '/api/reticulum/files/download/.*', get_reticulum_file, pattern=True),
    Route('POST', '/api/mesh/public/refresh', post_public_directory, stage="early"),
    Route('POST', '/api/mesh/public/clear', post_public_directory, stage="early"),
    Route('POST', '/api/mesh/public/meshtastic/refresh', post_public_directory, stage="early"),
    Route('POST', '/api/mesh/public/meshtastic/clear', post_public_directory, stage="early"),
    Route('POST', '/api/mesh/public/reticulum/refresh', post_public_directory, stage="early"),
    Route('POST', '/api/mesh/public/reticulum/clear', post_public_directory, stage="early"),
    Route('POST', '/api/mesh/dashboard/history/settings', post_dashboard_history, stage="early"),
    Route('POST', '/api/mesh/dashboard/history/clear', post_dashboard_history, stage="early"),
    Route('POST', '/api/meshcore/.*', post_meshcore_action, pattern=True, requires_object=True),
    Route('POST', '/api/reticulum/.*', post_reticulum_action, pattern=True, requires_object=True),
)
