"""OpenRF Survival Library: private metadata index; no network or media writes."""
from __future__ import annotations
from .request_errors import RequestValidationError
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import threading
import time
from datetime import datetime, timezone
from contextlib import contextmanager

FORMATS = {'.zim': 'zim', '.pdf': 'pdf', '.epub': 'epub', '.txt': 'text', '.html': 'html', '.htm': 'html', '.mp4':'video', '.webm':'video', '.m4v':'video', '.mp3':'audio', '.wav':'audio', '.ogg':'audio', '.oga':'audio', '.m4a':'audio', '.flac':'audio', '.opus':'audio',
           '.mbtiles': 'map', '.pmtiles': 'map', '.gpx': 'map', '.geojson': 'map',
           '.csv': 'file', '.zip': 'file', '.png': 'file', '.jpg': 'file', '.jpeg': 'file'}
DOWNLOAD_ONLY = frozenset(('map', 'file'))

def document_revision(root, identity, relative, size, mtime):
    return hashlib.sha256(json.dumps([root,identity,relative,size,mtime],ensure_ascii=True).encode()).hexdigest()

def utc():
    return datetime.now(timezone.utc).isoformat()

class Library:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        fd = os.open(self.db_path, os.O_RDWR | os.O_CREAT | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0), 0o600)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError('Library index must be a regular file')
            os.fchmod(fd, 0o600)
        finally:
            os.close(fd)
        with self.connect() as db:
            db.executescript('''
              CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS resources (
                root TEXT NOT NULL, relative_path TEXT NOT NULL, format TEXT NOT NULL,
                size_bytes INTEGER NOT NULL, mtime_ns INTEGER NOT NULL,
                availability TEXT NOT NULL, seen_at TEXT NOT NULL,
                PRIMARY KEY(root, relative_path));
              CREATE TABLE IF NOT EXISTS document_metadata (
                root TEXT NOT NULL, identity TEXT NOT NULL, relative_path TEXT NOT NULL,
                title TEXT NOT NULL, category TEXT NOT NULL, notes TEXT NOT NULL,
                PRIMARY KEY(root, identity, relative_path));
            ''')
    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.db_path)
        try:
            db.row_factory = sqlite3.Row
            with db:
                yield db
        finally:
            db.close()
    def set_root(self, path):
        if not isinstance(path, (str, Path)) or not str(path).strip() or len(str(path)) > 4096:
            raise RequestValidationError('Choose an existing absolute Linux directory')
        candidate = Path(path).expanduser()
        if not candidate.is_absolute():
            raise RequestValidationError('Choose an absolute Linux directory')
        root = candidate.resolve(strict=True)
        if not root.is_dir():
            raise RequestValidationError('Library storage must be an existing directory')
        if root == Path(root.anchor):
            raise RequestValidationError('Choose a dedicated library directory, not a whole drive')
        with self.lock, self.connect() as db:
            current = db.execute("SELECT value FROM settings WHERE key='identity'").fetchone()
            current_root = db.execute("SELECT value FROM settings WHERE key='root'").fetchone()
            identity = self.identity(root)
            if not current_root or current_root['value'] != str(root) or not current or current['value'] != identity:
                db.execute("UPDATE resources SET availability='unknown' WHERE root=?", (str(root),))
            db.execute('INSERT OR REPLACE INTO settings VALUES (?, ?)', ('root', str(root)))
            db.execute('INSERT OR REPLACE INTO settings VALUES (?, ?)', ('identity', identity))
        return self.status()
    def root(self):
        with self.connect() as db:
            row = db.execute("SELECT value FROM settings WHERE key='root'").fetchone()
        return Path(row['value']) if row else None
    @staticmethod
    def identity(root):
        st = root.stat()
        return f'{st.st_dev}:{st.st_ino}'
    def status(self):
        root = self.root()
        result = {'root': str(root) if root else None, 'storage': 'not_configured',
                  'free_bytes': None, 'total_bytes': None, 'kiwix_serve': shutil.which('kiwix-serve')}
        if root:
            try:
                if not root.is_dir() or root.resolve() != root:
                    raise OSError('Library directory unavailable')
                with self.connect() as db:
                    row = db.execute("SELECT value FROM settings WHERE key='identity'").fetchone()
                if row and self.identity(root) != row['value']:
                    result['storage'] = 'directory_changed'
                    return result
                usage = shutil.disk_usage(root)
                result.update(storage='available', free_bytes=usage.free, total_bytes=usage.total)
            except OSError:
                result['storage'] = 'unavailable'
        return result
    def scan(self):
        if not self.lock.acquire(blocking=False):
            raise RequestValidationError('Library is busy; try again after the current operation')
        try:
            return self._scan()
        finally:
            self.lock.release()
    def _scan(self):
        root = self.root()
        if root is None or self.status()['storage'] != 'available':
            return {'state': 'storage_unavailable', 'indexed': 0, 'errors': []}
        found = []
        errors = []
        def onerror(error):
            if len(errors) < 20:
                errors.append(str(error))
        deadline = time.monotonic() + 20
        visited = 0
        limited = False
        for folder, dirs, names in os.walk(root, followlinks=False, onerror=onerror):
            visited += len(dirs)
            if visited > 50000 or time.monotonic() > deadline:
                limited = True
                break
            dirs[:] = [d for d in dirs if not (Path(folder)/d).is_symlink()]
            for name in names:
                visited += 1
                if visited > 50000 or len(found) >= 10000 or time.monotonic() > deadline:
                    limited = True
                    break
                path = Path(folder)/name
                fmt = FORMATS.get(path.suffix.lower())
                if not fmt or path.is_symlink():
                    continue
                try:
                    if not path.is_file():
                        continue
                    stat = path.stat()
                    found.append((str(root), path.relative_to(root).as_posix(), fmt, stat.st_size, stat.st_mtime_ns, 'present', utc()))
                except OSError as exc:
                    if len(errors) < 20:
                        errors.append(str(exc))
            if limited:
                break
        if limited:
            errors.append('Scan limit reached; choose a smaller dedicated directory (10,000 resources / 50,000 entries / 20 seconds).')
        # Do not mark previously indexed files missing after an incomplete scan.
        if self.status()['storage'] != 'available':
            return {'state': 'storage_unavailable', 'indexed': 0, 'errors': errors}
        with self.connect() as db:
            if not errors:
                db.execute("UPDATE resources SET availability='missing' WHERE root=?", (str(root),))
            else:
                db.execute("UPDATE resources SET availability='unknown' WHERE root=?", (str(root),))
            db.executemany('INSERT OR REPLACE INTO resources VALUES (?, ?, ?, ?, ?, ?, ?)', found)
        return {'state': 'partial' if errors else 'complete', 'indexed': len(found), 'errors': errors}
    def resources(self, query='', *, limit=None, offset=0, category='', format_filter=''):
        root = self.root()
        if root is None:
            return []
        with self.connect() as db:
            identity = db.execute("SELECT value FROM settings WHERE key='identity'").fetchone()
            rows = db.execute("""SELECT r.*, COALESCE(m.title,'') AS title, COALESCE(m.category,'') AS category,
                COALESCE(m.notes,'') AS notes FROM resources r LEFT JOIN document_metadata m
                ON m.root=r.root AND m.relative_path=r.relative_path AND m.identity=(SELECT value FROM settings WHERE key='identity')
                WHERE r.root=? ORDER BY r.relative_path COLLATE NOCASE""", (str(root),)).fetchall()
        rows = [row for row in rows if (not category or row['category']==category)
                and (not format_filter or row['format']==format_filter)
                and query.casefold() in ' '.join(row[k] for k in ('relative_path','title','category','notes')).casefold()]
        if limit is not None:
            rows = rows[offset:offset+limit]
            offset, limit = 0, None
        available = self.status()['storage'] == 'available'
        result = []
        for row in rows:
            item = dict(row)
            item['revision'] = document_revision(item['root'],identity[0] if identity else '',item['relative_path'],item['size_bytes'],item['mtime_ns'])
            if not available:
                item['availability'] = 'storage_unavailable'
            elif item['availability'] == 'present':
                path = root / item['relative_path']
                try:
                    st = path.stat()
                    if path.resolve() != path or not path.is_file():
                        item['availability'] = 'unknown'
                    elif st.st_size != item['size_bytes'] or st.st_mtime_ns != item['mtime_ns']:
                        item['availability'] = 'changed_since_scan'
                except OSError:
                    item['availability'] = 'missing_or_unreadable'
            result.append(item)
        return result[offset:] if limit is None else result[offset:offset+limit]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db', required=True, help='SQLite state file outside source control')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('status'); sub.add_parser('scan')
    sub.add_parser('set-root').add_argument('path')
    sub.add_parser('list').add_argument('--query', default='')
    args = p.parse_args()
    library = Library(args.db)
    if args.command == 'set-root': result = library.set_root(args.path)
    elif args.command == 'scan': result = library.scan()
    elif args.command == 'list': result = library.resources(args.query)
    else: result = library.status()
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
