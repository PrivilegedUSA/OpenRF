"""Bounded, explicitly authorized translation using an operator-installed Argos CLI."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import threading

from .request_errors import RequestValidationError

LANGUAGES = ('en', 'es', 'fr', 'de', 'it', 'pt', 'uk', 'ru', 'ar', 'zh', 'ja', 'ko')
MAX_TEXT = 2000
MAX_OUTPUT = 24000
TIMEOUT = 60
_LOCK = threading.Lock()


def _configuration():
    binary = Path(os.environ.get('OPENRF_ARGOS_CLI', ''))
    if binary.is_absolute() and binary.is_file() and os.access(binary, os.X_OK):
        return binary.resolve()
    return None


def status():
    return {'state': 'busy' if _LOCK.locked() else ('configured' if _configuration() else 'unavailable'),
            'engine': 'Argos Translate', 'languages': list(LANGUAGES), 'max_chars': MAX_TEXT,
            'timeout_seconds': TIMEOUT, 'models_verified': False}


def validate(body):
    if (not isinstance(body, dict) or set(body) != {'consent', 'source', 'target', 'text'}
            or body['consent'] is not True):
        raise RequestValidationError('Explicit translation consent is required')
    source, target, text = body['source'], body['target'], body['text']
    if source not in LANGUAGES or target not in LANGUAGES or source == target:
        raise RequestValidationError('Select two different supported language codes')
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
        raise RequestValidationError('Enter 1–2000 characters')
    if any(ord(c) < 32 and c not in '\n\r\t' for c in text) or any(0xD800 <= ord(c) <= 0xDFFF for c in text):
        raise RequestValidationError('Invalid text characters')
    return source, target, text


def translate(body):
    source, target, text = validate(body)
    binary = _configuration()
    if binary is None:
        return 503, {'error': 'Configure a trusted local Argos executable and installed language models first'}
    if not _LOCK.acquire(blocking=False):
        return 409, {'error': 'A local translation is already running'}
    try:
        # Force local provider and disable sentence-splitter model acquisition in supported Argos versions.
        # The separately installed executable is trusted code, not a network sandbox.
        env = dict(os.environ, ARGOS_MODEL_PROVIDER='OPENNMT', ARGOS_CHUNK_TYPE='NONE',
                   ARGOS_DEVICE_TYPE='cpu', ARGOS_INTER_THREADS='1', ARGOS_INTRA_THREADS='2',
                   OMP_NUM_THREADS='2', PYTHONIOENCODING='utf-8')
        for key in ('OPENAI_API_KEY', 'LIBRETRANSLATE_API_KEY'):
            env.pop(key, None)
        with tempfile.TemporaryDirectory(prefix='openrf-translation-') as directory:
            with tempfile.TemporaryFile(dir=directory) as output:
                result = subprocess.run([str(binary), '--from-lang', source, '--to-lang', target],
                                        input=text.encode('utf-8'), stdout=output, stderr=subprocess.DEVNULL,
                                        cwd=directory, env=env, timeout=TIMEOUT, check=False)
                if result.returncode != 0:
                    return 502, {'error': 'Local translation failed; check installed language direction and engine'}
                output.seek(0)
                raw = output.read(MAX_OUTPUT + 1)
                if len(raw) > MAX_OUTPUT:
                    return 502, {'error': 'Local translation exceeded output limit'}
                translated = raw.decode('utf-8').strip()
                if not translated:
                    return 502, {'error': 'Local engine returned no text'}
        return 200, {'text': translated, 'source': source, 'target': target,
                     'engine': 'Argos Translate', 'review_required': True}
    except subprocess.TimeoutExpired:
        return 504, {'error': 'Local translation timed out'}
    except (OSError, UnicodeError):
        return 502, {'error': 'Local engine or private temporary storage unavailable'}
    finally:
        _LOCK.release()
