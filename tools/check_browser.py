#!/usr/bin/env python3
"""Chromium smoke test against disposable authenticated loopback OpenRF."""
from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
import time
import zipfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def wait_for_condition(page, expression, *, arg=None, timeout=15000):
    """Poll via separate DevTools evaluations, never in-document string eval.

    Playwright wait_for_function may evaluate a string inside its polling
    callback after the initial DevTools CSP exemption has ended. Keep the
    application's strict CSP intact and do the polling in the test runner.
    """
    deadline = time.monotonic() + timeout / 1000
    while True:
        if page.evaluate(expression, arg):
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AssertionError(f'Browser condition timed out after {timeout} ms: {expression}')
        time.sleep(min(0.05, remaining))


def check_map_workspace(page, choose, press, tile_responses, *, fallback):
    """Exercise real DOM controls and require the intended renderer, not just a canvas."""
    from playwright.sync_api import expect

    def ready():
        expect(page.locator('#page-map')).to_be_visible()
        if fallback:
            expect(page.locator('#map .raster-surface')).to_be_visible()
            expect(page.locator('#map .raster-notice')).to_contain_text('WebGL')
            expect(page.locator('#offline-map-attribution')).to_contain_text('no basemap data')
        else:
            expect(page.locator('#map canvas.maplibregl-canvas')).to_be_visible()
            # Read the actual application's existing map handle. A loaded style
            # or blank canvas alone is not evidence of working offline tiles.
            wait_for_condition(page, """() => {
                const map = window.OpenRFMapReadOnly?.();
                const style = map?.getStyle();
                if (!style?.metadata?.['openrf:offline'] || !map.getSource('survey-data')) return false;
                const layers = style.layers.filter(layer => layer.source === 'openmaptiles' && layer.type !== 'background').map(layer => layer.id);
                return layers.length > 0 && map.queryRenderedFeatures(undefined, {layers}).length > 0;
            }""", timeout=45000)
            assert tile_responses, 'No successful local vector tile response observed'
            expect(page.locator('#offline-map-attribution')).to_contain_text('Amador / Calaveras')
        # At target resolution, essential map controls must fit on screen before
        # Playwright scrolls them into view. Do not require a specific drawer mode.
        for selector in ('#map', '#map-search-toggle', '#map-survey-toggle', '#map-add-observation',
                         '#map-tool-rail [data-map-tool="offline"]', '#map .openrf-recenter-button'):
            locator = page.locator(selector)
            expect(locator).to_be_visible()
            wait_for_condition(page, """selector => {
                const r = document.querySelector(selector)?.getBoundingClientRect();
                return r && r.width > 0 && r.height > 0 && r.left >= -1 && r.top >= -1 &&
                    r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1;
            }""", arg=selector)

    choose('map')
    ready()
    search = page.locator('#map-search-toggle')
    press(search)
    expect(search).to_have_attribute('aria-expanded', 'true')
    expect(page.locator('#map-destination-form')).to_be_visible()
    expect(page.locator('#map-destination-query')).to_be_visible()
    press(search)
    expect(page.locator('#map-destination-form')).to_be_hidden()

    layers = page.locator('#map-survey-toggle')
    wifi = page.locator('#map-survey-panel input[data-map-kind="WIFI"]')
    press(layers)
    expect(layers).to_have_attribute('aria-expanded', 'true')
    expect(wifi).to_be_checked()
    press(wifi)
    expect(wifi).not_to_be_checked()
    press(page.locator('#map-survey-close'))
    expect(page.locator('#map-survey-panel')).to_be_hidden()
    offline = page.locator('[data-map-tool="offline"]')
    press(offline)
    expect(offline).to_have_attribute('aria-expanded', 'true')
    expect(page.locator('#map-tool-title')).to_have_text('Offline maps')
    expect(page.locator('#offline-map-select')).to_be_visible()
    press(page.locator('#map-tool-close'))
    expect(page.locator('#map-tool-overlay')).to_be_hidden()
    press(page.locator('#map-add-observation'))
    expect(page.locator('#observation-dialog')).to_be_visible()
    press(page.locator('#observation-dialog header [data-close="observation-dialog"]'))
    expect(page.locator('#observation-dialog')).to_be_hidden()

    press(page.locator('#map-navigation-options > summary'))
    press(page.locator('#map-address-advanced > summary'))
    online = page.locator('#map-online-address')
    expect(online).to_be_checked()
    press(online)
    expect(online).not_to_be_checked()
    assert page.evaluate("localStorage.getItem('openrf-address-online')") == 'off'
    press(page.locator('#map-settings-close'))

    # Reload in the map workspace, preserving the operator's local layer
    # setting but never writing an observation, starting navigation or scanning.
    tile_responses.clear()
    page.reload(wait_until='load')
    ready()
    expect(page.locator('#page-crumb')).to_have_text('MAP')
    press(page.locator('#map-navigation-options > summary'))
    press(page.locator('#map-address-advanced > summary'))
    expect(online).not_to_be_checked()
    press(page.locator('#map-settings-close'))
    press(layers)
    expect(wifi).not_to_be_checked()
    press(wifi)
    expect(wifi).to_be_checked()
    press(page.locator('#map-survey-close'))
    choose('overview')
    expect(page.locator('#page-map')).to_be_hidden()
    choose('map')
    ready()
    choose('overview')
    print(f'PASS: map workspace ({"no-WebGL fallback" if fallback else "real offline vector features"}); controls, reload and local layer preference', flush=True)


def check_local_preferences(page, choose, press):
    """Blank browser tabs persist locally; their opaque frames cannot read admin DOM."""
    from playwright.sync_api import expect

    choose('browser')
    tabs = page.locator('#browser-tabs [role="tab"]')
    expect(tabs).to_have_count(1)
    press(page.locator('#browser-tab-add'))
    expect(tabs).to_have_count(2)
    expect(tabs.nth(1)).to_have_attribute('aria-selected', 'true')
    expect(page.locator('#browser-placeholder')).to_be_visible()
    page.reload(wait_until='load')
    expect(page.locator('#page-browser')).to_be_visible()
    expect(tabs).to_have_count(2)
    expect(tabs.nth(1)).to_have_attribute('aria-selected', 'true')
    expect(page.locator('#browser-placeholder')).to_be_visible()
    # The real preview iframe stays blank: no external website is requested.
    frame = page.locator('#browser-preview')
    expect(frame).to_have_attribute('src', 'about:blank')
    expect(frame).to_have_attribute('referrerpolicy', 'no-referrer')
    # Test browser enforcement, not just the sandbox attribute string.
    wait_for_condition(page, """() => {
        const frame = document.querySelector('#browser-preview');
        if (!frame?.contentWindow) return false;
        try { void frame.contentWindow.document; return false; }
        catch (error) { return error.name === 'SecurityError'; }
    }""")
    press(page.locator('#browser-tabs .browser-tab-close').nth(1))
    expect(tabs).to_have_count(1)
    choose('overview')
    print('PASS: blank browser tab preference survives refresh; opaque preview DOM access denied', flush=True)


def guard_fixture_request(route, base, expected_posts, blocked):
    """Block external traffic and unqueued mutations; consume each expected POST once."""
    request = route.request
    target = urlsplit(request.url)
    if f'{target.scheme}://{target.netloc}' != base:
        route.abort()
        return
    if request.method in ('GET', 'HEAD'):
        route.continue_()
        return
    if request.method == 'POST' and expected_posts and not target.query:
        path, body = expected_posts[0]
        if target.path == path:
            # Existing journal fixtures are path-scoped (including binary media).
            # Network fixtures additionally require exact JSON, including types.
            matches = body is None
            if not matches:
                try:
                    matches = (json.dumps(request.post_data_json, sort_keys=True)
                               == json.dumps(body, sort_keys=True))
                except (ValueError, TypeError):
                    matches = False
            if matches:
                expected_posts.pop(0)
                route.continue_()
                return
    blocked.append(request.method + ' ' + target.path)
    route.abort()


def check_responsive_navigation(page, choose, press, expect_post):
    """Exercise the actual sticky tab bar and responsive drawer with real content."""
    from playwright.sync_api import expect

    page.set_viewport_size({'width': 800, 'height': 600})
    menu = page.locator('#menu-toggle')
    sidebar = page.locator('#main-sidebar')
    expect(menu).to_be_visible()
    expect(menu).to_have_attribute('aria-expanded', 'false')
    wait_for_condition(page, "document.querySelector('#main-sidebar').inert")
    press(menu)
    expect(menu).to_have_attribute('aria-expanded', 'true')
    expect(page.locator('.nav-btn[data-page="overview"]')).to_be_focused()
    assert page.locator('.main').evaluate('el => el.inert'), 'Drawer did not isolate main content'
    page.keyboard.press('Escape')
    expect(menu).to_have_attribute('aria-expanded', 'false')
    expect(menu).to_be_focused()
    assert not page.locator('.main').evaluate('el => el.inert')
    choose('hardware')
    expect(menu).to_have_attribute('aria-expanded', 'false')
    assert sidebar.evaluate('el => el.inert')
    radios = page.locator('#hardware-tab-radios')
    system = page.locator('#hardware-tab-system')
    press(radios)
    expect(page.locator('#hardware-panel-radios')).to_be_visible()
    expect(page.locator('#network-inventory-status')).to_have_text('Not inspected yet.')
    press(page.locator('#network-inventory-refresh'))
    expect(page.locator('#network-inventory-status')).to_contain_text('connectivity not tested.', timeout=12000)
    expect(page.locator('#network-inventory-results')).to_contain_text('Configured DNS resolver addresses')
    press(page.locator('#network-inventory-clear'))
    expect(page.locator('#network-inventory-status')).to_contain_text('Report cleared')
    expect(page.locator('#network-inventory-results .field-network-row')).to_have_count(0)
    expect(page.locator('#network-inventory-save')).not_to_be_checked()
    page.locator('#network-inventory-save').check()
    expect_post('/api/network/inventory', {'save_history': True})
    press(page.locator('#network-inventory-refresh'))
    expect(page.locator('#network-inventory-status')).to_contain_text('Saved locally.', timeout=15000)
    expect(page.locator('#network-inventory-save')).not_to_be_checked()
    press(page.locator('#network-history-load'))
    expect(page.locator('#network-history-results')).to_contain_text('inventory')
    record = page.locator('#network-history-results .field-network-row > strong').first.inner_text()
    match = re.fullmatch(r'#(\d+) · inventory · .+', record)
    assert match, 'Expected disposable inventory record'
    expect_post('/api/network/history/remove', {'id': int(match[1]), 'confirmed': True})
    page.once('dialog', lambda dialog: dialog.accept())
    press(page.locator('#network-history-results button').first)
    expect(page.locator('#network-history-status')).to_contain_text('0/200 saved')
    expect(page.locator('#network-diagnostic-status')).to_have_text('Not tested yet.')
    press(page.locator('#network-diagnostic-run'))
    expect(page.locator('#network-diagnostic-status')).to_contain_text('Authorize')
    page.locator('#network-diagnostic-target').fill('127.0.0.1')
    page.locator('#network-diagnostic-consent').check()
    expect_post('/api/network/diagnostic', {'kind': 'ping', 'target': '127.0.0.1', 'authorized': True})
    press(page.locator('#network-diagnostic-run'))
    expect(page.locator('#network-diagnostic-status')).to_contain_text('Internet not verified.', timeout=15000)
    expect(page.locator('#network-diagnostic-results')).to_contain_text('127.0.0.1')
    expect(page.locator('#network-diagnostic-consent')).not_to_be_checked()
    press(page.locator('#network-diagnostic-clear'))
    expect(page.locator('#network-diagnostic-results .field-network-row')).to_have_count(0)
    # Require actual scrollable content rather than adding artificial spacers.
    wait_for_condition(page, 'document.documentElement.scrollHeight - innerHeight >= 240')
    page.evaluate('window.scrollTo(0, 240)')
    wait_for_condition(page, 'Math.abs(scrollY - 240) <= 2')
    page.reload(wait_until='load')
    expect(radios).to_have_attribute('aria-selected', 'true')
    expect(page.locator('#hardware-panel-radios')).to_be_visible()
    wait_for_condition(page, 'Math.abs(scrollY - 240) <= 2')
    expect(radios).to_have_attribute('tabindex', '0')
    expect(system).to_have_attribute('tabindex', '-1')
    # Real keyboard navigation from the active sticky tab; focus must not undo reset.
    radios.press('End')
    expect(system).to_be_focused()
    expect(system).to_have_attribute('aria-selected', 'true')
    expect(page.locator('#hardware-panel-radios')).to_be_hidden()
    wait_for_condition(page, 'scrollY <= 2')
    system.press('Home')
    expect(page.locator('#hardware-tab-dashboard')).to_be_focused()
    expect(page.locator('#hardware-panel-dashboard')).to_be_visible()
    wait_for_condition(page, 'scrollY <= 2')
    choose('overview')
    # A wide monitor should restore the permanent sidebar, not leave an inert drawer.
    page.set_viewport_size({'width': 1600, 'height': 900})
    expect(menu).to_be_hidden()
    wait_for_condition(page, "!document.querySelector('#main-sidebar').inert && !document.querySelector('.main').inert")
    choose('settings')
    expect(page.locator('#app-features-refresh')).to_be_visible()
    choose('overview')
    page.set_viewport_size({'width': 1280, 'height': 800})
    print('PASS: 800x600 drawer and keyboard navigation, real tab scroll restoration/reset, 1600x900 permanent sidebar', flush=True)


def check_feature_search(page, press):
    """Exercise the real local feature directory and workspace navigation."""
    from playwright.sync_api import expect
    trigger = page.locator('#feature-search-open')
    dialog = page.locator('#feature-search-dialog')
    query = page.locator('#feature-search-input')
    results = page.locator('#feature-search-results button')
    expect(trigger).to_be_enabled()
    press(trigger)
    expect(dialog).to_be_visible()
    expect(query).to_be_focused()
    query.fill('OBD-II')
    expect(results.first).to_contain_text('Vehicle Diagnostics')
    press(results.first)
    expect(dialog).to_be_hidden()
    expect(page.locator('#page-vehicle')).to_be_visible()
    expect(page.locator('.nav-btn[data-page="vehicle"]')).to_have_class(re.compile(r'\bactive\b'))
    press(trigger)
    expect(query).to_have_value('')
    query.fill('no-such-feature-999')
    expect(results).to_have_count(0)
    query.press('Escape')
    expect(dialog).to_be_hidden()
    expect(trigger).to_be_focused()
    trigger.press('Control+k')
    expect(query).to_be_focused()
    query.fill('Animal Tracking')
    query.press('ArrowDown')
    expect(results.first).to_be_focused()
    results.first.press('Enter')
    expect(page.locator('#page-animal-tracking')).to_be_visible()
    press(trigger)
    query.fill('Overview')
    query.press('Enter')
    expect(page.locator('#page-overview')).to_be_visible()
    expect(dialog).to_be_hidden()


def smoke(browser, base, password, *, touch=False, fallback=False):
    from playwright.sync_api import expect

    context = browser.new_context(viewport={'width': 1280, 'height': 800},
                                  has_touch=touch, http_credentials={'username': 'openrf', 'password': password},
                                  service_workers='allow')
    # Avoid Playwright 1.57's unsafe navigator.serviceWorker getter in opaque
    # frames. Install our own registration guard before creating any page.
    context.add_init_script(path=ROOT / 'tools/browser_service_worker_guard.js')
    # Seed only the disposable top-level app's map-source preference. No mock
    # map, location, tile response or production preference is injected.
    context.add_init_script(script=f'''(() => {{
        if (window.top === window && location.origin === {json.dumps(base)}) {{
            const key = 'openrf.map.vector-preference.v1';
            if (localStorage.getItem(key) === null) localStorage.setItem(key, 'offline');
        }}
    }})();''')
    workers = []
    context.on('serviceworker', lambda worker: workers.append(worker.url))
    errors, failures, blocked, tile_responses = [], [], [], []
    map_requests, console_diagnostics = [], []
    try:
        # Real same-origin reads; allow only individually queued fixture POSTs.
        expected_posts = []

        def expect_post(path, body=None):
            expected_posts.append((path, body))

        def route_request(route):
            guard_fixture_request(route, base, expected_posts, blocked)
        context.route('**/*', route_request)
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('console', lambda message: console_diagnostics.append(
            f'{message.type}: {message.text[:400]}')
            if message.type in ('warning', 'error') and len(console_diagnostics) < 30 else None)
        page.on('requestfailed', lambda request: map_requests.append(
            f'FAILED {urlsplit(request.url).path} ({request.failure})')
            if request.url.startswith(base + '/api/vector/') and len(map_requests) < 40 else None)
        # Detect failed same-origin assets separately from intentional network blocks.
        page.on('requestfailed', lambda request: failures.append('Failed asset: ' + urlsplit(request.url).path)
                if request.url.startswith(base + '/static/') and request.failure != 'net::ERR_ABORTED' else None)

        def response_received(response):
            target = urlsplit(response.url)
            if f'{target.scheme}://{target.netloc}' == base and target.path.startswith('/api/vector/') and len(map_requests) < 40:
                map_requests.append(f'{response.status} {target.path}' + ('?offline=1' if target.query == 'offline=1' else ''))
            if f'{target.scheme}://{target.netloc}' == base and response.status == 200 and target.path.startswith('/api/vector/tiles/'):
                tile_responses.append(target.path)
            if f'{target.scheme}://{target.netloc}' == base and response.status >= 400:
                if response.status != 401 or target.path not in ('/', '/index.html'):
                    failures.append(f'{response.status} {target.path}')
        context.on('response', response_received)
        page.set_default_timeout(15000)
        response = page.goto(base + '/', wait_until='load')
        assert response and response.status == 200, 'Authenticated shell did not load'
        expect(page.locator("html")).to_have_attribute("data-openrf-startup", "ready")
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
        wait_for_condition(page, "sessionStorage.getItem('openrf.selected-page.v1') === 'overview'")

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

        check_feature_search(page, press)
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
        press(page.locator('#settings-tab-system'))
        press(page.locator('#app-features-refresh'))
        expect(page.locator('#app-features-results [role=listitem]').first).to_be_visible()
        choose('field-toolkit')
        choose('field-journal')
        expect(page.locator('#journal-list-status')).to_have_text('No matching entries.')
        expect(page.locator('#journal-sort')).to_have_value('newest')
        expect(page.locator('#journal-delete')).to_be_hidden()
        assert page.locator('.journal-list-panel').bounding_box()['y'] >= page.locator('.journal-editor').bounding_box()['y'] + page.locator('.journal-editor').bounding_box()['height']
        page.locator('#journal-title').fill('Synthetic journal browser test')
        page.locator('#journal-note').fill('<img src=x onerror=alert(1)> literal note')
        page.locator('#journal-tags').fill('fixture, offline')
        page.locator('#journal-latitude').fill('38.25')
        page.locator('#journal-longitude').fill('-120.5')
        press(page.locator('#journal-manual'))
        expect(page.locator('#journal-location-status')).to_contain_text('accuracy unknown')
        expect_post('/api/journal/entries')
        press(page.locator('#journal-save'))
        expect(page.locator('#journal-status')).to_have_text('Entry saved locally.')
        row = page.locator('#journal-list .journal-entry').first
        expect(row).to_contain_text('<img src=x onerror=alert(1)> literal note')
        expect(row.locator('img')).to_have_count(0)
        expect(row).to_contain_text('Manual coordinates: 38.25, -120.5')
        # Explicit local record search; no request on scope changes or typing.
        press(page.locator('#feature-search-open'))
        expect(page.locator('#feature-search-scope')).to_have_value('features')
        page.locator('#feature-search-scope').select_option('journal')
        page.locator('#feature-search-input').fill('Synthetic journal browser test')
        expect(page.locator('#feature-search-results button')).to_have_count(0)
        expect_post('/api/device/record-search', {'query':'Synthetic journal browser test','scope':'journal'})
        press(page.locator('#feature-search-record-submit'))
        expect(page.locator('#feature-search-results button').first).to_contain_text('Synthetic journal browser test')
        expect(page.locator('#feature-search-results button').first).to_contain_text('Field Journal')
        press(page.locator('#feature-search-results button').first)
        expect(page.locator('#page-field-journal')).to_be_visible()
        expect(page.locator('#feature-search-dialog')).to_be_hidden()
        expect(page.locator('#feature-search-scope')).to_have_value('features')
        expect(page.locator('#feature-search-input')).to_have_value('')
        press(page.locator('#journal-media-open'))
        expect(page.locator('#journal-media-status')).to_contain_text('0/8 attachments')
        fixture = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR2QAAAAASUVORK5CYII=')
        page.locator('#journal-media-file').set_input_files({'name':'synthetic.png','mimeType':'image/png','buffer':fixture})
        expect(page.locator('#journal-media-draft')).to_contain_text('not attached yet')
        press(page.locator('#journal-media-draft-preview'))
        expect(page.locator('#journal-media-preview img')).to_be_visible()
        expect_post('/api/journal/media')
        press(page.locator('#journal-media-add'))
        expect(page.locator('#journal-media-status')).to_contain_text('1/8 attachments')
        expect(page.locator('#journal-media-list')).to_contain_text('synthetic.png')
        press(page.locator('#journal-media-list button').first)
        expect(page.locator('#journal-media-preview img')).to_have_js_property('naturalWidth', 1)

        page.locator('#journal-filter-located').select_option('yes')
        expect(row).to_contain_text('Synthetic journal browser test')
        page.locator('#journal-filter-media').select_option('yes')
        expect(row).to_contain_text('Synthetic journal browser test')
        press(page.get_by_text('Export matching saved entries', exact=True))
        for option in ('location', 'media', 'links'):
            expect(page.locator('#journal-export-' + option)).not_to_be_checked()
        page.once('dialog', lambda dialog: dialog.accept())
        expect_post('/api/journal/export')
        with page.expect_download() as download:
            press(page.locator('#journal-export'))
        with zipfile.ZipFile(download.value.path()) as archive:
            assert archive.namelist() == ['journal.json']
            exported = json.loads(archive.read('journal.json'))['entries']
            assert len(exported) == 1 and exported[0]['title'] == 'Synthetic journal browser test'
            assert not {'location', 'attachments', 'links'}.intersection(exported[0])
        press(page.get_by_text('Export matching saved entries', exact=True))
        press(page.locator('#journal-reset'))
        page.locator('#journal-sort').select_option('oldest')
        expect(page.locator('#journal-list-status')).to_contain_text('oldest first')
        page.locator('#journal-filter-tag').fill('nonmatching')
        press(page.locator('#journal-filter button[type=submit]'))
        expect(page.locator('#journal-list-status')).to_have_text('No matching entries.')
        press(page.locator('#journal-reset'))
        expect(row).to_contain_text('Synthetic journal browser test')
        expect(page.locator('#journal-sort')).to_have_value('newest')
        page.reload(wait_until='load')
        expect(page.locator('#page-field-journal')).to_be_visible()
        expect(row).to_contain_text('Synthetic journal browser test')
        press(row)
        expect(page.locator('#journal-title')).to_have_value('Synthetic journal browser test')
        expect(page.locator('#journal-map')).to_be_visible()
        press(page.locator('#journal-map'))
        expect(page.locator('#page-map')).to_be_visible()
        choose('field-journal')
        press(page.locator('#journal-list .journal-entry').first)
        press(page.locator('#journal-location-clear'))
        expect_post('/api/journal/entries/update')
        press(page.locator('#journal-save'))
        expect(page.locator('#journal-location-status')).to_have_text('No location attached.')
        expect(page.locator('#journal-map')).to_be_hidden()
        press(page.locator('#journal-media-open'))
        expect(page.locator('#journal-media-status')).to_contain_text('1/8 attachments')
        page.once('dialog', lambda dialog: dialog.accept())
        expect_post('/api/journal/media/remove')
        press(page.locator('#journal-media-list button').last)
        expect(page.locator('#journal-media-status')).to_contain_text('0/8 attachments')
        press(page.locator('#journal-links-open'))
        expect(page.locator('#journal-links-status')).to_contain_text('0/12 linked snapshots')
        press(page.locator('#journal-link-search'))
        expect(page.locator('#journal-link-candidates .journal-entry').first).to_contain_text('Synthetic browser station')
        expect_post('/api/journal/links')
        press(page.locator('#journal-link-candidates button').first)
        expect(page.locator('#journal-links-status')).to_contain_text('1/12 linked snapshots')
        expect(page.locator('#journal-links-list')).to_contain_text('Source summary matches')
        press(page.locator('#journal-links-list button').first)
        expect(page.locator('#page-weather')).to_be_visible()
        choose('field-journal')
        press(page.locator('#journal-list .journal-entry').first)
        press(page.locator('#journal-links-open'))
        expect(page.locator('#journal-links-status')).to_contain_text('1/12 linked snapshots')
        page.once('dialog', lambda dialog: dialog.accept())
        expect_post('/api/journal/links/remove')
        press(page.locator('#journal-links-list button').last)
        expect(page.locator('#journal-links-status')).to_contain_text('0/12 linked snapshots')
        page.once('dialog', lambda dialog: dialog.accept())
        expect_post('/api/journal/entries/delete')
        press(page.locator('#journal-delete'))
        expect(page.locator('#journal-status')).to_have_text('Entry deleted.')
        expect(page.locator('#journal-list-status')).to_have_text('No matching entries.')
        choose('discoveries')
        choose('overview')
        try:
            check_map_workspace(page, choose, press, tile_responses, fallback=fallback)
        except Exception:
            # All inputs here are disposable; no credentials, headers, or real
            # operator records are printed. Preserve the original failing gate.
            try:
                snapshot = page.evaluate("""() => {
                    const map = window.OpenRFMapReadOnly?.();
                    const style = map?.getStyle();
                    const center = map?.getCenter();
                    return {renderer: window.maplibregl?.getVersion?.(),
                        canvas: !!document.querySelector('#map canvas.maplibregl-canvas'),
                        fallback: !!document.querySelector('#map .raster-surface'),
                        offline: style?.metadata?.['openrf:offline'],
                        surveySource: !!map?.getSource('survey-data'),
                        vectorSource: !!map?.getSource('openmaptiles'),
                        camera: center ? [center.lng, center.lat, map.getZoom()] : null,
                        status: document.querySelector('#map-vector-status')?.textContent,
                        notice: document.querySelector('#map-error')?.textContent};
                }""")
                print('Map failure state:', json.dumps(snapshot), flush=True)
            except Exception as diagnostic_error:
                print('Map state unavailable:', type(diagnostic_error).__name__, flush=True)
            print('Vector HTTP activity:', map_requests, flush=True)
            print('Browser console diagnostics:', console_diagnostics, flush=True)
            print('Uncaught browser exceptions:', errors, flush=True)
            raise
        check_local_preferences(page, choose, press)
        if not touch:
            check_responsive_navigation(page, choose, press, expect_post)
        expect(page.locator('#metric-observations')).to_have_text('0')
        assert page.evaluate("fetch('/api/observations').then(r => r.json()).then(data => data.observations.length)") == 0
        page.wait_for_timeout(750)
        assert not errors, f'Uncaught browser exceptions: {errors}'
        assert not failures, f'Local HTTP failures: {failures}'
        assert not expected_posts, 'Expected explicit fixture POSTs did not occur'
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
        wait_for_condition(page, 'window.__openrfTestCspBlocked === true')
        assert page.evaluate('window.__openrfTestInlineExecuted === false'), 'CSP permitted inline script'
        print(f'PASS: authenticated Chromium 1280x800 ({"touch" if touch else "fine pointer"}); navigation, reload, tabs, module status and local assets', flush=True)
    finally:
        context.close()


def check_platform_workspaces(browser, base, password):
    """Real authenticated shell, local API reads, no external traffic or writes."""
    from playwright.sync_api import expect
    for width, height, touch in ((1280, 800, True), (1280, 800, False), (1920, 1080, False), (390, 700, True)):
        context = browser.new_context(viewport={'width': width, 'height': height}, has_touch=touch,
                                      http_credentials={'username': 'openrf', 'password': password}, service_workers='allow')
        blocked, errors, requests = [], [], []
        try:
            context.add_init_script(path=ROOT / 'tools/browser_service_worker_guard.js')
            context.add_init_script(script=f"if (window.top === window && location.origin === {json.dumps(base)}) localStorage.setItem('openrf.map.vector-preference.v1','offline');")
            context.route('**/*', lambda route: guard_fixture_request(route, base, [], blocked))
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('request', lambda req: requests.append(urlsplit(req.url).path))
            page.goto(base + '/', wait_until='load')
            expect(page.locator('html')).to_have_attribute('data-openrf-startup', 'ready')
            sidebar, menu = page.locator('#main-sidebar'), page.locator('#menu-toggle')
            def press(loc):
                loc.tap() if touch else loc.click()
            def choose(name):
                if sidebar.evaluate('el=>el.inert'):
                    press(menu)
                press(page.locator(f'.nav-btn[data-page="{name}"]'))
                expect(page.locator(f'#page-{name}')).to_be_visible()
            if width <= 900:
                assert sidebar.evaluate('el=>el.inert')
                press(menu)
                expect(menu).to_have_attribute('aria-expanded', 'true')
                assert page.locator('.main').evaluate('el=>el.inert')
                page.keyboard.press('Escape')
                expect(menu).to_be_focused()
            else:
                expect(sidebar).to_be_visible()
                assert not sidebar.evaluate('el=>el.inert')
                expect(menu).to_be_hidden()
            choose('settings')
            expect(page.locator('#appearance-theme')).to_have_value('classic')
            for theme in ('classic', 'daylight', 'contrast', 'night-vision'):
                press(page.locator('#settings-tab-appearance'))
                page.locator('#appearance-theme').select_option(theme)
                assert page.evaluate("document.documentElement.dataset.openrfTheme || 'classic'") == theme
                for name in ('appearance','system','storage','devices','exchange','vault','automation','notifications'):
                    tab = page.locator('#settings-tab-'+name)
                    press(tab)
                    expect(tab).to_have_attribute('aria-selected','true')
                    expect(page.locator('#settings-section-'+name)).to_be_visible()
                    assert page.locator('#settings-tabs [aria-selected=true]').count()==1
                    assert tab.bounding_box()['height'] >= 44
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), (width, theme, name)
                print(f'PASS platform settings {width}x{height} touch={touch} theme={theme}', flush=True)
            # Opening tabs must not start the explicit diagnostics.
            assert '/api/device/field-readiness' not in requests
            press(page.locator('#settings-tab-appearance'))
            page.locator('#settings-tab-appearance').press('ArrowRight')
            expect(page.locator('#settings-tab-system')).to_be_focused()
            press(page.locator('#self-test-run'))
            expect(page.locator('#self-test-results .app-field-row')).to_have_count(13)
            press(page.locator('#app-field-check'))
            expect(page.locator('#app-field-results .app-field-row')).to_have_count(14, timeout=35000)
            press(page.locator('#settings-tab-storage'))
            expect(page.locator('#self-test-results .app-field-row')).to_have_count(0)
            expect(page.locator('#app-field-results .app-field-row')).to_have_count(0)
            press(page.locator('#storage-inventory-run'))
            expect(page.locator('#storage-inventory-results .app-field-row').first).to_be_visible(timeout=35000)
            press(page.locator('#settings-tab-system'))
            expect(page.locator('#storage-inventory-results .app-field-row')).to_have_count(0)
            # Inject an unavailable endpoint without changing the production server.
            page.route('**/api/device/field-readiness', lambda route: route.fulfill(status=503, content_type='application/json', body='{}'))
            press(page.locator('#app-field-check'))
            expect(page.locator('#app-field-status')).to_contain_text('unavailable or timed out')
            expect(page.locator('#app-field-results .app-field-row')).to_have_count(0)
            page.unroute('**/api/device/field-readiness')
            # Close search clears private input even when no record request is made.
            press(page.locator('#feature-search-open'))
            page.locator('#feature-search-scope').select_option('journal')
            page.locator('#feature-search-input').fill('private fixture query')
            page.keyboard.press('Escape')
            expect(page.locator('#feature-search-input')).to_have_value('')
            expect(page.locator('#feature-search-open')).to_be_focused()
            choose('map')
            expect(page.locator('#map')).to_be_visible()
            press(page.locator('#map-survey-toggle'))
            panel=page.locator('#map-survey-panel')
            expect(panel).to_be_visible()
            bounds=panel.bounding_box(); map_bounds=page.locator('#map').bounding_box()
            assert bounds['x'] >= map_bounds['x']-1 and bounds['x']+bounds['width'] <= min(width,map_bounds['x']+map_bounds['width'])+1, (bounds,map_bounds)
            press(page.locator('#map-survey-close'))
            expect(panel).to_be_hidden()
            if touch:
                for selector in ('#map-survey-toggle','#map-add-observation','#feature-search-open'):
                    rect=page.locator(selector).bounding_box()
                    assert min(rect['width'],rect['height'])>=44, (selector,rect)
            assert not blocked, blocked
            assert not errors, errors
            print(f'PASS platform integration {width}x{height} touch={touch}: diagnostics, privacy, failure, map bounds', flush=True)
        finally:
            context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium', help='Use installed Chromium instead of Playwright-managed Chromium')
    parser.add_argument('--http-only', action='store_true', help='Run only the HTTP contract checks; not a browser pass')
    parser.add_argument('--platform-only', action='store_true', help='Run the authenticated Phase 15 workspace acceptance matrix with raster fallback')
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
        station = server.weather_store.create_station({'name': 'Synthetic browser station'})
        server.weather_store.add_manual({'station_id': station['id'], 'measurements': {'temperature_c': 18}})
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
                    result = client.get(base + '/api/observations', headers={'Authorization': 'Bearer invalid-test-token'}, timeout=10000)
                    assert result.status == 401, f'Invalid credentials: {result.status}'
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
                    result = client.get(base + '/api/vector/status', headers=headers, timeout=10000)
                    assert result.status == 200
                    status = result.json()
                    assert status['ready'] and status['fonts_ready'] and status['tile_count'] > 0
                    result = client.get(base + '/api/vector/styles/dark.json?offline=1', headers=headers, timeout=10000)
                    assert result.status == 200
                    style = result.json()
                    assert style['metadata']['openrf:offline'] is True
                    assert style['sources']['openmaptiles']['tiles'] == ['/api/vector/tiles/{z}/{x}/{y}.pbf']
                    assert style['glyphs'] == '/api/vector/fonts/{fontstack}/{range}.pbf'
                    # Known bundled regional tile (z8, x42, XYZ y97) and glyph.
                    for path, mime in (('/api/vector/tiles/8/42/97.pbf', 'application/vnd.mapbox-vector-tile'),
                                       ('/api/vector/fonts/Noto%20Sans%20Regular/0-255.pbf', 'application/x-protobuf')):
                        result = client.get(base + path, headers=headers, timeout=10000)
                        assert result.status == 200 and result.body(), f'Missing bundled map asset: {path}'
                        assert result.headers['content-type'] == mime
                    print('PASS: local vector status, offline style, bundled tile and glyph HTTP contracts', flush=True)
                finally:
                    client.dispose()
                if args.http_only:
                    print('HTTP-only mode: rendered browser tests NOT RUN', flush=True)
                elif args.platform_only:
                    browser = playwright.chromium.launch(executable_path=args.chromium, args=['--disable-webgl'])
                    try:
                        check_platform_workspaces(browser, base, server.admin_token)
                    finally:
                        browser.close()
                else:
                    # Explicit software WebGL for headless CI; no physical GPU required.
                    browser = playwright.chromium.launch(executable_path=args.chromium,
                        args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
                    try:
                        smoke(browser, base, server.admin_token)
                    finally:
                        browser.close()
                    # Exercise the real application fallback on the touch run,
                    # rather than silently accepting an absent vector renderer.
                    browser = playwright.chromium.launch(executable_path=args.chromium,
                        args=['--disable-webgl'])
                    try:
                        smoke(browser, base, server.admin_token, touch=True, fallback=True)
                    finally:
                        browser.close()
        finally:
            server.shutdown()
            worker.join(timeout=10)
            assert not worker.is_alive(), 'HTTP server did not stop'
            assert server.server_close() is not False, 'Server cleanup incomplete'


if __name__ == '__main__':
    main()
