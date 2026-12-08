"""Journal endpoints, using the central authenticated loopback boundary."""
from urllib.parse import parse_qs, urlparse
from .. import field_journal, journal_links, journal_export
from ..request_errors import RequestValidationError
from ..router import Route


def get_entries(self, body):
    query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
    if set(query) - {'q', 'category', 'page', 'sort', 'tag', 'located', 'media', 'linked'} or any(len(v) != 1 for v in query.values()):
        raise RequestValidationError('Invalid journal query')
    page = query.get('page', ['1'])[0]
    if not page.isascii() or not page.isdecimal() or len(page) > 3:
        raise RequestValidationError('Invalid journal page')
    return self._json(200, field_journal.list_entries(self.repo, query.get('q', [''])[0],
                      query.get('category', [''])[0], int(page),
                      sort=query.get('sort', ['newest'])[0], tag=query.get('tag', [''])[0],
                      **{k: query.get(k, [''])[0] for k in ('located','media','linked')}))


def post_entry(self, body):
    return self._json(201, {'entry': field_journal.create(self.repo, body, capture_key=self.server.journal_capture_key)})


def post_update(self, body):
    status, result = field_journal.change(self.repo, body, capture_key=self.server.journal_capture_key)
    return self._json(status, result)


def post_delete(self, body):
    status, result = field_journal.change(self.repo, body, delete=True)
    return self._json(status, result)


def _media_query(self, names):
    query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
    if set(query) != set(names) or any(len(v) != 1 or not v[0].isascii() or not v[0].isdecimal() or len(v[0]) > 16 for v in query.values()):
        raise RequestValidationError('Invalid attachment query')
    return [field_journal.positive(int(query[name][0]), name) for name in names]


def get_media(self, body):
    status, result = field_journal.media_list(self.repo, *_media_query(self, ('id',)))
    return self._json(status, result)


def get_media_content(self, body):
    result = field_journal.media_read(self.repo, *_media_query(self, ('id','attachment_id')))
    if result is None:
        return self._error(404, 'Journal attachment not found')
    mime, raw = result
    return self._send(200, raw, mime, extra_headers={'Content-Disposition': 'attachment; filename="journal-media.'+field_journal.MEDIA_TYPES[mime]+'"'})


def post_media(self, body):
    status, result = field_journal.media_add(self.repo, body)
    return self._json(status, result)


def post_media_remove(self, body):
    status, result = field_journal.media_remove(self.repo, body)
    return self._json(status, result)


def get_link_candidates(self, body):
    query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
    if 'kind' not in query or set(query) - {'kind','before'} or any(len(v) != 1 for v in query.values()):
        raise RequestValidationError('Invalid record query')
    before = query.get('before', [None])[0]
    if before is not None:
        if not before.isascii() or not before.isdecimal() or len(before) > 16:
            raise RequestValidationError('Invalid record cursor')
        before = int(before)
    return self._json(200, journal_links.candidates(self.repo, query['kind'][0], before))


def get_links(self, body):
    status, result = journal_links.list_links(self.repo, *_media_query(self, ('id',)))
    return self._json(status, result)


def post_link(self, body):
    status, result = journal_links.add(self.repo, body)
    return self._json(status, result)


def post_link_remove(self, body):
    status, result = journal_links.remove(self.repo, body)
    return self._json(status, result)


def get_map(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Invalid journal map query')
    return self._json(200, journal_export.map_points(self.repo))


def get_entry(self, body):
    result = journal_export.get_entry(self.repo, *_media_query(self, ('id',)))
    return self._json(200, {'entry':result}) if result is not None else self._error(404, 'Journal entry not found')


def post_export(self, body):
    raw = journal_export.export(self.repo, body)
    return self._send(200, raw, 'application/zip', extra_headers={'Content-Disposition':'attachment; filename="openrf-field-journal.zip"'})


ROUTES = (
    Route('GET', '/api/journal/map', get_map),
    Route('GET', '/api/journal/entry', get_entry),
    Route('POST', '/api/journal/export', post_export, requires_object=True),
    Route('GET', '/api/journal/links/candidates', get_link_candidates),
    Route('GET', '/api/journal/links', get_links),
    Route('POST', '/api/journal/links', post_link, requires_object=True),
    Route('POST', '/api/journal/links/remove', post_link_remove, requires_object=True),
    Route('GET', '/api/journal/entries', get_entries),
    Route('GET', '/api/journal/media', get_media),
    Route('GET', '/api/journal/media/content', get_media_content),
    Route('POST', '/api/journal/media', post_media, requires_object=True),
    Route('POST', '/api/journal/media/remove', post_media_remove, requires_object=True),
    Route('POST', '/api/journal/entries', post_entry, requires_object=True),
    Route('POST', '/api/journal/entries/update', post_update, requires_object=True),
    Route('POST', '/api/journal/entries/delete', post_delete, requires_object=True),
)
