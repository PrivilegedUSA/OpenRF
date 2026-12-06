"""Explicit, cached Kiwix OPDS metadata refresh. Never downloads archive content."""
from __future__ import annotations
from .request_errors import RequestValidationError
import json
from pathlib import PurePosixPath
import re
import threading
import time
from urllib.parse import urlsplit, unquote
from urllib.request import Request, build_opener, HTTPRedirectHandler
import xml.etree.ElementTree as ET
from .survival_library import utc

SOURCE = 'https://opds.library.kiwix.org/catalog/v2/entries?count=-1'
MAX_BYTES = 32 * 1024 * 1024
MAX_ENTRIES = 30000
ATOM = '{http://www.w3.org/2005/Atom}'

def local(tag):
    return tag.rsplit('}', 1)[-1]

def field(node, name, limit=1000):
    for child in node:
        if local(child.tag) == name:
            return ' '.join(''.join(child.itertext()).split())[:limit]
    return ''

def acquisition(link):
    """Accept only official HTTPS Kiwix archive or Metalink descriptors."""
    try:
        u = urlsplit(link)
        host = u.hostname or ''
        if (u.scheme != 'https' or u.username or u.password or u.port not in (None,443)
                or not (host == 'download.kiwix.org' or host.endswith('.download.kiwix.org'))
                or not u.path.startswith('/zim/') or u.query or u.fragment):
            return None
        filename = unquote(PurePosixPath(u.path).name)
        if filename.endswith('.meta4'):
            filename = filename[:-6]
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,249}\.zim', filename):
            return None
        return filename
    except ValueError:
        return None

def is_english(item):
    return any(code.split("-", 1)[0] in ("en", "eng") for code in item.get("languages", []))

def parse_feed(raw):
    if not raw or len(raw) > MAX_BYTES or b'\x00' in raw or re.search(br'<!\s*(DOCTYPE|ENTITY)', raw, re.I):
        raise ValueError('Unsupported or oversized catalog XML')
    root = ET.fromstring(raw)
    if root.tag != ATOM+'feed':
        raise ValueError('Expected a Kiwix Atom feed')
    entries = root.findall(ATOM+'entry')
    if not entries or len(entries) > MAX_ENTRIES:
        raise ValueError('Empty or oversized catalog; previous cache retained')
    # An unlimited request must not silently replace the cache with a partial page.
    for child in root:
        if local(child.tag) == 'totalResults' and (child.text or '').strip().isdigit():
            if int(child.text) > len(entries):
                raise ValueError('Incomplete catalog response')
        if child.tag == ATOM+'link' and child.get('rel') == 'next':
            raise ValueError('Incomplete catalog response')
    items = {}
    for entry in entries:
        ident = field(entry,'id',200)
        title = field(entry,'title',300)
        if not ident or not title:
            continue
        for link in entry.findall(ATOM+'link'):
            if 'opds-spec.org/acquisition' not in link.get('rel',''):
                continue
            url = link.get('href','')
            filename = acquisition(url)
            if not filename:
                continue
            try:
                size = int(link.get('length',''))
                if not 0 < size < 2**63: size = None
            except ValueError:
                size = None
            tags = field(entry,'tags',1000).split(';')
            category = next((t.split(':',1)[1] for t in tags if t.startswith('_category:')), '')
            if not category:
                category = field(entry,'category',120)
            if not category:
                cat = entry.find(ATOM+'category')
                category = cat.get('term','')[:120] if cat is not None else ''
            langs = sorted(set(re.findall(r'[a-z]{2,3}(?:-[a-z0-9]+)*', field(entry,'language',200).lower())))
            items[ident] = dict(id=ident,title=title,summary=field(entry,'summary',2000),
                name=field(entry,'name',300), category=category or 'other', languages=langs,
                updated=field(entry,'updated',60), author=field(entry,'author',250),
                publisher=field(entry,'publisher',250), rights=field(entry,'rights',500),
                tags=tags, size_bytes=size, filename=filename, acquisition_url=url)
            break
    if not items:
        raise ValueError('No recognized Kiwix archives; previous cache retained')
    return sorted(items.values(), key=lambda x:(x['title'].casefold(), x['filename']))

class CatalogRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urlsplit(newurl)
        if u.scheme != 'https' or u.netloc not in ('opds.library.kiwix.org','library.kiwix.org'):
            raise ValueError('Unexpected Kiwix catalog redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch_feed():
    deadline = time.monotonic()+90
    chunks = []
    size = 0
    req = Request(SOURCE, headers={'User-Agent':'OpenRF/0.2.289 Survival Library','Accept':'application/atom+xml'})
    with build_opener(CatalogRedirect()).open(req, timeout=15) as response:
        while True:
            if time.monotonic()>deadline:
                raise TimeoutError('Catalog refresh timed out')
            chunk = response.read(65536)
            if not chunk: break
            size += len(chunk)
            if size > MAX_BYTES: raise ValueError('Catalog response exceeds 32 MiB')
            chunks.append(chunk)
    return b''.join(chunks)

class Catalog:
    def __init__(self, library, fetch=fetch_feed):
        self.library = library
        self.fetch = fetch
        self.lock = threading.Lock()
        self.running = False
        self.error = None
        self.thread = None
        self.closed = False
        self.stop = threading.Event()
        with library.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS catalog_cache (id INTEGER PRIMARY KEY CHECK(id=1), refreshed TEXT NOT NULL, payload TEXT NOT NULL)')

    def start(self):
        with self.lock:
            if self.closed:
                raise RequestValidationError('Catalog is shutting down')
            if not self.running and not (self.thread and self.thread.is_alive()):
                self.running = True
                self.error = None
                try:
                    self.thread = threading.Thread(target=self._refresh, daemon=True, name='kiwix-catalog')
                    self.thread.start()
                except Exception:
                    self.running = False
                    self.thread = None
                    self.error = 'Catalog worker could not start; previous cache retained'
                    raise OSError(self.error) from None
        return {'state':'refreshing'}

    def close(self, timeout=2):
        with self.lock:
            self.closed = True
            self.stop.set()
            thread = self.thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=timeout)
        return thread is None or not thread.is_alive()

    def _refresh(self):
        try:
            raw = self.fetch()
            if self.stop.is_set():
                raise ValueError('Catalog refresh stopped; previous cache retained')
            items = [item for item in parse_feed(raw) if is_english(item)]
            if not items:
                raise ValueError('No English archives in catalog; previous cache retained')
            with self.library.connect() as db:
                if self.stop.is_set():
                    raise ValueError('Catalog refresh stopped; previous cache retained')
                db.execute('INSERT OR REPLACE INTO catalog_cache VALUES (1,?,?)',(utc(),json.dumps(items,ensure_ascii=False)))
                if self.stop.is_set():
                    raise ValueError('Catalog refresh stopped; previous cache retained')
        except Exception as exc:
            with self.lock:
                self.error = f'{type(exc).__name__}: {str(exc)[:400]}'
        finally:
            with self.lock:
                self.running = False

    def browse(self, q='', language='', category='', max_bytes=None, offset=0):
        if any(len(s)>120 for s in (q,language,category)) or not 0<=offset<=MAX_ENTRIES or (max_bytes is not None and not 0<max_bytes<2**63):
            raise RequestValidationError('Invalid catalog filter or page')
        with self.lock:
            running, error = self.running, self.error
        with self.library.connect() as db:
            row = db.execute('SELECT * FROM catalog_cache WHERE id=1').fetchone()
        items = [item for item in json.loads(row['payload']) if is_english(item)] if row else []
        languages = sorted({lang for item in items for lang in item['languages']})
        categories = sorted({item['category'] for item in items}, key=str.casefold)
        tokens = q.casefold().split()
        def matches(item):
            hay = ' '.join([item['title'],item['summary'],item['name'],item['filename'],item['category'],*item['tags']]).casefold()
            return (all(t in hay for t in tokens) and (not language or language in item['languages'])
                and (not category or category==item['category'])
                and (max_bytes is None or item['size_bytes'] is not None and item['size_bytes']<=max_bytes))
        filtered = [item for item in items if matches(item)]
        page = filtered[offset:offset+50]
        # Filename and byte count are hints only, not cryptographic validation.
        if page:
            with self.library.lock:
                resources = self.library.resources()
            indexed = {}
            for r in resources:
                if r['format']=='zim': indexed.setdefault(PurePosixPath(r['relative_path']).name, []).append(r)
            for item in page:
                candidates = indexed.get(item['filename'],[])
                # Only suggest a newer edition when a dated filename family matches.
                dated = re.fullmatch(r'(.+)_([0-9]{4}-[0-9]{2})\.zim', item['filename'])
                item['possible_older_editions'] = []
                if dated:
                    for filename, records in indexed.items():
                        old = re.fullmatch(r'(.+)_([0-9]{4}-[0-9]{2})\.zim',filename)
                        if old and old[1]==dated[1] and old[2]<dated[2] and any(r['availability']=='present' for r in records):
                            item['possible_older_editions'].append(filename)
                    item['possible_older_editions'] = sorted(item['possible_older_editions'],reverse=True)[:10]
                item['local_state'] = 'matching_filename_and_size' if any(r['availability']=='present' and item['size_bytes']==r['size_bytes'] for r in candidates) else 'indexed_unverified' if candidates else 'not_indexed'
        return dict(state='refreshing' if running else 'error' if error else 'cached' if row else 'empty', error=error,
            refreshed=row['refreshed'] if row else None, total=len(items), matches=len(filtered), offset=offset,
            has_more=offset+50<len(filtered), languages=languages,categories=categories,resources=page)
