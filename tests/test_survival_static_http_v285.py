"""Exercise actual static HTTP routing, not a standalone JS fixture."""
from html.parser import HTMLParser
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit
from unittest import TestCase
from openrf.server import create_server
from openrf.storage import Repository

class Assets(HTMLParser):
    def __init__(self):
        super().__init__(); self.urls=[]
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=='script' and a.get('src','').startswith('/static/'):
            self.urls.append((a['src'],'javascript'))
        elif tag=='link' and a.get('rel')=='stylesheet' and a.get('href','').startswith('/static/'):
            self.urls.append((a['href'],'text/css'))

class StaticHTTPTests(TestCase):
    def test_main_ui_assets_served(self):
        with TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'test.sqlite3'),port=0, require_auth=False)
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            def get(url):
                conn=HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                try:
                    conn.request('GET',url); r=conn.getresponse()
                    return r.status,r.getheader('Content-Type',''),r.read()
                finally:conn.close()
            try:
                status,_,html=get('/');self.assertEqual(status,200)
                assets=Assets();assets.feed(html.decode())
                self.assertTrue(any(urlsplit(u).path=='/static/survival-tabs.js' for u,_ in assets.urls))
                self.assertGreater(len(assets.urls),40)
                for url,mime in assets.urls:
                    with self.subTest(url=url):
                        status,ctype,body=get(url)
                        self.assertEqual(status,200);self.assertIn(mime,ctype);self.assertTrue(body)
                self.assertEqual(get('/static/not-an-openrf-resource.js')[0],404)
            finally:
                server.shutdown();server.server_close();thread.join(3)
