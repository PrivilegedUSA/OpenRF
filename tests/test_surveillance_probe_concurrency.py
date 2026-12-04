"""Camera diagnostic concurrency contract; no physical device access."""
import threading
import unittest
from unittest.mock import patch

from openrf.server import Handler
import test_surveillance_v180


class CameraProbeConcurrencyTests(unittest.TestCase):
    setUp = test_surveillance_v180.ProbeAPITests.setUp
    tearDown = test_surveillance_v180.ProbeAPITests.tearDown
    request = test_surveillance_v180.ProbeAPITests.request

    def test_slot_released_before_http_response(self):
        # Inspect the lock at response time instead of relying on a lucky
        # scheduling window between the client and the server thread.
        observations = []
        original = Handler._json

        def inspect_response(handler, status, payload):
            if handler.path.endswith('/probe'):
                free = handler.server.surveillance_probe_lock.acquire(blocking=False)
                observations.append((status, free))
                if free:
                    handler.server.surveillance_probe_lock.release()
            return original(handler, status, payload)

        with patch.object(Handler, '_json', inspect_response), patch(
            'openrf.surveillance.probe_camera', return_value={'state': 'STREAM_FOUND'}
        ) as probe:
            path = f'/api/surveillance/cameras/{self.camera["id"]}/probe'
            for _ in range(3):
                self.assertEqual(self.request('POST', path)[0], 200)
                self.assertEqual(self.request('POST', '/api/surveillance/cameras/987654/probe')[0], 404)
            self.assertEqual(probe.call_count, 3)
        self.assertEqual(observations, [(200, True), (404, True)] * 3)

    def test_active_probe_rejects_overlap_then_recovers(self):
        entered = threading.Event()
        release = threading.Event()
        results = []
        errors = []
        path = f'/api/surveillance/cameras/{self.camera["id"]}/probe'

        def slow_probe(_):
            entered.set()
            if not release.wait(4):
                raise RuntimeError('test did not release mocked probe')
            return {'state': 'STREAM_FOUND'}

        def first_request():
            try:
                results.append(self.request('POST', path))
            except Exception as exc:
                errors.append(exc)

        with patch('openrf.surveillance.probe_camera', side_effect=slow_probe) as probe:
            worker = threading.Thread(target=first_request)
            worker.start()
            try:
                self.assertTrue(entered.wait(3))
                self.assertEqual(self.request('POST', path)[0], 429)
                self.assertEqual(probe.call_count, 1)
            finally:
                release.set()
                worker.join(6)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors, [])
            self.assertEqual(results, [(200, {'state': 'STREAM_FOUND'})])
            self.assertEqual(self.request('POST', path)[0], 200)
            self.assertEqual(probe.call_count, 2)
