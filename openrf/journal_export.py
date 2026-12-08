"""Explicit local journal archive and bounded historical map projection."""
import io
import json
import zipfile

from . import field_journal as journal
from .request_errors import RequestValidationError
from .storage import now_iso

MAP_LIMIT = 500
EXPORT_LIMIT = 200
FILTERS = {'q', 'category', 'sort', 'tag', 'located', 'media', 'linked'}
OPTIONS = {'include_location', 'include_media', 'include_links'}


def map_points(repo):
    with repo._lock, repo._connect() as db:
        rows = db.execute('SELECT id,title,category,location FROM field_journal WHERE location IS NOT NULL ORDER BY id DESC LIMIT ?', (MAP_LIMIT+1,)).fetchall()
    return {'points': [{**dict(r), 'location': json.loads(r['location'])} for r in rows[:MAP_LIMIT]],
            'truncated': len(rows) > MAP_LIMIT, 'limit': MAP_LIMIT}


def get_entry(repo, ident):
    with repo._lock, repo._connect() as db:
        row = db.execute('SELECT * FROM field_journal WHERE id=?', (journal.positive(ident, 'entry ID'),)).fetchone()
    return journal.entry(row) if row is not None else None


def export(repo, body):
    if set(body) != OPTIONS | {'filters'} or any(type(body[k]) is not bool for k in OPTIONS):
        raise RequestValidationError('Explicit export inclusion choices are required')
    filters = body['filters']
    if not isinstance(filters, dict) or set(filters) - FILTERS or any(not isinstance(v, str) for v in filters.values()):
        raise RequestValidationError('Invalid journal export filters')
    where, args = journal._filters(query=filters.get('q', ''), **{k:v for k,v in filters.items() if k != 'q'})
    output = io.BytesIO()
    entries = []
    # A single consistent read transaction. Fixed numeric archive paths, no user filenames.
    with repo._lock, repo._connect() as db, zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
        journal._filter_functions(db)
        db.execute('BEGIN')
        rows = db.execute('SELECT * FROM field_journal' + where + ' ORDER BY ' + journal.SORT_ORDERS[filters.get('sort','newest')] + ' LIMIT ?', (*args, EXPORT_LIMIT+1)).fetchall()
        if len(rows) > EXPORT_LIMIT:
            raise RequestValidationError('Export matches more than 200 entries. Narrow your filters first.')
        for row in rows:
            record = journal.entry(row)
            ident = record['id']
            if not body['include_location']:
                record.pop('location', None)
            if body['include_links']:
                links = []
                for linked in db.execute('SELECT kind,source_id,snapshot,attached_at_utc FROM field_journal_links WHERE entry_id=? ORDER BY id', (ident,)):
                    link = dict(linked)
                    link['snapshot'] = json.loads(link['snapshot'])
                    if not body['include_location']:
                        for key in ('latitude','longitude','accuracy_m','location_source','fix_age_seconds'):
                            link['snapshot'].pop(key, None)
                    links.append(link)
                record['links'] = links
            if body['include_media']:
                record['attachments'] = []
                for media in db.execute('SELECT * FROM field_journal_media WHERE entry_id=? ORDER BY id', (ident,)):
                    path = f"media/{ident}/{media['id']}.{journal.MEDIA_TYPES[media['mime']]}"
                    archive.writestr(path, media['data'])
                    record['attachments'].append({k:media[k] for k in ('id','name','mime','size','created_at_utc')} | {'path':path})
            entries.append(record)
        archive.writestr('journal.json', json.dumps({'format':'openrf-field-journal','format_version':1,
            'exported_at_utc':now_iso(), 'options':{k:body[k] for k in sorted(OPTIONS)}, 'entries':entries}, ensure_ascii=False, allow_nan=False, indent=2).encode('utf-8'))
    return output.getvalue()
