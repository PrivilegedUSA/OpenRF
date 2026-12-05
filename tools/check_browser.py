#!/usr/bin/env python3
"""Chromium smoke test against disposable authenticated loopback OpenRF."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def smoke(browser, base, password, *, touch=False):
    from playwright.sync_api import expect

    context = browser.new_context(viewport={'width': 1280, 'height': 800},
                                  has_touch=touch, http_credentials={'username': 'openrf', 'password': password},
                                  service_workers='allow')
    # Avoid Playwright 1.57's unsafe navigator.serviceWorker getter in opaque
    # frames. Install our own registration guard before creating any page.
    context.add_init_script(path=ROOT / 'tools/browser_service_worker_guard.js')
    workers = []
    context.on('serviceworker', lambda worker: workers.append(worker.url))
    errors, failures, blocked = [], [], []
    try:
        # Real same-origin reads only; no external browser traffic or mutations.
        def route_request(route):
            request = route.request
            target = urlsplit(request.url)
            if f'{target.scheme}://{target.netloc}' != base:
                route.abort()
            elif request.method not in ('GET', 'HEAD'):
                blocked.append(request.method + ' ' + target.path)
                route.abort()
            else:
                route.continue_()
        context.route('**/*', route_request)
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        # Detect failed same-origin assets separately from intentional network blocks.
        page.on('requestfailed', lambda request: failures.append('Failed asset: ' + urlsplit(request.url).path)
                if request.url.startswith(base + '/static/') and request.failure != 'net::ERR_ABORTED' else None)

        def response_received(response):
            target = urlsplit(response.url)
            if f'{target.scheme}://{target.netloc}' == base and response.status >= 400:
                if response.status != 401 or target.path not in ('/', '/index.html'):
                    failures.append(f'{response.status} {target.path}')
        page.on('response', response_received)
        page.set_default_timeout(15000)
        response = page.goto(base + '/', wait_until='load')
        assert response and response.status == 200, 'Authenticated shell did not load'
        assert "script-src 'self'" in response.headers['content-security-policy']
        assert response.headers['x-frame-options'] == 'DENY'
        expect(page.locator('#page-overview')).to_be_visible()
        expect(page.locator('#browser-preview')).to_have_attribute('sandbox', 'allow-scripts allow-forms')
        # Verify the replacement guard really rejects registrations on the
        # authenticated shell. No application code or CSP is modified.
        guard = page.evaluate('''async () => {
            try {
                await navigator.serviceWorker.register('/static/openrf-smoke-guard-probe.js');
                return 'unexpected success';
            } catch (error) {
                return `${error.name}: ${error.message}`;
            }
        }''')
        assert guard == 'SecurityError: OpenRF smoke test blocks service worker registration', guard
        expect(page.locator('#metric-observations')).to_have_text('0')
        assert page.evaluate('innerWidth === 1280 && innerHeight === 800')
        expect(page.locator('#page-crumb')).to_have_text('OVERVIEW')
        page.wait_for_function("sessionStorage.getItem('openrf.selected-page.v1') === 'overview'")

        def press(locator):
            if touch:
                locator.tap()
            else:
                locator.click()

        def choose(name):
            nav = page.locator(f'.nav-btn[data-page="{name}"]')
            menu = page.locator('#menu-toggle')
            if page.locator('#main-sidebar').evaluate('el => el.inert'):
                press(menu)
            press(nav)
            expect(page.locator(f'#page-{name}')).to_be_visible()
            expect(page.locator('.page.active')).to_have_count(1)
            expect(nav).to_have_class(re.compile(r'\bactive\b'))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), f'Horizontal document overflow: {name}'

        choose('hardware')
        press(page.locator('#hardware-tab-system'))
        expect(page.locator('#hardware-panel-system')).to_be_visible()
        expect(page.locator('#hardware-tab-system')).to_have_attribute('aria-selected', 'true')
        page.reload(wait_until='load')
        expect(page.locator('#page-hardware')).to_be_visible()
        expect(page.locator('#hardware-panel-system')).to_be_visible()
        expect(page.locator('#hardware-tab-system')).to_have_attribute('aria-selected', 'true')
        for name, tab, panel in (
            ('emergency', 'emergency-tab-plans', 'emergency-tab-panel-plans'),
            ('hamradio', 'ham-tab-channels', 'ham-panel-channels'),
            ('weather', 'weather-tab-history', 'weather-panel-history'),
            ('surveillance', 'surveillance-tab-recordings', 'surveillance-panel-recordings'),
        ):
            choose(name)
            press(page.locator('#' + tab))
            expect(page.locator('#' + panel)).to_be_visible()
        choose('settings')
        press(page.locator('#app-features-refresh'))
        expect(page.locator('#app-features-results [role=listitem]').first).to_be_visible()
        choose('field-toolkit')
        choose('discoveries')
        choose('overview')
        page.wait_for_timeout(750)
        assert not errors, f'Uncaught browser exceptions: {errors}'
        assert not failures, f'Local HTTP failures: {failures}'
        assert not blocked, f'Unexpected mutation requests: {blocked}'
        assert not workers and not context.service_workers, f'Unexpected service workers: {workers}'
        assert page.evaluate('navigator.serviceWorker.getRegistrations().then(items => items.length)') == 0
        # DevTools evaluation is not a CSP test by itself. Insert a script
        # element and require the actual document policy to block execution.
        page.evaluate('''() => {
            window.__openrfTestInlineExecuted = false;
            window.__openrfTestCspBlocked = false;
            document.addEventListener('securitypolicyviolation', event => {
                if (event.blockedURI === 'inline' && event.effectiveDirective.startsWith('script-src'))
                    window.__openrfTestCspBlocked = true;
            });
            const node = document.createElement('script');
            node.textContent = 'window.__openrfTestInlineExecuted = true';
            document.head.append(node);
            node.remove();
        }''')
        page.wait_for_function('window.__openrfTestCspBlocked === true')
        assert page.evaluate('window.__openrfTestInlineExecuted === false'), 'CSP permitted inline script'
        print(f'PASS: authenticated Chromium 1280x800 ({"touch" if touch else "fine pointer"}); navigation, reload, tabs, module status and local assets', flush=True)
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium', help='Use installed Chromium instead of Playwright-managed Chromium')
    parser.add_argument('--http-only', action='store_true', help='Run only the HTTP contract checks; not a browser pass')
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright
    # Keep the browser installation discoverable after isolating application HOME.
    if not args.chromium:
        os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(
            Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / 'ms-playwright'))
    with tempfile.TemporaryDirectory(prefix='openrf-browser-') as directory:
        root = Path(directory)
        # Resolve application home in the disposable tree before importing it.
        os.environ.update(HOME=str(root), XDG_DATA_HOME=str(root / 'data'),
                          XDG_CONFIG_HOME=str(root / 'config'), XDG_CACHE_HOME=str(root / 'cache'),
                          OPENRF_DISABLED_FEATURES='', OPENRF_DISABLE_NATIVE_KIWIX='1')
        sys.path.insert(0, str(ROOT))
        from openrf.server import create_server
        from openrf.storage import Repository
        server = create_server(Repository(root / 'db' / 'openrf.sqlite3'), port=0)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base = f'http://127.0.0.1:{server.server_port}'
        try:
            with sync_playwright() as playwright:
                # Use Playwright's HTTP client for an independent preflight.
                # It does not establish rendered-browser or CSP enforcement success.
                client = playwright.request.new_context()
                try:
                    for path, status in (('/api/health', 200), ('/', 401), ('/api/observations', 401)):
                        result = client.get(base + path, timeout=10000)
                        assert result.status == status, f'Anonymous {path}: {result.status}'
                    headers = {'Authorization': 'Bearer ' + server.admin_token}
                    for path, extra in (('/api/observations', {'Origin': 'https://invalid.example'}),
                                        ('/', {'Sec-Fetch-Dest': 'iframe'})):
                        result = client.get(base + path, headers={**headers, **extra}, timeout=10000)
                        assert result.status == 403, f'Forbidden {path}: {result.status}'
                    result = client.get(base + '/', headers=headers, timeout=10000)
                    assert result.status == 200
                    assert "script-src 'self'" in result.headers['content-security-policy']
                    assert result.headers['x-frame-options'] == 'DENY'
                    result = client.get(base + '/api/observations', headers=headers, timeout=10000)
                    assert result.status == 200 and result.json()['observations'] == []
                    print('PASS: HTTP authentication, cross-origin/frame rejection and shell headers', flush=True)
                finally:
                    client.dispose()
                if args.http_only:
                    print('HTTP-only mode: rendered browser tests NOT RUN', flush=True)
                else:
                    browser = playwright.chromium.launch(executable_path=args.chromium)
                    try:
                        smoke(browser, base, server.admin_token)
                        smoke(browser, base, server.admin_token, touch=True)
                    finally:
                        browser.close()
        finally:
            server.shutdown()
            worker.join(timeout=10)
            assert not worker.is_alive(), 'HTTP server did not stop'
            assert server.server_close() is not False, 'Server cleanup incomplete'


if __name__ == '__main__':
    main()
