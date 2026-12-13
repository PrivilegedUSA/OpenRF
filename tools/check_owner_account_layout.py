#!/usr/bin/env python3
"""Isolated real account HTML and shell styles; no authenticated browser navigation."""
import argparse
import http.client
from pathlib import Path
import re
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from openrf.browser_sessions import BrowserSessions  # noqa: E402
from openrf.browser_password import provision  # noqa: E402
from openrf.server import create_server  # noqa: E402
from openrf.storage import Repository  # noqa: E402
from email.message import Message  # noqa: E402


def main():
    from playwright.sync_api import sync_playwright, expect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    static = ROOT / 'openrf/static'
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        server = create_server(Repository(root / 'data.sqlite3'), port=0)
        server.browser_password_file = root / 'runtime' / 'owner.json'
        server.browser_password = provision(server.browser_password_file, 'synthetic-owner-fixture-162')
        server.browser_sessions = BrowserSessions(server.server_port)
        cookie = server.browser_sessions.issue(Message()).split(';')[0]
        worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
        def get(path):
            conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
            try:
                conn.request('GET', path, headers={'Cookie':cookie})
                result = conn.getresponse(); assert result.status == 200
                return result.read().decode()
            finally:
                conn.close()
        try:
            html, account = get('/'), get('/account')
        finally:
            server.shutdown(); worker.join(5); server.server_close()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', html, flags=re.S | re.I)
    css = '\n'.join((static / n).read_text() for n in ('app.css','surveillance.css','appearance-colors.css'))
    html = html.replace('</head>', '<style>'+css+'</style></head>', 1)
    account = re.sub(r'<script\b[^>]*>.*?</script>', '', account, flags=re.S | re.I)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chromium)
        try:
            for width,height,touch in ((1280,800,True),(1920,1080,False),(390,700,True)):
                for theme in ('classic','daylight','contrast','night-vision'):
                    page = browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                    page.route('**/*', lambda r:r.abort())
                    page.set_content(html)
                    page.evaluate('t => {document.documentElement.dataset.openrfTheme=t;document.querySelector(".sidebar-settings-btn").classList.add("active");}', theme)
                    menu=page.locator('.header-account-menu')
                    expect(menu.locator('summary')).to_be_visible()
                    assert menu.locator('summary').bounding_box()['width'] >= 44
                    menu.locator('summary').click()
                    expect(menu.locator('a[href="/account"]')).to_be_visible()
                    expect(menu.locator('button',has_text='Sign out')).to_be_visible()
                    expect(menu.locator('button',has_text='Lock device')).to_be_visible()
                    bounds=menu.locator('.header-account-panel').bounding_box()
                    assert bounds['x'] >= 0 and bounds['x']+bounds['width'] <= width+1, bounds
                    assert page.evaluate('getComputedStyle(document.querySelector(".sidebar-settings-btn"),"::before").display === "none"')
                    assert page.evaluate('document.querySelector(".sidebar-bottom").firstElementChild.matches(".sidebar-settings-btn")')
                    if width >= 1280:
                        assert page.evaluate("""() => {
                          const nav = document.querySelector('.sidebar .nav');
                          const settings = document.querySelector('.sidebar-settings-btn');
                          const status = document.querySelector('.sidebar-bottom .status-chip');
                          const before = settings.getBoundingClientRect().top;
                          nav.scrollTop = nav.scrollHeight;
                          const after = settings.getBoundingClientRect().top;
                          return before === after && settings.getBoundingClientRect().bottom <= status.getBoundingClientRect().top &&
                            (nav.scrollHeight <= nav.clientHeight || nav.scrollTop > 0);
                        }""")
                    assert page.locator('.sidebar .header-account-menu').count() == 0
                    page.close(); print(f'PASS {width}x{height} {theme} account header', flush=True)
                page=browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                page.route('**/*', lambda r:r.abort()); page.set_content(account)
                page.get_by_text('Set or change PIN',exact=True).click()
                expect(page.locator('input[name=new][inputmode=numeric]')).to_be_visible()
                assert page.locator('input[name=new][inputmode=numeric]').get_attribute('minlength') == '4'
                assert page.locator('input[name=new][inputmode=numeric]').get_attribute('maxlength') == '10'
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.close(); print(f'PASS {width}x{height} account settings',flush=True)
        finally:
            browser.close()


if __name__ == '__main__':
    main()
