"""Text-first guest ZIM browsing through an authenticated, bounded local reader.

No reverse proxy: only validated search/article calls, regenerated HTML, no
archive scripts, remote URLs, images, or arbitrary Kiwix endpoints.
"""
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import threading
from urllib.parse import urlencode, urljoin, urlsplit, parse_qs

from . import survival_documents as documents
from .survival_kiwix import KiwixReader
from .survival_reading import article_path


def guest_link(index, **params):
    return f'/zim/{index}' + ('?' + urlencode(params) if params else '')


def page(title, body):
    return ('<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>' + escape(title) + '</title><style>body{font:17px system-ui;'
            'margin:24px auto;padding:0 16px;max-width:760px;overflow-wrap:anywhere}'
            'li{margin:12px 0}input{font:inherit;max-width:70%}button{font:inherit}'
            'article{white-space:pre-wrap;line-height:1.5}</style>' + body + '</html>').encode()


class ArticleLinks(HTMLParser):
    """Collect only validated same-book links; never emit original markup."""
    def __init__(self, archive, origin, location):
        super().__init__(convert_charrefs=True)
        self.archive, self.origin, self.location = archive, origin, location
        self.links, self.seen = [], set()
        self.anchor = None
        self.hidden = None
    def handle_starttag(self, tag, attrs):
        if self.hidden:
            return
        if tag in ('script','style','head','template','noscript','iframe','object','svg'):
            self.hidden = tag
            self.anchor = None
            return
        if tag != 'a':
            return
        self.anchor = None
        href = dict(attrs).get('href')
        if not href or href.startswith('#'):
            return
        try:
            path = article_path(urljoin(self.origin + self.location, href), self.archive, self.origin)
            if path not in ('/', self.location):
                self.anchor = (path, [])
        except ValueError:
            pass
    def handle_data(self, data):
        if self.anchor and not self.hidden:
            self.anchor[1].append(data)
    def handle_endtag(self, tag):
        if self.hidden:
            if tag == self.hidden:
                self.hidden = None
            return
        if tag == 'a' and self.anchor:
            path, parts = self.anchor
            self.anchor = None
            title = ' '.join(''.join(parts).split())[:400]
            if title and path not in self.seen and len(self.links) < 100:
                self.seen.add(path)
                self.links.append((path, title))


class GuestZim:
    def __init__(self, session):
        self.session = session
        self.lock = threading.Lock()
        self.reader = None
    def close(self):
        with self.lock:
            if self.reader:
                if self.reader.close() is False:
                    return False
                self.reader = None
            return True
    def validate(self, f):
        from .survival_sharing import file_identity
        if not self.session.valid():
            raise ValueError('Sharing ended')
        with documents.indexed(self.session.library, f['file'], f['revision'], allow_zim=True) as (stream,row,_):
            if row['format'] != 'zim' or file_identity(stream) != f['fingerprint']:
                raise ValueError('Archive changed; ask host to restart sharing')
    def render(self, index, target):
        f = self.session.files[index]
        if f['format'] != 'zim':
            raise ValueError('Not a shared ZIM archive')
        if len(target) > 8192:
            raise ValueError('Request too long')
        query = parse_qs(urlsplit(target).query, keep_blank_values=True, max_num_fields=3)
        if set(query) - {'q','offset','article'} or any(len(v)!=1 for v in query.values()):
            raise ValueError('Invalid browser request')
        if 'article' in query and set(query) != {'article'} or 'offset' in query and 'q' not in query:
            raise ValueError('Invalid browser request')
        archive = f['file']
        title = Path(archive).name
        form = (f'<p><a href="/">Shared library</a> · <a href="/file/{index}">Save archive</a></p>'
                f'<h1>{escape(title)}</h1><form action="/zim/{index}" method="get">'
                f'<label>Search <input name="q" maxlength="200" required value="{escape(query.get("q",[""])[0],quote=True)}"></label> '
                '<button type="submit">Search</button></form><p>Offline text reader. Images, scripts and external links are not loaded.</p>')
        self.validate(f)
        if not query:
            return 200, page(title, form + '<p>Enter a keyword to find articles in this archive. Search requires a compatible Kiwix index on the host.</p>')
        # Validate article targets before starting a process.
        location = None
        if 'article' in query:
            location = article_path(query['article'][0], archive)
            if location == '/':
                raise ValueError('Select an article')
        if not self.lock.acquire(False):
            return 503, page(title, form + '<p>Another guest search is running. Try again shortly.</p>')
        try:
            self.validate(f)
            if self.reader is None:
                self.reader = KiwixReader(self.session.library)
            state = self.reader.status()
            if state['state'] != 'running' or state['archive'] != archive:
                state = self.reader.start(archive)
            root, fingerprint = self.reader.fingerprint(archive)
            if location:
                raw = self.reader.article_html(location, root, fingerprint)
                text = documents.html_text(raw)
                parser = ArticleLinks(archive, state['url'].rstrip('/'), location)
                parser.feed(raw.decode('utf-8','replace'));parser.close()
                links = ''.join(f'<li><a href="{escape(guest_link(index,article=p),quote=True)}">{escape(t)}</a></li>' for p,t in parser.links)
                body = '<article>' + escape(text[:250000]) + '</article>'
                if len(text)>250000:body += '<p>Article text truncated at 250,000 characters.</p>'
                if links:body += '<h2>Related article links</h2><ul>'+links+'</ul>'
            else:
                offset = int(query.get('offset',['0'])[0])
                result = self.reader.search(query['q'][0], offset)
                links = ''.join(f'<li><a href="{escape(guest_link(index,article=h["path"]),quote=True)}">{escape(h["title"])}</a></li>' for h in result['results'])
                body = '<h2>Search results</h2>' + ('<ul>'+links+'</ul>' if links else '<p>No article links found. The archive may lack a compatible search index.</p>')
                for label, next_offset in [('Previous results',offset-25),('Next results',offset+25)]:
                    if 0 <= next_offset <= 10000 and (next_offset<offset or result['has_more']):
                        body += f'<p><a href="{escape(guest_link(index,q=query["q"][0],offset=next_offset),quote=True)}">{label}</a></p>'
            self.validate(f)
            return 200, page(title, form+body)
        finally:
            self.lock.release()
