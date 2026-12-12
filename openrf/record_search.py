"""Opt-in, read-only search of a narrow set of local metadata; no persistent index."""
from .request_errors import RequestValidationError
from .field_journal import text

SCAN_LIMIT = 2000
RESULT_LIMIT = 24
# Constant queries deliberately exclude notes, identifiers, coordinates, credentials,
# attachments and all other stores. ID order uses the primary key, not a full sort.
DOMAINS = {
    'journal': ('field-journal', 'SELECT id, substr(title,1,120) AS title, category AS detail, created_at_utc AS stamp FROM field_journal ORDER BY id DESC LIMIT ?'),
    'investigations': ('sessions', 'SELECT id, substr(name,1,120) AS title, status AS detail, started_at AS stamp FROM sessions ORDER BY id DESC LIMIT ?'),
    'observations': ('discoveries', "SELECT id, substr(label,1,120) AS title, kind || ' · ' || source AS detail, observed_at AS stamp FROM observations ORDER BY id DESC LIMIT ?"),
}


def search(repo, body):
    if not isinstance(body, dict) or set(body) != {'query', 'scope'}:
        raise RequestValidationError('Expected query and scope')
    query = text(body['query'], 'Search query', 120, required=True)
    scope = body['scope']
    if not isinstance(scope, str) or scope not in (*DOMAINS, 'all'):
        raise RequestValidationError('Invalid search scope')
    words = query.casefold().split()
    if len(query) < 2 or len(words) > 12:
        raise RequestValidationError('Use 2–120 characters and at most 12 words')
    results, limited = [], []
    scopes = DOMAINS if scope == 'all' else (scope,)
    # No repository write lock or schema migration. Read a single snapshot.
    with repo._connect() as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA busy_timeout=1000')
        db.execute('BEGIN')
        for domain in scopes:
            page, sql = DOMAINS[domain]
            rows = db.execute(sql, (SCAN_LIMIT + 1,)).fetchall()
            if len(rows) > SCAN_LIMIT:
                limited.append(domain)
            for row in rows[:SCAN_LIMIT]:
                title, detail = row['title'], row['detail']
                combined = (title + ' ' + detail).casefold()
                if not all(word in combined for word in words):
                    continue
                results.append({'scope': domain, 'page': page, 'id': row['id'],
                                'title': title, 'detail': detail, 'timestamp': row['stamp']})
    results.sort(key=lambda item: (item['title'].casefold() == query.casefold(),
                                   query.casefold() in item['title'].casefold(),
                                   item['timestamp'], item['id']), reverse=True)
    return {'results': results[:RESULT_LIMIT], 'limited_scopes': limited,
            'more_matches': len(results) > RESULT_LIMIT, 'scan_limit': SCAN_LIMIT}
