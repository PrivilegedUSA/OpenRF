"""Opt-in, bounded PDF/EPUB text cache for local search; never fetches content."""
from __future__ import annotations
from .request_errors import RequestValidationError
import json
import os
import selectors
import shutil
import subprocess
import time
from . import survival_documents as documents
from .survival_library import document_revision

MAX_BYTES = 2 * 1024**2
MAX_PAGES = 100
MAX_CHAPTERS = 100
MAX_CACHE = 32 * 1024**2
MAX_FILES = 32
EXTRACT_TIMEOUT = 20
SCHEMA = '''CREATE TABLE IF NOT EXISTS reference_text_index (
    revision TEXT PRIMARY KEY, payload TEXT NOT NULL, bytes INTEGER NOT NULL,
    accessed INTEGER NOT NULL)'''


def pdf_sections(stream):
    command = shutil.which('pdftotext')
    if not command:
        raise RequestValidationError('PDF text extraction requires optional Poppler pdftotext (poppler-utils)')
    if os.fstat(stream.fileno()).st_size > 128 * 1024**2:
        raise RequestValidationError('PDF text extraction limit is 128 MiB per file')
    if stream.read(5) != b'%PDF-':
        raise RequestValidationError('File does not have a PDF header')
    stream.seek(0)
    fd = stream.fileno()
    args = [command, '-f', '1', '-l', str(MAX_PAGES), '-enc', 'UTF-8', f'/proc/self/fd/{fd}', '-']
    # Read only a validated open descriptor. Bound time and output, never shell or network.
    with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, pass_fds=(fd,)) as proc:
        raw = bytearray(); deadline = time.monotonic() + EXTRACT_TIMEOUT; clipped = False
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(proc.stdout, selectors.EVENT_READ)
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not sel.select(remaining):
                        raise RequestValidationError('PDF text extraction timed out')
                    chunk = os.read(proc.stdout.fileno(), min(65536, MAX_BYTES+1-len(raw)))
                    if not chunk: break
                    raw.extend(chunk)
                    if len(raw) > MAX_BYTES:
                        clipped = True; proc.kill(); break
            if not clipped and proc.wait(timeout=max(.01, deadline-time.monotonic())) != 0:
                raise RequestValidationError('PDF text extraction failed; file may be damaged or encrypted')
        except subprocess.TimeoutExpired as exc:
            raise RequestValidationError('PDF text extraction timed out') from exc
        finally:
            if proc.poll() is None: proc.kill()
            proc.wait()
    pages = bytes(raw[:MAX_BYTES]).decode('utf-8', errors='replace').split('\f')
    if pages and not pages[-1].strip(): pages.pop()
    sections = [{'page': i+1, 'text': text.strip()} for i,text in enumerate(pages[:MAX_PAGES]) if text.strip()]
    if not sections:
        raise RequestValidationError('No extractable PDF text found; scanned pages require OCR (not included)')
    return {'sections': sections, 'notice': 'PDF search covers up to the first 100 pages and 2 MiB of extracted text; no OCR.',
            'truncated': clipped or len(pages)>=MAX_PAGES}


def epub_sections(stream):
    sections = []; total = 0; deadline = time.monotonic()+EXTRACT_TIMEOUT
    first = documents.epub(stream, 0)
    count = first['chapters']; clipped = count > MAX_CHAPTERS
    for i in range(min(count, MAX_CHAPTERS)):
        if time.monotonic() > deadline:
            clipped = True; break
        text = (first if i == 0 else documents.epub(stream, i))['text']
        raw = text.encode('utf-8'); remaining = MAX_BYTES-total
        if len(raw)>remaining: clipped = True
        text = raw[:remaining].decode('utf-8',errors='ignore')
        if text.strip(): sections.append({'chapter': i, 'text': text})
        total += min(len(raw),remaining)
        if total>=MAX_BYTES:
            clipped = True; break
    if not sections: raise RequestValidationError('No extractable EPUB text found')
    return {'sections': sections, 'notice': 'EPUB search covers up to 100 chapters and 2 MiB of extracted text.', 'truncated': clipped}


def get(library, stream, row, identity, revision):
    if row['format'] not in ('pdf','epub'): raise RequestValidationError('Unsupported text index format')
    expected = document_revision(row['root'],identity,row['relative_path'],row['size_bytes'],row['mtime_ns'])
    if revision != expected: raise RequestValidationError('Document selection changed; rescan')
    with library.connect() as db:
        db.execute(SCHEMA)
        existing = db.execute('SELECT payload FROM reference_text_index WHERE revision=?',(revision,)).fetchone()
        if existing:
            db.execute('UPDATE reference_text_index SET accessed=? WHERE revision=?',(time.time_ns(),revision))
            return json.loads(existing['payload'])
    result = pdf_sections(stream) if row['format']=='pdf' else epub_sections(stream)
    st = os.fstat(stream.fileno())
    if (st.st_size,st.st_mtime_ns)!=(row['size_bytes'],row['mtime_ns']):
        raise RequestValidationError('File changed during text extraction; rescan')
    # Revalidate active storage and filename before retaining text.
    with library.lock, documents.indexed(library,row['relative_path'],revision) as (_, current, current_id):
        if current['root'] != row['root'] or current_id != identity:
            raise RequestValidationError('Storage changed during text extraction')
        payload = json.dumps(result,ensure_ascii=False); size = len(payload.encode('utf-8'))
        with library.connect() as db:
            db.execute('INSERT OR REPLACE INTO reference_text_index VALUES (?,?,?,?)',(revision,payload,size,time.time_ns()))
            while True:
                count, used = db.execute('SELECT COUNT(*),COALESCE(SUM(bytes),0) FROM reference_text_index').fetchone()
                if count <= MAX_FILES and used <= MAX_CACHE: break
                db.execute('DELETE FROM reference_text_index WHERE revision=(SELECT revision FROM reference_text_index ORDER BY accessed LIMIT 1)')
    return result


def clear(library):
    if library is None: raise RequestValidationError('Library unavailable')
    with library.connect() as db:
        db.execute(SCHEMA)
        db.execute('PRAGMA secure_delete=ON')
        count=db.execute('DELETE FROM reference_text_index').rowcount
    return {'cleared':count}
