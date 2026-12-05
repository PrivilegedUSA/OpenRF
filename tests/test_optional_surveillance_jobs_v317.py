import json
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from test_optional_features_v314 import OptionalHTTPTests as _HTTP


class OptionalSurveillanceJobsTests(unittest.TestCase):
    setUp = _HTTP.setUp
    launch = _HTTP.launch
    request = _HTTP.request
    surveillance = ('surveillance_store', 'surveillance_previews', 'surveillance_recordings',
                    'surveillance_motion', 'surveillance_live_motion', 'surveillance_schedules')
    jobs = ('topo_jobs', 'trip_map_jobs', 'camera_import_manager',
            'national_alpr_manager', 'national_traffic_manager')

    def test_disabled_skips_all_factories_and_preserves_data(self):
        marker = self.repo.path.parent / 'surveillance-recordings' / 'previous.mp4'
        marker.parent.mkdir(); marker.write_bytes(b'previous recording')
        factories = ('SurveillanceStore', 'PreviewSlots', 'RecordingManager', 'MotionHistory',
                     'LiveMotionService', 'SurveillanceSchedules', 'TopographicJobs', 'TripMapJobs',
                     'camera_jobs.ImportManager', 'national_alpr.UpdateManager', 'national_traffic.UpdateManager')
        with ExitStack() as stack:
            mocks = [stack.enter_context(patch('openrf.server.' + name)) for name in factories]
            self.launch(','.join((self.surveillance[0], *self.jobs)))
        for mock in mocks:
            mock.assert_not_called()
        states = self.request('/api/device/features')[1]['features']
        for name in (self.surveillance[0], *self.jobs):
            self.assertEqual(states[name]['state'], 'disabled')
        for name in self.surveillance[1:]:
            self.assertEqual(states[name]['state'], 'dependency_unavailable')
        self.assertEqual(marker.read_bytes(), b'previous recording')
        for path in ('/api/health', '/api/meta', '/api/maps/catalog', '/api/vector/status',
                     '/api/mesh/status', '/api/surveillance/usb-devices', '/api/surveillance/audio-devices',
                     '/api/maps/areas', '/api/cameras?bounds=%5B-123,38,-122,39%5D'):
            self.assertEqual(self.request(path)[0], 200, path)
        inv = self.request('/api/maps')[1]
        self.assertFalse(inv['downloads_enabled']); self.assertFalse(inv['trip_download_enabled'])
        self.assertTrue(inv['imports_enabled'])

    def test_disabled_route_contracts_and_security(self):
        self.launch(','.join((self.surveillance[0], *self.jobs)))
        get_paths = ('/api/surveillance', '/api/surveillance/cameras/1/ptz',
                     '/api/surveillance/recordings/1/thumbnail', '/api/surveillance/recordings/1/file',
                     '/api/surveillance/cameras/1/live', '/api/maps/topographic/status', '/api/maps/trips/status',
                     '/api/cameras/import-status', '/api/cameras/traffic-snapshot', '/api/cameras/snapshot')
        post_paths = ('/api/surveillance/recordings/1/motion-scan', '/api/surveillance/cameras/1/motion/start',
                      '/api/surveillance/cameras/1/motion/stop', '/api/surveillance/cameras/1/record',
                      '/api/surveillance/cameras/1/stop', '/api/surveillance/cameras/1/snapshot',
                      '/api/surveillance/cameras/1/ptz', '/api/surveillance/cameras/1/probe',
                      '/api/surveillance/schedules', '/api/surveillance/schedules/arm',
                      '/api/surveillance/cleanup/preview', '/api/surveillance/cleanup/apply',
                      '/api/surveillance/cameras', '/api/surveillance/cameras/1',
                      '/api/maps/topographic/start', '/api/maps/topographic/cancel', '/api/maps/trips/start',
                      '/api/maps/trips/cancel', '/api/cameras/nationwide/update', '/api/cameras/traffic-snapshot/update',
                      '/api/cameras/snapshot/update', '/api/cameras/import-osm', '/api/cameras/import-start',
                      '/api/cameras/snapshot/upload')
        delete_paths = ('/api/surveillance/schedules/1', '/api/surveillance/motion-scans/1',
                        '/api/surveillance/recordings/1', '/api/surveillance/cameras/1')
        for method, paths in [('GET', get_paths), ('POST', post_paths), ('DELETE', delete_paths)]:
            for path in paths:
                status, data = self.request(path, method, {} if method == 'POST' else None)
                self.assertEqual((status, data['error_code']), (503, 'feature_unavailable'), (method, path))
        self.assertEqual(self.request('/api/surveillance', authenticated=False)[0], 401)
        self.assertEqual(self.request('/api/cameras/snapshot/upload', 'POST', {}, headers={'Origin':'https://evil.invalid'})[0], 403)

    def test_recorder_failure_blocks_dependents_and_preserves_other_modules(self):
        with patch('openrf.server.RecordingManager', side_effect=OSError('PRIVATE PATH')), \
                patch('openrf.server.MotionHistory') as motion, patch('openrf.server.LiveMotionService') as live, \
                patch('openrf.server.SurveillanceSchedules') as schedules, self.assertLogs(level='WARNING') as logs:
            self.launch()
        self.assertNotIn('PRIVATE PATH', ' '.join(logs.output))
        for factory in (motion, live, schedules): factory.assert_not_called()
        states = self.request('/api/device/features')[1]['features']
        self.assertEqual(states['surveillance_recordings']['state'], 'unavailable')
        self.assertEqual(states['surveillance_store']['state'], 'initialized')
        for name in self.surveillance[3:]: self.assertEqual(states[name]['state'], 'dependency_unavailable')
        self.assertEqual(self.request('/api/surveillance')[0], 503)
        self.assertEqual(self.request('/api/surveillance/cameras/1/live')[0], 503)
        self.assertEqual(self.request('/api/maps/topographic/status')[0], 200)
        self.assertEqual(self.request('/api/mesh/status')[0], 200)

    def test_independent_job_failure_and_no_partial_combined_start(self):
        with patch('openrf.server.national_alpr.UpdateManager', side_effect=OSError('private')):
            self.launch('topo_jobs')
        self.assertEqual(self.request('/api/maps/topographic/status')[0], 503)
        self.assertEqual(self.request('/api/maps/trips/status')[0], 200)
        self.assertTrue(self.request('/api/maps')[1]['downloads_enabled'])
        self.assertEqual(self.request('/api/cameras/snapshot')[0], 503)
        self.assertEqual(self.request('/api/cameras/traffic-snapshot')[0], 200)
        with patch.object(self.server.national_traffic_manager, 'start', return_value={'running': True}) as start:
            self.assertEqual(self.request('/api/cameras/nationwide/update', 'POST', {})[0], 503)
            start.assert_not_called()
            self.assertEqual(self.request('/api/cameras/traffic-snapshot/update', 'POST', {})[0], 202)
            start.assert_called_once()
        self.assertEqual(self.request('/api/surveillance')[0], 200)
