"""Journal endpoints, using the central authenticated loopback boundary."""
from urllib.parse import parse_qs, urlparse
from .. import field_journal
from ..request_errors import RequestValidationError
from ..router import Route


def get_entries(self, body):
    query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
    if set(query) - {'q', 'category', 'page'} or any(len(v) != 1 for v in query.values()):
        raise RequestValidationError('Invalid journal query')
    page = query.get('page', ['1'])[0]
    if not page.isascii() or not page.isdecimal() or len(page) > 3:
        raise RequestValidationError('Invalid journal page')
    return self._json(200, field_journal.list_entries(self.repo, query.get('q', [''])[0],
                      query.get('category', [''])[0], int(page)))


def post_entry(self, body):
    return self._json(201, {'entry': field_journal.create(self.repo, body)})


def post_update(self, body):
    status, result = field_journal.change(self.repo, body)
    return self._json(status, result)


def post_delete(self, body):
    status, result = field_journal.change(self.repo, body, delete=True)
    return self._json(status, result)


ROUTES = (
    Route('GET', '/api/journal/entries', get_entries),
    Route('POST', '/api/journal/entries', post_entry, requires_object=True),
    Route('POST', '/api/journal/entries/update', post_update, requires_object=True),
    Route('POST', '/api/journal/entries/delete', post_delete, requires_object=True),
)
