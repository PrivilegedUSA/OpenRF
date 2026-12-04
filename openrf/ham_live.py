"""Bounded, leased USB RX stream. No playback device, microphone or PTT access."""
from __future__ import annotations
import base64
from collections import deque
import os
import secrets
import select
import subprocess
import threading
import time
from .ham_audio import HamAudioReceiver, RATE
from .receive_lifecycle import close_exited_pipes
from .radio import RadioError, now_utc

CHUNK = RATE * 2 // 4  # 250 ms mono S16_LE
LEASE = 6
MAX_SESSION = 300
RING = 12


class HamLiveReceiver(HamAudioReceiver):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.frames = deque(maxlen=RING)
        self.token = None
        self.deadline = self.hard_deadline = 0
        self.seq = 0
        self.worker = None

    def status(self):
        with self.lock:
            return {'running': bool(self.active), 'current': self._public(self.active or self.last),
                    'arecord_available': bool(self.lookup('arecord')), 'transmit_supported': False,
                    'sample_rate': RATE, 'saved_to_disk': False}

    def start(self, settings):
        if not isinstance(settings, dict) or set(settings) != {'selection', 'receive_only_confirmed'} or settings['receive_only_confirmed'] is not True:
            raise RadioError('Select a USB input and confirm physical receive-only setup.', 'invalid_live_settings', 400)
        with self.lock:
            if self.closed or self.active:
                raise RadioError('Live receiver busy or closed.', 'ham_busy')
            selection = settings['selection']
            self.validate_selection(selection)
            tool = self.lookup('arecord')
            if not tool:
                raise RadioError('Install alsa-utils.', 'arecord_missing', 503)
            argv = [tool, '-q', '-D', f"plughw:{selection['card']},{selection['pcm']}", '-t', 'raw', '-f', 'S16_LE', '-c', '1', '-r', str(RATE)]
            try:
                process = self.popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, close_fds=True)
            except OSError as exc:
                raise RadioError('Unable to open selected USB capture.', 'ham_audio_failed', 503) from exc
            self.process = process
            self.active = {'id': secrets.token_hex(8), 'state': 'RUNNING', 'started_at_utc': now_utc(), 'selection': dict(selection), 'radio_verified': False}
            self.last = None
            self.frames.clear()
            self.seq = 0
            self.token = secrets.token_urlsafe(24)
            self.deadline = time.monotonic() + LEASE
            self.hard_deadline = time.monotonic() + MAX_SESSION
            self.stop_requested = False
            self._start_worker(self._run, (process, self.active))
            return {'current': self._public(self.active), 'token': self.token, 'sample_rate': RATE, 'max_seconds': MAX_SESSION}

    def _authenticate(self, token):
        if not isinstance(token, str) or not token.isascii() or len(token) != 32 or not self.token or not secrets.compare_digest(token, self.token):
            raise RadioError('Live session token invalid or expired.', 'live_token', 403)

    def poll(self, settings):
        if not isinstance(settings, dict) or set(settings) != {'token', 'after'} or type(settings['after']) is not int or settings['after'] < 0:
            raise RadioError('Invalid live polling request.', 'invalid_live_poll', 400)
        with self.lock:
            self._authenticate(settings['token'])
            valid = bool(self.active) and not self.stop_requested and time.monotonic() < min(self.deadline, self.hard_deadline)
            if valid:
                self.deadline = time.monotonic() + LEASE
            after = settings['after']
            frames = [(seq, data) for seq, data in self.frames if seq > after] if valid else []
            return {'running': valid, 'current': self._public(self.active or self.last),
                    'gap': bool(frames and frames[0][0] > after + 1), 'frames': [{'seq': seq, 'pcm': base64.b64encode(data).decode('ascii')} for seq, data in frames]}

    def stop_live(self, settings):
        if not isinstance(settings, dict) or set(settings) != {'token'}:
            raise RadioError('Invalid live stop request.', 'invalid_live_stop', 400)
        with self.lock:
            self._authenticate(settings['token'])
            self.stop_requested = True
            self.frames.clear()
            return {'stopping': bool(self.active)}

    def _run(self, process, record):
        state, error = 'STOPPED', None
        pending = bytearray()
        last_data = time.monotonic()
        next_check = 0
        try:
            fd = process.stdout.fileno()
            while True:
                now = time.monotonic()
                with self.lock:
                    if self.closed or self.stop_requested:
                        break
                    if now >= min(self.deadline, self.hard_deadline):
                        state = 'EXPIRED'
                        break
                if now >= next_check:
                    self.validate_selection(record['selection'])
                    next_check = now + 1
                if now - last_data > 4:
                    raise OSError('Capture stalled')
                if not select.select([fd], [], [], .2)[0]:
                    continue
                data = os.read(fd, CHUNK)
                if not data:
                    raise OSError('Capture ended')
                last_data = time.monotonic()
                pending.extend(data)
                while len(pending) >= CHUNK:
                    with self.lock:
                        if self.stop_requested or self.closed:
                            break
                        self.seq += 1
                        self.frames.append((self.seq, bytes(pending[:CHUNK])))
                    del pending[:CHUNK]
        except (OSError, ValueError, RadioError):
            state, error = 'FAILED', 'Capture ended, stalled or USB endpoint changed. Inspect the interface again.'
        finally:
            try:
                process.kill()
                process.wait(timeout=2)
            except (OSError, subprocess.SubprocessError):
                pass
            with self.lock:
                record.update(state=state, finished_at_utc=now_utc())
                if error:
                    record['error'] = error
                self.frames.clear()
                if self.stop_requested or self.closed:
                    record["state"] = "STOPPED"
                if close_exited_pipes(process):
                    self.active, self.last, self.process = None, record, None
                else:
                    self.stop_requested = True
                    record.update(state="FAILED", error="Receiver cleanup incomplete; shut down and retry cleanup.")

    def close(self):
        with self.lock:
            self.closed = self.stop_requested = True
        return super().close()
