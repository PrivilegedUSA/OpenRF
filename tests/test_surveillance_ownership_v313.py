"""Fault-injection tests for schedule and motion ownership; no physical camera."""
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from openrf.surveillance import SurveillanceError
from openrf.surveillance_live_motion import LiveMotionService
from openrf.surveillance_schedules import SurveillanceSchedules
from openrf.survival_library import Library
from openrf.survival_migration import Migration
from openrf.survival_education import Education
from test_surveillance_v185 import FakeCameras, FakeRecordings


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'fixture.db'
        self.records = FakeRecordings()
        self.records.list = lambda: []

    def test_schedule_retains_failed_stop_and_does_not_stop_replacement(self):
        schedules = SurveillanceSchedules(self.path, FakeCameras(), self.records, start_thread=False)
        self.records.start({'id': 1}); schedules.owned[1] = 1
        with patch.object(self.records, 'stop', side_effect=subprocess.TimeoutExpired('fixture', 1)):
            self.assertFalse(schedules.close())
            self.assertEqual(schedules.owned, {1: 1})
        self.records.active[1] = (55, object())
        self.assertTrue(schedules.close())
        self.assertEqual(self.records.active[1][0], 55)
        self.assertEqual(self.records.stopped, 0)

    def test_schedule_remove_preserves_definition_until_stop_succeeds(self):
        schedules = SurveillanceSchedules(self.path, FakeCameras(), self.records, start_thread=False)
        ident = schedules.add({'camera_id': 1, 'weekdays': [0], 'start_time': '08:00', 'end_time': '09:00', 'time_zone': 'UTC'})['id']
        self.records.start({'id': 1}); schedules.owned[1] = 1
        with patch.object(self.records, 'stop', side_effect=SurveillanceError('fixture')):
            with self.assertRaises(SurveillanceError): schedules.remove(ident)
            self.assertEqual(len(schedules.status()['schedules']), 1)
        self.assertTrue(schedules.remove(ident))
        self.assertFalse(schedules.owned)

    def test_disarm_reports_pending_cleanup_and_blocks_rearm(self):
        schedules = SurveillanceSchedules(self.path, FakeCameras(), self.records, start_thread=False)
        schedules.add({'camera_id': 1, 'weekdays': [0], 'start_time': '08:00', 'end_time': '09:00', 'time_zone': 'UTC'})
        schedules.arm(True); self.records.start({'id': 1}); schedules.owned[1] = 1
        with patch.object(self.records, 'stop', side_effect=SurveillanceError('fixture')):
            state = schedules.arm(False)
            self.assertFalse(state['armed']); self.assertEqual(state['schedules'][0]['state'], 'STOPPING')
            self.assertEqual(state['active_camera_ids'], [1])
            with self.assertRaises(SurveillanceError): schedules.arm(True)
        self.assertEqual(schedules.arm(False)['active_camera_ids'], [])
        self.assertTrue(schedules.arm(True)['armed'])
        self.assertTrue(schedules.close())

    def motion_context(self):
        service = LiveMotionService(self.path, self.records)
        ctx = {'camera': {'id': 1, 'name': 'Fixture'}, 'owned_recording_id': 1,
               'clip_timer': None, 'event_id': None, 'clip_lock': threading.Lock(),
               'cleanup_lock': threading.Lock(), 'timers': [], 'process': None,
               'stop': threading.Event(), 'expired': False, 'last_frame_utc': None,
               'candidates': 0, 'detail': '', 'state': 'STOPPING', 'thread': Mock(),
               'started_utc': None, 'sensitivity': 'medium'}
        ctx['thread'].is_alive.return_value = False
        service.current = ctx
        return service, ctx

    def test_stale_clip_timer_and_replacement_manual_recording(self):
        service, ctx = self.motion_context()
        ctx['owned_recording_id'] = 2
        self.records.active[1] = (2, object())
        self.assertTrue(service._finish_owned_clip(ctx, 1))
        self.assertEqual(ctx['owned_recording_id'], 2)
        self.records.active[1] = (3, object())
        self.assertTrue(service._finish_owned_clip(ctx, 2))
        self.assertEqual(self.records.active[1][0], 3)
        self.assertEqual(self.records.stopped, 0)

    def test_motion_failed_stop_is_retryable(self):
        service, ctx = self.motion_context(); self.records.start({'id': 1})
        with patch.object(self.records, 'stop', side_effect=SurveillanceError('fixture')):
            self.assertFalse(service.close())
            self.assertIs(service.current, ctx)
            self.assertEqual(ctx['owned_recording_id'], 1)
        self.assertTrue(service.close()); self.assertIsNone(service.current)
        self.assertEqual(self.records.stopped, 1)

    def test_motion_waits_for_active_timer(self):
        service, ctx = self.motion_context(); self.records.start({'id': 1})
        timer = Mock(); timer.is_alive.return_value = True; ctx['timers'].append(timer)
        self.assertFalse(service.close()); self.assertIs(service.current, ctx)
        self.assertEqual(self.records.stopped, 0); timer.cancel.assert_called_once()
        timer.is_alive.return_value = False
        self.assertTrue(service.close()); self.assertEqual(self.records.stopped, 1)

    def test_motion_keeps_unreaped_process(self):
        service, ctx = self.motion_context(); ctx['owned_recording_id'] = None
        proc = Mock(stdout=None); proc.poll.return_value = None
        proc.wait.side_effect = subprocess.TimeoutExpired('fixture', 1); ctx['process'] = proc
        self.assertFalse(service.close()); self.assertIs(ctx['process'], proc)
        proc.poll.return_value = 0
        self.assertTrue(service.close()); self.assertIsNone(service.current)

    def test_migration_close_reports_active_worker_and_blocks_resume(self):
        manager = Migration(Library(self.path)); worker = Mock(); worker.is_alive.return_value = True
        manager.worker = worker
        self.assertFalse(manager.close()); self.assertTrue(manager.stop_event.is_set())
        with self.assertRaisesRegex(ValueError, 'shutting down'): manager.resume()
        worker.is_alive.return_value = False; self.assertTrue(manager.close())

    def test_education_close_keeps_unreaped_process(self):
        manager = Education(); proc = Mock(); proc.poll.return_value = None; manager.process = proc
        with patch.object(manager, '_terminate', side_effect=subprocess.TimeoutExpired('fixture', 1)):
            self.assertFalse(manager.close()); self.assertIs(manager.process, proc)
        proc.poll.return_value = 0
        self.assertTrue(manager.close()); self.assertIsNone(manager.process)
