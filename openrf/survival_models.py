"""Explicit, bounded model management through a trusted loopback Ollama daemon."""
from __future__ import annotations
from .request_errors import RequestValidationError
import json
import os
import threading
import time
from http.client import HTTPConnection, HTTPException
from . import survival_ai as ai

# Published approximate decimal download sizes; tags may change. RAM is a planning
# threshold, not a benchmark or guarantee, especially with an 8K context window.
PRESETS = (
    ('qwen2.5:0.5b', 398_000_000, 4, 'Minimal; limited answer quality'),
    ('qwen2.5:1.5b', 986_000_000, 8, 'Small portable starting point'),
    ('qwen2.5:7b', 4_700_000_000, 16, 'Larger; prefer desktop or high-memory Pi'),
)
NAMES = {row[0] for row in PRESETS}
MAX_LINE = 65536
MAX_DURATION = 24 * 3600
GUARD = threading.Lock()
JOB = {'state': 'idle'}


def memory():
    try:
        total = os.sysconf('SC_PHYS_PAGES') * os.sysconf('SC_PAGE_SIZE')
        return total if total > 0 else None
    except (OSError, ValueError, AttributeError):
        return None


def snapshot():
    with GUARD:
        return dict(JOB)


def update(**values):
    with GUARD:
        JOB.update(values)


def status():
    ram = memory()
    try:
        models = ai.models()
        ready = True
    except (OSError, HTTPException):
        models, ready = [], False
    installed = {m['name'] for m in models}
    return {'ready': ready, 'busy': ai.LOCK.locked(), 'memory_bytes': ram,
            'models': models, 'job': snapshot(), 'storage_verified': False,
            'presets': [{'name': name, 'estimated_bytes': size, 'planning_ram_gib': threshold,
                         'note': note, 'installed': name in installed,
                         'memory_fit': 'unknown' if ram is None else ('planning_fit' if ram >= threshold * 1024**3 else 'below_planning_threshold')}
                        for name, size, threshold, note in PRESETS]}


def request(body, *, pull):
    if (not isinstance(body, dict) or set(body) != {'confirm', 'model'} or body['confirm'] is not True
            or not isinstance(body['model'], str) or not ai.MODEL.fullmatch(body['model'])):
        raise RequestValidationError('Explicit model confirmation required')
    name = body['model']
    if pull and name not in NAMES:
        raise RequestValidationError('Select a supported local model preset')
    return name


def _connection():
    return HTTPConnection('127.0.0.1', 11434, timeout=90)


def _pull(name):
    conn = None
    try:
        conn = _connection()
        conn.request('POST', '/api/pull', body=json.dumps({'model': name, 'stream': True}),
                     headers={'Content-Type': 'application/json'})
        reply = conn.getresponse()
        if reply.status != 200:
            raise OSError('Pull rejected')
        start = time.monotonic()
        while True:
            if time.monotonic() - start > MAX_DURATION:
                raise OSError('Pull exceeded monitoring window')
            line = reply.readline(MAX_LINE + 1)
            if not line or len(line) > MAX_LINE:
                raise OSError('Incomplete or oversized pull stream')
            message = json.loads(line)
            if not isinstance(message, dict) or 'error' in message:
                raise OSError('Pull failed')
            phase = message.get('status')
            if not isinstance(phase, str):
                raise OSError('Invalid pull status')
            total, completed = message.get('total'), message.get('completed')
            # Ollama reports bytes for individual blobs, not an entire model.
            valid = type(total) is int and type(completed) is int and 0 <= completed <= total and 0 < total <= 10**13
            update(phase=phase[:120], blob_total=total if valid else None,
                   blob_completed=completed if valid else None)
            if phase == 'success':
                if name not in {m['name'] for m in ai.models()}:
                    raise OSError('Model absent from local inventory after pull')
                update(state='complete', phase='Installed model confirmed', blob_total=None, blob_completed=None)
                return
    except (OSError, ValueError, HTTPException):
        update(state='failed', phase='Pull not confirmed. Check Ollama, internet and model-store disk space; retry explicitly.', blob_total=None, blob_completed=None)
    finally:
        if conn is not None:
            conn.close()
        ai.LOCK.release()


def start(body):
    name = request(body, pull=True)
    if not ai.LOCK.acquire(blocking=False):
        raise RequestValidationError('Another local reference or model operation is running')
    try:
        if name in {m['name'] for m in ai.models()}:
            raise RequestValidationError('Model is already installed')
        with GUARD:
            JOB.clear()
            JOB.update(state='running', model=name, phase='Contacting local Ollama', blob_total=None, blob_completed=None)
        thread = threading.Thread(target=_pull, args=(name,), daemon=True, name='openrf-model-pull')
        thread.start()
    except BaseException:
        update(state='failed', phase='Pull not started; refresh model inventory')
        ai.LOCK.release()
        raise
    return snapshot()


def remove(body):
    name = request(body, pull=False)
    if not ai.LOCK.acquire(blocking=False):
        raise RequestValidationError('Another local reference or model operation is running')
    conn = None
    try:
        if name not in {m['name'] for m in ai.models()}:
            raise RequestValidationError('Select an installed local model')
        conn = _connection()
        conn.request('DELETE', '/api/delete', body=json.dumps({'model': name}),
                     headers={'Content-Type': 'application/json'})
        reply = conn.getresponse()
        if reply.status != 200:
            raise OSError('Removal rejected')
        if name in {m['name'] for m in ai.models()}:
            raise OSError('Removal not confirmed')
        return {'state': 'removed', 'model': name}
    finally:
        if conn is not None:
            conn.close()
        ai.LOCK.release()
