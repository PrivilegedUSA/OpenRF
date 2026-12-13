"""Explicit, bounded local transcription via an operator-installed whisper.cpp CLI."""
from __future__ import annotations

import base64
import binascii
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import wave

from .request_errors import RequestValidationError

RATE = 16000
MAX_SECONDS = 12
MAX_PCM = RATE * MAX_SECONDS * 2
MAX_TEXT = 16384
TIMEOUT = 90
_LOCK = threading.Lock()


def _configuration():
    binary = Path(os.environ.get('OPENRF_WHISPER_CLI', ''))
    model = Path(os.environ.get('OPENRF_WHISPER_MODEL', ''))
    if (not binary.is_absolute() or not model.is_absolute() or
            not binary.is_file() or not os.access(binary, os.X_OK) or
            not model.is_file() or not os.access(model, os.R_OK)):
        return None
    # These paths are set by the local administrator, never by HTTP input.
    return binary.resolve(), model.resolve()


def status():
    return {'state': 'busy' if _LOCK.locked() else ('configured' if _configuration() else 'unavailable'),
            'engine': 'whisper.cpp', 'language': 'en', 'max_seconds': MAX_SECONDS,
            'timeout_seconds': TIMEOUT}


def decode_pcm(body):
    if not isinstance(body, dict) or set(body) != {'consent', 'pcm16_base64'} or body['consent'] is not True:
        raise RequestValidationError('Explicit transcription consent and PCM audio are required')
    encoded = body['pcm16_base64']
    if not isinstance(encoded, str) or len(encoded) > ((MAX_PCM + 2) // 3) * 4:
        raise RequestValidationError('Invalid or oversized audio')
    try:
        pcm = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise RequestValidationError('Invalid audio encoding') from None
    if len(pcm) < RATE // 2 or len(pcm) > MAX_PCM or len(pcm) % 2:
        raise RequestValidationError('Audio must contain 0.25–12 seconds of 16 kHz mono PCM16')
    if not any(pcm):
        raise RequestValidationError('Audio contains no signal')
    return pcm


def transcribe(body):
    pcm = decode_pcm(body)
    config = _configuration()
    if config is None:
        return 503, {'error': 'Configure a trusted local whisper.cpp executable and model first'}
    if not _LOCK.acquire(blocking=False):
        return 409, {'error': 'A local transcription is already running'}
    try:
        binary, model = config
        with tempfile.TemporaryDirectory(prefix='openrf-speech-') as directory:
            root = Path(directory)
            audio, output = root / 'audio.wav', root / 'result'
            with wave.open(str(audio), 'wb') as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(RATE)
                wav.writeframes(pcm)
            # No shell, user-controlled arguments, network client, or automatic model download.
            # A separately installed executable is trusted code, not a sandboxed plugin.
            args = [str(binary), '-m', str(model), '-f', str(audio), '-l', 'en',
                    '-t', '2', '-ng', '-nt', '-otxt', '-of', str(output)]
            try:
                result = subprocess.run(args, cwd=root, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        timeout=TIMEOUT, check=False)
                if result.returncode != 0:
                    return 502, {'error': 'Local speech engine failed'}
                path = output.with_suffix('.txt')
                with path.open('rb') as stream:
                    raw = stream.read(MAX_TEXT + 1)
                if len(raw) > MAX_TEXT:
                    return 502, {'error': 'Local transcription exceeded the output limit'}
                text = raw.decode('utf-8').strip()
            except subprocess.TimeoutExpired:
                return 504, {'error': 'Local transcription timed out'}
            except (OSError, UnicodeError):
                return 502, {'error': 'Local speech engine or output unavailable'}
        return 200, {'text': text, 'engine': 'whisper.cpp', 'language': 'en',
                     'duration_seconds': len(pcm) / (RATE * 2), 'review_required': True}
    except OSError:
        return 503, {'error': 'Private temporary speech storage unavailable'}
    finally:
        _LOCK.release()
