"""Phase 0H: synthetic child processes and injected shutdown failures, never RF hardware."""
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from openrf.radio import RadioReceiver, RadioError
from openrf.receive_lifecycle import stop_receiver
from openrf.sdr_capture import SdrCaptureManager, CaptureError
from openrf.weather_rtl433 import WeatherRtl433Manager, WeatherReceiverError
from openrf.server import OpenRFHTTPServer, Handler

RADIO = {'frequency_mhz': 99.5, 'mode': 'wfm', 'duration_seconds': 5}
SDR = {'start_mhz': 88, 'stop_mhz': 108, 'step_khz': 100, 'duration_seconds': 10}
WEATHER = {'frequency_mhz': 433.92, 'duration_seconds': 10}


class StuckChild:
    def __init__(self):
        self.returncode = None
        self.release = False
        self.stdout = self.stderr = self.stdin = None

    def poll(self):
        return self.returncode

    def terminate(self):
        if self.release:
            self.returncode = -15

    def kill(self):
        if self.release:
            self.returncode = -9

    def wait(self, timeout):
        if self.returncode is None:
            raise subprocess.TimeoutExpired('synthetic receiver', timeout)
        return self.returncode

    def communicate(self, timeout):
        raise subprocess.TimeoutExpired('synthetic receiver', timeout)


class ReceiverShutdownTests(unittest.TestCase):
    def test_real_child_worker_launch_failure_reaps_pipes_and_allows_retry(self):
        children = []
        def launch(*args, **kwargs):
            child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], **kwargs)
            children.append(child)
            return child
        manager = RadioReceiver(lookup=lambda _: 'synthetic', popen=launch)
        self.addCleanup(manager.close)
        with patch('openrf.radio.threading.Thread.start', side_effect=RuntimeError('private failure')):
            with self.assertRaises(RadioError) as err:
                manager.start(RADIO)
        self.assertNotIn('private failure', str(err.exception))
        self.assertFalse(manager.status()['running'])
        self.assertIsNotNone(children[0].poll())
        self.assertTrue(children[0].stdout.closed)
        self.assertTrue(children[0].stderr.closed)
        manager.start(RADIO)
        self.assertTrue(manager.close())
        self.assertIsNotNone(children[1].poll())
        self.assertTrue(children[1].stdout.closed)
        self.assertFalse(manager.status()['running'])
        with self.assertRaises(RadioError):
            manager.start(RADIO)

    def test_blocked_worker_is_not_joined_forever_or_stripped_of_pipes(self):
        release = threading.Event()
        worker = threading.Thread(target=release.wait, daemon=True)
        worker.start()
        child = Mock()
        child.poll.return_value = None
        try:
            self.assertFalse(stop_receiver(child, worker, timeout=.01))
            child.communicate.assert_not_called()
            child.wait.assert_not_called()
            child.stdout.close.assert_not_called()
        finally:
            release.set()
            worker.join(1)
        child.poll.return_value = -9
        child.stdin = child.stdout = child.stderr = None
        self.assertTrue(stop_receiver(child, worker, timeout=.01))

    def test_radio_failed_reaping_retains_busy_slot_until_close_retry(self):
        child = StuckChild()
        manager = RadioReceiver(lookup=lambda _: 'synthetic', popen=lambda *a, **k: child)
        manager.start(RADIO)
        manager.worker.join(1)
        self.assertTrue(manager.status()['running'])
        self.assertEqual(manager.status()['current']['state'], 'FAILED')
        self.assertFalse(manager.close())
        self.assertIs(manager.process, child)
        child.release = True
        self.assertTrue(manager.close())
        self.assertIsNone(manager.process)
        self.assertFalse(manager.status()['running'])

    def test_sdr_failed_reaping_retains_capture_and_retries_without_valid_csv(self):
        with tempfile.TemporaryDirectory() as temp:
            child = StuckChild()
            manager = SdrCaptureManager(Path(temp), lookup=lambda _: 'synthetic', popen=lambda *a, **k: child)
            record = manager.start(SDR)
            manager.active['_thread'].join(1)
            self.assertTrue(manager.status()['running'])
            self.assertFalse(manager.close())
            self.assertIs(manager.active['_process'], child)
            with self.assertRaises(CaptureError):
                manager.csv(record['id'])
            child.release = True
            self.assertTrue(manager.close())
            self.assertFalse(manager.status()['running'])
            self.assertEqual(manager.list_saved()[0]['state'], 'STOPPED')

    def test_weather_failed_reaping_retains_capture_until_retry(self):
        child = StuckChild()
        manager = WeatherRtl433Manager(lookup=lambda _: 'synthetic', popen=lambda *a, **k: child)
        manager.start(WEATHER)
        manager._active['_thread'].join(1)
        self.assertTrue(manager.status()['running'])
        self.assertFalse(manager.close())
        self.assertIs(manager._active['_process'], child)
        child.release = True
        self.assertTrue(manager.close())
        self.assertFalse(manager.status()['running'])
        self.assertEqual(manager.status()['run']['state'], 'STOPPED')
        with self.assertRaises(WeatherReceiverError):
            manager.start(WEATHER)

    def test_scan_dependency_and_recovery_lock_are_retained_until_retry(self):
        http = OpenRFHTTPServer(('127.0.0.1', 0), Handler)
        http.ham_scan = Mock()
        http.radio_receiver = Mock()
        http.recovery_lock = lock = Mock()
        lock.__exit__ = Mock()
        http.ham_scan.close.return_value = False
        try:
            with self.assertLogs(level='WARNING'):
                self.assertFalse(http.server_close())
            http.radio_receiver.close.assert_not_called()
            lock.__exit__.assert_not_called()
        finally:
            http.ham_scan.close.return_value = True
            self.assertTrue(http.server_close())
        http.radio_receiver.close.assert_called_once()
        lock.__exit__.assert_called_once()
