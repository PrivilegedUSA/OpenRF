"""Explicit, bounded USB receive audio only. Never open serial/HID or playback."""
from __future__ import annotations
import secrets
import subprocess
import threading

from .ham_transceiver import inspect_interfaces, receive_inputs
from .receive_lifecycle import close_exited_pipes
from .radio import RadioReceiver, RadioError, now_utc, pcm_to_wav

RATE = 16000
SELECTION_KEYS = {'driver', 'usb_path', 'connection', 'card', 'pcm'}


class HamAudioReceiver(RadioReceiver):
    def __init__(self, *, inventory=inspect_interfaces, **kwargs):
        super().__init__(**kwargs)
        self.inventory = inventory

    def status(self):
        with self.lock:
            return {'current': self._public(self.active or self.last), 'running': bool(self.active),
                    'arecord_available': bool(self.lookup('arecord')), 'transmit_supported': False,
                    'audio_delivery': 'BOUNDED_PLAYBACK_NOT_LIVE', 'saved_to_disk': False}

    def validate_selection(self, selection):
        if (not isinstance(selection, dict) or set(selection) != SELECTION_KEYS or
                any(type(selection[k]) is not str or len(selection[k]) > 80 for k in ('driver', 'usb_path', 'connection')) or
                any(type(selection[k]) is not int or not 0 <= selection[k] <= 9999 for k in ('card', 'pcm'))):
            raise RadioError('Select an enumerated USB capture endpoint.', 'invalid_ham_input', 400)
        if selection not in receive_inputs(self.inventory()):
            raise RadioError('Selected input missing or changed. Inspect interfaces again.', 'ham_input_changed')

    def start(self, settings):
        if (not isinstance(settings, dict) or set(settings) != {'selection', 'duration_seconds', 'receive_only_confirmed'} or
                settings['receive_only_confirmed'] is not True or type(settings['duration_seconds']) is not int or
                settings['duration_seconds'] not in (5, 10, 15)):
            raise RadioError('Choose a 5, 10 or 15 second test and confirm receive-only setup.', 'invalid_ham_settings', 400)
        selection = settings['selection']
        duration = settings['duration_seconds']
        with self.lock:
            if self.closed or self.active:
                raise RadioError('Receive test busy or shutting down.', 'ham_busy')
            self.validate_selection(selection)
            tool = self.lookup('arecord')
            if not tool:
                raise RadioError('Install alsa-utils in Linux to use the receive test.', 'arecord_missing', 503)
            argv = [tool, '-q', '-D', f"plughw:{selection['card']},{selection['pcm']}", '-t', 'raw',
                    '-f', 'S16_LE', '-c', '1', '-r', str(RATE), '-d', str(duration)]
            record = {'id': secrets.token_hex(8), 'state': 'RUNNING', 'selection': dict(selection),
                      'duration_seconds': duration, 'started_at_utc': now_utc(),
                      'audio_source': 'USB_CAPTURE_UNVERIFIED_RADIO', 'radio_verified': False}
            self.wav = None
            self.last = None
            try:
                process = self.popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, close_fds=True)
            except OSError as exc:
                raise RadioError('Unable to start USB capture. Check Linux audio access.', 'ham_audio_failed', 503) from exc
            self.process, self.active, self.stop_requested = process, record, False
            self._start_worker(self._finish_input, (process, record))
            return self._public(record)

    def _finish_input(self, process, record):
        audio = None
        state, message = 'FAILED', 'Capture failed or ended early. Check USB connection, input permissions and audio level.'
        try:
            pcm, _ = process.communicate(timeout=record['duration_seconds'] + 4)
            if process.returncode == 0 and len(pcm or b'') == record['duration_seconds'] * RATE * 2:
                self.validate_selection(record['selection'])
                audio = pcm_to_wav(pcm, RATE)
                state, message = 'READY', None
        except (OSError, ValueError, subprocess.SubprocessError, RadioError):
            try:
                process.kill()
                process.communicate(timeout=2)
            except (OSError, subprocess.SubprocessError):
                pass
        with self.lock:
            if self.stop_requested or self.closed:
                state, audio, message = 'STOPPED', None, 'Stopped; incomplete audio discarded.'
            record.update(state=state, finished_at_utc=now_utc())
            if message:
                record['error'] = message
            if self.active is record:
                if not close_exited_pipes(process):
                    record.update(state="FAILED", error="Receiver cleanup incomplete; shut down and retry cleanup.")
                    self.wav = None
                else:
                    self.last, self.active, self.wav, self.process = record, None, audio, None

    def discard(self):
        with self.lock:
            if self.active:
                raise RadioError('Stop capture before discarding.', 'ham_busy')
            self.last, self.wav = None, None
