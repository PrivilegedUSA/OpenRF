"""Local article search and reading list for the explicitly selected ZIM.

Search is delegated to Kiwix's local /search API. Archive markup is never
inserted into the OpenRF document. Saved locations contain no server port.
"""
from __future__ import annotations
from .request_errors import RequestValidationError
from html.parser import HTMLParser
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit, unquote, quote, urlencode
from .survival_library import utc


def book_name(relative):
    name = unicodedata.normalize('NFKD', Path(relative).stem.lower())
    return ''.join(c for c in name if not unicodedata.combining(c)).replace(' ', '_').replace('+', 'plus')


def article_path(value, archive, origin=None):
    """Accept only links to this book, never a remote URL or a service endpoint."""
    if not isinstance(value, str) or not value or len(value) > 4096 or re.search(r'[\x00-\x20\x7f\\]', value):
        raise RequestValidationError('Invalid article location')
    if value.startswith('//'):
        raise RequestValidationError('External article location')
    try:
        p = urlsplit(value)
        if p.netloc or p.scheme:
            if not origin or f'{p.scheme}://{p.netloc}' != origin:
                raise RequestValidationError('External article location')
        if p.query:
            raise RequestValidationError('Article queries are not supported')
        if p.path == '/viewer' and p.fragment:
            raw = '/content/' + p.fragment.lstrip('/')
        else:
            raw = p.path
        decoded = unquote(raw, errors='strict')
    except (UnicodeError, ValueError) as exc:
        raise RequestValidationError('Invalid article location') from exc
    if decoded == '/' and not p.fragment:
        return '/'
    if re.search(r'[\x00-\x1f\x7f\\]', decoded) or any(x in ('.', '..') for x in decoded.split('/')):
        raise RequestValidationError('Invalid article location')
    book = book_name(archive)
    for prefix in ('/content/'+book+'/', '/'+book+'/'):
        if decoded.startswith(prefix) and decoded[len(prefix):]:
            # Preserve original escaping and scheme (older Kiwix uses /BOOK/...).
            # Canonical re-encoding prevents malformed/ambiguous percent escapes.
            return quote(decoded, safe='/!$&\'()*+,-.:;=@_~')
    raise RequestValidationError('Article must belong to the selected archive')


class SearchHTML(HTMLParser):
    def __init__(self, archive, origin):
        super().__init__(convert_charrefs=True)
        self.archive, self.origin = archive, origin
        self.results, self.seen = [], set()
        self.anchor = None
    def handle_starttag(self, tag, attrs):
        if tag != 'a':
            return
        self.anchor = None
        try:
            path = article_path(dict(attrs).get('href'), self.archive, self.origin)
            if path != '/':
                self.anchor = (path, [])
        except ValueError:
            pass
    def handle_data(self, data):
        if self.anchor:
            self.anchor[1].append(data)
    def handle_endtag(self, tag):
        if tag == 'a' and self.anchor:
            path, parts = self.anchor
            self.anchor = None
            title = ' '.join(''.join(parts).split())[:400]
            if title and path not in self.seen and len(self.results) < 25:
                self.seen.add(path)
                self.results.append({'path': path, 'title': title})


def search_location(archive, query, offset=0):
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 200 or any(ord(c)<32 for c in query):
        raise RequestValidationError('Enter a search of 1–200 characters')
    if type(offset) is not int or not 0 <= offset <= 10000:
        raise RequestValidationError('Invalid search offset')
    # `content` is the documented legacy single-book parameter, supported by
    # older Linux packages as well as current Kiwix. Search uses local data only.
    return '/search?' + urlencode({'content':book_name(archive), 'pattern':query.strip(), 'start':offset, 'pageLength':25})


class ReadingList:
    def __init__(self, library):
        self.library = library
        with library.connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS reading_locations (
                root TEXT NOT NULL, fingerprint TEXT NOT NULL, archive TEXT NOT NULL,
                path TEXT NOT NULL, title TEXT NOT NULL, bookmarked INTEGER NOT NULL DEFAULT 0,
                last_open TEXT, PRIMARY KEY(root,fingerprint,archive,path));''')
    def tracking(self, db):
        row = db.execute("SELECT value FROM settings WHERE key='reading_history_enabled'").fetchone()
        return row is None or row['value'] == '1'
    def list(self):
        with self.library.connect() as db:
            rows = db.execute('SELECT * FROM reading_locations WHERE bookmarked=1 ORDER BY title COLLATE NOCASE LIMIT 500').fetchall()
            history = db.execute('SELECT * FROM reading_locations WHERE last_open IS NOT NULL ORDER BY last_open DESC LIMIT 100').fetchall()
            return {'bookmarks':[dict(r) for r in rows], 'history':[dict(r) for r in history], 'history_enabled':self.tracking(db)}
    def put(self, root, fingerprint, archive, path, title, *, bookmark=False, opened=False):
        with self.library.connect() as db:
            if opened and not self.tracking(db):
                opened = False
            if not bookmark and not opened:
                return
            if bookmark and db.execute('SELECT COUNT(*) FROM reading_locations WHERE bookmarked=1').fetchone()[0] >= 500:
                exists = db.execute('SELECT bookmarked FROM reading_locations WHERE root=? AND fingerprint=? AND archive=? AND path=?',(root,fingerprint,archive,path)).fetchone()
                if not exists or not exists[0]:
                    raise RequestValidationError('Bookmark limit reached (500); remove an existing bookmark first')
            db.execute('''INSERT INTO reading_locations VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(root,fingerprint,archive,path) DO UPDATE SET title=excluded.title,
                bookmarked=MAX(bookmarked,excluded.bookmarked),last_open=COALESCE(excluded.last_open,last_open)''',
                (root,fingerprint,archive,path,title,int(bookmark),utc() if opened else None))
            db.execute('''UPDATE reading_locations SET last_open=NULL WHERE last_open IS NOT NULL AND rowid NOT IN
                (SELECT rowid FROM reading_locations WHERE last_open IS NOT NULL ORDER BY last_open DESC LIMIT 100)''')
            db.execute('DELETE FROM reading_locations WHERE bookmarked=0 AND last_open IS NULL')
    def remove(self, root, fingerprint, archive, path):
        with self.library.connect() as db:
            db.execute('UPDATE reading_locations SET bookmarked=0 WHERE root=? AND fingerprint=? AND archive=? AND path=?',(root,fingerprint,archive,path))
            db.execute('DELETE FROM reading_locations WHERE bookmarked=0 AND last_open IS NULL')
    def settings(self, *, enabled=None, clear=False):
        with self.library.connect() as db:
            if enabled is not None:
                db.execute('INSERT OR REPLACE INTO settings VALUES (?,?)',('reading_history_enabled','1' if enabled else '0'))
            if clear:
                db.execute('UPDATE reading_locations SET last_open=NULL')
                db.execute('DELETE FROM reading_locations WHERE bookmarked=0')
        return self.list()
