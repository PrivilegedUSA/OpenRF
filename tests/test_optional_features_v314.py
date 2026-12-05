import base64
import http.client
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from openrf.optional_features import OptionalFeatures, disabled_features
from openrf.server import create_server
from openrf.storage import Repository


class RegistryTests(unittest.TestCase):
    def test_policy_validation(self):
        self.assertEqual(disabled_features(' mesh_history, survival_catalog,mesh_history '),
                         {'mesh_history', 'survival_catalog'})
        self.assertEqual(disabled_features(''), set())
        for value in ('typo', 'survival_library', 'not_a_service'):
            with self.assertRaisesRegex(ValueError, 'Unknown optional feature'):
                disabled_features(value)

    def test_dependency_and_redacted_failure(self):
        owner = SimpleNamespace()
        registry = OptionalFeatures(owner, {'disabled'})
        never = Mock()
        registry.initialize('disabled', never)
        registry.initialize('dependent', never, dependencies=('disabled',))
        with self.assertLogs(level='WARNING') as logs:
            registry.initialize('failed', Mock(side_effect=sqlite3.OperationalError('SECRET PATH')))
        self.assertNotIn('SECRET PATH', '\n'.join(logs.output))
        never.assert_not_called()
        self.assertIsNone(owner.failed)
        self.assertIsNone(owner.dependent)
        snapshot = registry.snapshot()
        self.assertEqual(snapshot['dependent']['blocked_by'], ['disabled'])
        self.assertEqual(snapshot['failed']['state'], 'unavailable')
        snapshot['dependent']['blocked_by'].clear()
        self.assertEqual(registry.snapshot()['dependent']['blocked_by'], ['disabled'])

    def test_unexpected_failure_and_order(self):
        registry = OptionalFeatures(SimpleNamespace(), set())
        with self.assertRaises(RuntimeError):
            registry.initialize('dependent', Mock(), dependencies=('missing',))
        with self.assertRaises(TypeError):
            registry.initialize('bug', Mock(side_effect=TypeError('unexpected')))
        registry.initialize('one', lambda: object())
        with self.assertRaises(RuntimeError):
            registry.initialize('one', Mock())


class OptionalHTTPTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Repository(Path(self.tmp.name) / 'app.sqlite3')

    def launch(self, disabled=''):
        with patch.dict(os.environ, {'OPENRF_DISABLED_FEATURES': disabled}):
            self.server = create_server(self.repo, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join, 5)
        self.addCleanup(self.server.shutdown)
        self.auth = 'Basic ' + base64.b64encode(('openrf:' + self.server.admin_token).encode()).decode()

    def request(self, path, method='GET', payload=None, authenticated=True, headers=None):
        h = {'Authorization': self.auth} if authenticated else {}
        if payload is not None:
            h['Content-Type'] = 'application/json'
        h.update(headers or {})
        c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        try:
            c.request(method, path, body=json.dumps(payload) if payload is not None else None, headers=h)
            r = c.getresponse()
            raw = r.read()
            return r.status, json.loads(raw) if r.getheader('Content-Type', '').startswith('application/json') else raw
        finally:
            c.close()

    def test_defaults_and_authenticated_status(self):
        self.launch()
        self.assertEqual(self.request('/api/device/features', authenticated=False)[0], 401)
        self.assertEqual(self.request('/api/device/features', headers={'Origin':'https://evil.invalid'})[0], 403)
        self.assertEqual(self.request('/api/device/features?anything=1')[0], 400)
        status, body = self.request('/api/device/features')
        self.assertEqual(status, 200)
        self.assertEqual(len(body['features']), 34)
        self.assertTrue(all(x['state'] == 'initialized' for x in body['features'].values()))
        self.assertEqual(self.request('/api/emergency/survival-library')[0], 200)

    def test_disabled_modules_do_not_construct_and_core_remains(self):
        with patch('openrf.server.SurvivalCatalog') as catalog, \
                patch('openrf.server.SurvivalDownloads') as downloads, \
                patch('openrf.server.SurvivalMigration') as migration, \
                patch('openrf.server.survival_education.Education') as education, \
                patch('openrf.mesh_history.MeshHistory.separate') as history:
            self.launch('mesh_history,survival_catalog,survival_migration,survival_education')
        for factory in (catalog, downloads, migration, education, history):
            factory.assert_not_called()
        features = self.request('/api/device/features')[1]['features']
        for name in ('mesh_history','survival_catalog','survival_migration','survival_education'):
            self.assertEqual(features[name]['state'], 'disabled')
        self.assertEqual(features['survival_downloads']['state'], 'dependency_unavailable')
        self.assertEqual(features['mesh_monitor']['state'], 'dependency_unavailable')
        self.assertEqual(self.request('/api/health')[0], 200)
        self.assertEqual(self.request('/api/meta')[0], 200)
        root = '/api/emergency/survival-library'
        self.assertEqual(self.request(root)[0], 200)
        for suffix in ('/catalog','/downloads','/migration','/education'):
            self.assertEqual(self.request(root+suffix)[0], 503)
        for suffix in ('/education/inventory','/education/scan','/education/import'):
            self.assertEqual(self.request(root+suffix, 'POST', {'confirm':True})[0], 503)
        self.assertEqual(self.request('/api/mesh/dashboard/history?protocol=Meshtastic&id=test')[0],503)
        self.assertIn('history_error', self.request('/api/mesh/dashboard')[1])
        self.assertEqual(self.request(root+'/sharing')[0],200)

    def test_expected_constructor_failure_isolated(self):
        with patch('openrf.server.SurvivalCatalog', side_effect=OSError('PRIVATE LOCATION')), \
                patch('openrf.server.SurvivalDownloads') as downloads, \
                patch('openrf.server.survival_education.Education', side_effect=ImportError('optional dependency')):
            self.launch()
        downloads.assert_not_called()
        states = self.request('/api/device/features')[1]['features']
        self.assertEqual(states['survival_catalog']['state'],'unavailable')
        self.assertEqual(states['survival_education']['state'],'unavailable')
        self.assertEqual(states['survival_downloads']['state'],'dependency_unavailable')
        self.assertEqual(states['survival_migration']['state'],'initialized')
        self.assertEqual(self.request('/api/emergency/survival-library')[0],200)

    def test_download_disable_preserves_catalog_and_files(self):
        # A disabled service does not delete its previous private storage.
        marker = self.repo.path.parent / 'survival-library' / 'existing.txt'
        marker.parent.mkdir(); marker.write_bytes(b'keep')
        self.launch('survival_downloads')
        states = self.request('/api/device/features')[1]['features']
        self.assertEqual(states['survival_catalog']['state'],'initialized')
        self.assertEqual(states['survival_downloads']['state'],'disabled')
        self.assertEqual(marker.read_bytes(),b'keep')

    def test_library_failure_blocks_only_dependents(self):
        with patch('openrf.server.SurvivalLibrary', side_effect=sqlite3.OperationalError('private path')), \
                patch('openrf.server.SurvivalCatalog') as catalog, \
                patch('openrf.server.SurvivalMigration') as migration, \
                patch('openrf.server.SurvivalDownloads') as downloads:
            self.launch()
        for factory in (catalog, migration, downloads):
            factory.assert_not_called()
        states = self.request('/api/device/features')[1]['features']
        self.assertEqual(states['survival_library']['state'], 'unavailable')
        for name in ('survival_catalog','survival_migration','survival_downloads'):
            self.assertEqual(states[name]['state'], 'dependency_unavailable')
        self.assertEqual(states['survival_education']['state'], 'initialized')
        self.assertEqual(self.request('/api/emergency/survival-library')[0],503)
        self.assertEqual(self.request('/api/meta')[0],200)

    def test_invalid_launch_policy_releases_recovery_lock(self):
        with patch.dict(os.environ, {'OPENRF_DISABLED_FEATURES':'unknown'}):
            with self.assertRaisesRegex(ValueError, 'Unknown optional feature'):
                create_server(self.repo, 0)
        self.launch()
        self.assertEqual(self.request('/api/health')[0],200)

    def test_disabled_reference_services_skip_factories_and_preserve_data(self):
        parent = self.repo.path.parent
        markers = [parent / 'public-meshcore.json', parent / 'public-meshtastic.json',
                   parent / 'public-reticulum.json', parent / 'cellular-reference.sqlite3',
                   parent / 'fcc-coverage' / 'previous-pack.sqlite3']
        for marker in markers:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_bytes(b'previous data')
        with patch('openrf.public_mesh.PublicMeshDirectory') as directory, \
                patch('openrf.cellular_catalog.Catalog') as catalog, \
                patch('openrf.coverage_transfer.Manager') as transfer:
            self.launch('public_mesh,public_meshtastic,public_reticulum,cellular_catalog')
        for factory in (directory, catalog, transfer):
            factory.assert_not_called()
        states = self.request('/api/device/features')[1]['features']
        for name in ('public_mesh','public_meshtastic','public_reticulum','cellular_catalog'):
            self.assertEqual(states[name]['state'], 'disabled')
        self.assertEqual(states['coverage_transfers']['blocked_by'], ['cellular_catalog'])
        for root in ('/api/mesh/public', '/api/mesh/public/meshtastic', '/api/mesh/public/reticulum'):
            for suffix in ('', '/status'):
                self.assertEqual(self.request(root+suffix)[0], 503)
            for action in ('refresh', 'clear'):
                self.assertEqual(self.request(root+'/'+action, 'POST', {'confirm':True})[0], 503)
        for suffix in ('reference/status','reference/view','coverage/downloads/status','coverage/downloads/job'):
            self.assertEqual(self.request('/api/cellular/'+suffix)[0],503)
        for suffix in ('reference/refresh','reference/coverage/import','coverage/downloads/trip-plan',
                       *('coverage/downloads/'+a for a in ('start','pause','resume','update','remove','cancel'))):
            self.assertEqual(self.request('/api/cellular/'+suffix,'POST',{'confirm':True})[0],503)
        self.assertEqual(self.request('/api/cellular/reference/status', authenticated=False)[0],401)
        self.assertEqual(self.request('/api/mesh/public', headers={'Origin':'https://evil.invalid'})[0],403)
        for path in ('/api/meta', '/api/mesh/dashboard', '/api/emergency/survival-library', '/'):
            self.assertEqual(self.request(path)[0],200)
        for marker in markers:
            self.assertEqual(marker.read_bytes(),b'previous data')

    def test_transfer_disable_preserves_read_only_inventory(self):
        with patch('openrf.coverage_transfer.Manager') as transfer:
            self.launch('coverage_transfers,public_meshtastic')
        transfer.assert_not_called()
        states = self.request('/api/device/features')[1]['features']
        self.assertEqual(states['coverage_transfers']['state'],'disabled')
        self.assertEqual(states['cellular_catalog']['state'],'initialized')
        for path in ('/api/cellular/reference/status','/api/cellular/coverage/downloads/status',
                     '/api/mesh/public','/api/mesh/public/reticulum'):
            self.assertEqual(self.request(path)[0],200)
        self.assertEqual(self.request('/api/cellular/coverage/downloads/job')[0],503)
        self.assertEqual(self.request('/api/mesh/public/meshtastic')[0],503)

    def test_cellular_constructor_failure_isolated(self):
        with patch('openrf.cellular_catalog.Catalog', side_effect=sqlite3.OperationalError('PRIVATE PATH')), \
                patch('openrf.coverage_transfer.Manager') as transfer, self.assertLogs(level='WARNING') as logs:
            self.launch()
        transfer.assert_not_called()
        self.assertNotIn('PRIVATE PATH',' '.join(logs.output))
        states = self.request('/api/device/features')[1]['features']
        self.assertEqual(states['cellular_catalog']['state'],'unavailable')
        self.assertEqual(states['coverage_transfers']['state'],'dependency_unavailable')
        self.assertEqual(states['public_mesh']['state'],'initialized')
        self.assertEqual(self.request('/api/cellular/reference/status')[0],503)
        self.assertEqual(self.request('/api/mesh/public')[0],200)

    def test_all_transports_disabled_no_construction_and_core_available(self):
        marker = self.repo.path.parent / 'mesh-history.sqlite3'
        marker.write_bytes(b'previous private mesh data')
        ret_marker = self.repo.path.parent / 'reticulum' / 'private-marker'
        ret_marker.parent.mkdir(); ret_marker.write_bytes(b'keep')
        with patch('openrf.server.MeshManager') as mesh, \
                patch('openrf.server.MeshCoreManager') as core, \
                patch('openrf.server.ReticulumManager') as ret:
            self.launch('mesh_manager,meshcore_manager,reticulum_manager')
        for factory in (mesh,core,ret):
            factory.assert_not_called()
        states = self.request('/api/device/features')[1]['features']
        for name in ('mesh_manager','meshcore_manager','reticulum_manager'):
            self.assertEqual(states[name]['state'],'disabled')
        paths = ['/api/mesh/'+x for x in ('status','messages','nodes')]
        paths += ['/api/meshcore/'+x for x in ('status','contacts','messages')]
        paths += ['/api/reticulum/'+x for x in ('status','diagnostics','messages','files/status','contacts','history','attachments/test','files/download/test')]
        for path in paths:
            status,body=self.request(path)
            self.assertEqual(status,503,path)
            self.assertEqual(body['error_code'],'feature_unavailable',path)
        actions = ['/api/mesh/'+x for x in ('connect','disconnect','mode','history','nodes/alias','history/clear','send')]
        actions += ['/api/meshcore/'+x for x in ('connect','disconnect','refresh','send')]
        actions += ['/api/reticulum/'+x for x in ('start','stop','announce','send','files/announce','files/arm','files/send','files/cancel','contacts','contacts/delete','history','history/clear')]
        for path in actions:
            self.assertEqual(self.request(path,'POST',{})[0],503,path)
        self.assertEqual(self.request('/api/mesh/send','POST',{},authenticated=False)[0],401)
        self.assertEqual(self.request('/api/reticulum/start','POST',{},headers={'Origin':'https://evil.invalid'})[0],403)
        for path in ('/api/meta','/api/mesh/public','/api/mesh/dashboard','/api/mesh/connections','/api/emergency/dashboard','/api/emergency/transport-readiness','/api/emergency/outbox','/api/emergency/inbox','/api/reticulum/rnode/readiness'):
            self.assertEqual(self.request(path)[0],200,path)
        report=self.request('/api/mesh/connections')[1]
        for name in ('meshtastic','meshcore','reticulum'):
            self.assertFalse(report[name]['service_available'])
        self.assertTrue(all(n['count'] is None for n in self.request('/api/mesh/dashboard')[1]['networks']))
        self.assertEqual(self.request('/api/emergency/inbox/scan','POST',{})[1]['unavailable_transports'],['meshtastic','reticulum'])
        self.assertEqual(marker.read_bytes(),b'previous private mesh data')
        self.assertEqual(ret_marker.read_bytes(),b'keep')

    def test_unavailable_transport_keeps_local_queue_and_other_transport_usable(self):
        with patch('openrf.server.MeshManager',side_effect=OSError('PRIVATE FILE')):
            self.launch('meshcore_manager')
        states=self.request('/api/device/features')[1]['features']
        self.assertEqual(states['mesh_manager']['state'],'unavailable')
        self.assertEqual(states['reticulum_manager']['state'],'initialized')
        status,draft=self.request('/api/emergency/sos/draft','POST',{'template':'SAFE','recipient':'Team','message':'Ready','location':None})
        self.assertEqual(status,201)
        draft_id=draft['record']['id']
        packet={'draft_id':draft_id,'transport':'meshtastic','destination':'!1234abcd','channel':0,'text':'Status OK'}
        self.assertEqual(self.request('/api/emergency/sos/handoff','POST',packet)[0],503)
        status,result=self.request('/api/emergency/outbox','POST',packet)
        self.assertEqual(status,201)
        entry=result['entry']['id']
        self.assertEqual(self.request(f'/api/emergency/outbox/{entry}/send','POST',{})[0],409)
        self.assertEqual(self.request('/api/emergency/outbox')[1]['entries'][0]['state'],'READY_LOCAL_ONLY')
        self.assertEqual(self.server.emergency_store.send_attempts(draft_id),[])
        other=packet | {'transport':'reticulum','destination':'a'*32,'channel':None}
        status,result=self.request('/api/emergency/outbox','POST',other)
        self.assertEqual(status,201)
        with patch.object(self.server.reticulum_manager,'send',return_value={'status':'PATH_REQUESTED_NOT_SENT'}) as send:
            self.assertEqual(self.request(f"/api/emergency/outbox/{result['entry']['id']}/send",'POST',{})[0],202)
            send.assert_called_once()
        with patch.object(self.server.reticulum_manager,'messages',return_value={'messages':[]}) as messages:
            status,result=self.request('/api/emergency/inbox/scan','POST',{})
            self.assertEqual(status,200)
            self.assertEqual(result['unavailable_transports'],['meshtastic'])
            messages.assert_called_once()
        readiness=self.request('/api/emergency/transport-readiness')[1]
        self.assertFalse(readiness['meshtastic']['service_available'])
        self.assertTrue(readiness['reticulum']['service_available'])

    def test_disabled_peer_does_not_remove_active_serial_ownership(self):
        from openrf.serial_access import safe_weather_serial_query
        from openrf.weather_serial import WeatherSerialError
        self.launch('meshcore_manager,reticulum_manager')
        with patch.object(self.server.mesh_manager,'status',return_value={'port':'ttyACM0','state':'STOPPING'}), \
                patch('openrf.weather_serial.query_weather_port') as query:
            with self.assertRaises(WeatherSerialError):
                safe_weather_serial_query(self.server,'ttyACM0',snapshot=True)
            query.assert_not_called()
            safe_weather_serial_query(self.server,'ttyACM1',snapshot=True)
            query.assert_called_once()
        with patch.object(self.server.mesh_manager,'connect',return_value={'connected':True}) as connect:
            self.assertEqual(self.request('/api/mesh/connect','POST',{'port':'/dev/ttyUSB0'})[0],200)
            connect.assert_called_once()

    def test_all_allowlisted_features_disabled_together(self):
        from openrf.optional_features import DISABLEABLE
        self.launch(','.join(sorted(DISABLEABLE)))
        states=self.request('/api/device/features')[1]['features']
        self.assertEqual(len(states),34)
        self.assertEqual({name for name,record in states.items() if record['state']=='disabled'},DISABLEABLE)
        for name in ('survival_library',):
            self.assertEqual(states[name]['state'],'initialized')
        for path in ('/api/health','/api/meta','/api/device/storage','/api/emergency/dashboard','/api/emergency/outbox','/api/emergency/survival-library','/api/mesh/dashboard','/api/mesh/connections','/'):
            self.assertEqual(self.request(path)[0],200,path)
        self.assertEqual(self.request('/api/device/features',authenticated=False)[0],401)
