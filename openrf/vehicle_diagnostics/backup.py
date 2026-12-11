"""Inspect Android v1 backups and merge only unverified basic garage profiles."""
import base64
import binascii
import hashlib
import io
import json
import re
import stat
import zipfile
import zlib

from ..request_errors import RequestValidationError
from ..storage import now_iso
from .garage import LIMIT, _text

MAX_ZIP = 4 * 1024 * 1024
MAX_MANIFEST = 1024 * 1024
FOLDERS = {'snapshots', 'recordings', 'guided_sessions', 'assistant_sessions',
           'repair_logs', 'repair_library', 'torque_specs', 'electrical_cases'}


def init(db):
    # Keep tombstones even after deleting a garage entry, to avoid reimporting it.
    db.execute('CREATE TABLE IF NOT EXISTS vehicle_backup_imports (source_key TEXT PRIMARY KEY)')


def _unique(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError('Duplicate JSON key')
        obj[k] = v
    return obj


def _inspect(encoded):
    if not isinstance(encoded, str) or len(encoded) > ((MAX_ZIP + 2) // 3) * 4:
        raise RequestValidationError('Backup exceeds the 4 MiB compressed limit.')
    try:
        raw = base64.b64decode(encoded, validate=True)
        if not raw or len(raw) > MAX_ZIP:
            raise ValueError('Backup size')
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            if not 1 <= len(entries) <= 5000:
                raise ValueError('Entry count')
            seen = set()
            total = 0
            for entry in entries:
                name = entry.filename
                parts = name.split('/')
                mode = stat.S_IFMT(entry.external_attr >> 16)
                if (entry.orig_filename != name or name.casefold() in seen or entry.is_dir()
                        or mode not in (0, stat.S_IFREG) or entry.flag_bits & 1
                        or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                        or not (name == 'manifest.json' or (len(parts) == 2 and parts[0] in FOLDERS
                            and re.fullmatch(r'[A-Za-z0-9_-]{1,100}\.(json|csv|pdf|jpg|png|webp)', parts[1])))
                        or entry.file_size > 25 * 1024 * 1024):
                    raise ValueError('Invalid entry')
                seen.add(name.casefold())
                total += entry.file_size
            if total > 100 * 1024 * 1024 or archive.getinfo('manifest.json').file_size > MAX_MANIFEST:
                raise ValueError('Expanded size')
            with archive.open('manifest.json') as stream:
                payload = stream.read(MAX_MANIFEST + 1)
            if len(payload) > MAX_MANIFEST:
                raise ValueError('Manifest size')
            manifest = json.loads(payload.decode('utf-8'), object_pairs_hook=_unique)
        if (not isinstance(manifest, dict) or manifest.get('format') != 'openautodiag-backup'
                or type(manifest.get('version')) is not int or manifest['version'] != 1
                or not isinstance(manifest.get('vehicles'), list) or len(manifest['vehicles']) > LIMIT
                or not isinstance(manifest.get('scans'), list)):
            raise ValueError('Manifest format')
        profiles = []
        keys = set()
        for v in manifest['vehicles']:
            if not isinstance(v, dict) or not isinstance(v.get('id'), str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', v['id']):
                raise ValueError('Vehicle ID')
            key = hashlib.sha256(('openautodiag-v1:' + v['id']).encode()).hexdigest()
            if key in keys:
                raise ValueError('Duplicate vehicle ID')
            keys.add(key)
            year = v.get('year')
            if type(year) is not int or not 1886 <= year <= 2100:
                raise ValueError('Vehicle year')
            make, model = _text(v.get('make'), 60, True), _text(v.get('model'), 60, True)
            name = f'{year} {make} {model}'[:80]
            # Deliberately exclude VIN, notes, engine, mileage, scans and attachments.
            profiles.append((key, dict(name=name, year=year, make=make, model=model)))
        return hashlib.sha256(raw).hexdigest(), profiles, len(manifest['scans']), len(entries)-1
    except (ValueError, KeyError, TypeError, binascii.Error, zipfile.BadZipFile, RuntimeError, OSError, EOFError, RecursionError, zlib.error) as exc:
        raise RequestValidationError('Invalid or unsupported OpenAutoDiag v1 backup; no data imported.') from exc


def operate(repo, body):
    if not isinstance(body, dict) or body.get('confirm') is not True:
        raise RequestValidationError('Confirm local backup operation.')
    action = body.get('action')
    expected = {'action', 'confirm', 'backup'}
    if action == 'import':
        expected.add('sha256')
    if action not in ('preview', 'import') or set(body) != expected:
        raise RequestValidationError('Invalid backup operation.')
    digest, profiles, scans, attachments = _inspect(body['backup'])
    if action == 'import' and body['sha256'] != digest:
        raise RequestValidationError('Backup changed; inspect again before importing.')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        existing = {key for key, _ in profiles if db.execute(
            'SELECT 1 FROM vehicle_backup_imports WHERE source_key=?', (key,)).fetchone()}
        new = [(key, profile) for key, profile in profiles if key not in existing]
        remaining = LIMIT - db.execute('SELECT count(*) FROM vehicle_garage').fetchone()[0]
        if action == 'import':
            if db.execute('SELECT count(*) FROM vehicle_backup_imports').fetchone()[0] + len(new) > 4096:
                raise RequestValidationError('Backup import history limit reached.')
            if len(new) > remaining:
                raise RequestValidationError('Not enough garage slots; nothing imported.')
            for key, p in new:
                db.execute('INSERT INTO vehicle_garage(name,year,make,model,notes,updated_at_utc) VALUES(?,?,?,?,?,?)',
                           (p['name'], p['year'], p['make'], p['model'], '', now_iso()))
                db.execute('INSERT INTO vehicle_backup_imports(source_key) VALUES(?)', (key,))
        return dict(kind='OPENRF_OPENAUTODIAG_BACKUP', schema_version=1, sha256=digest,
                    historical=True, vehicle_identity_verified=False, action=action,
                    profiles=[dict(p, already_imported=k in existing) for k,p in profiles],
                    new_profiles=len(new), available_slots=remaining, ignored_scans=scans,
                    ignored_entries=attachments, imported=len(new) if action == 'import' else 0)
