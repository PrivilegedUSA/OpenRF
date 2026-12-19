#!/usr/bin/env python3
"""Exercise H8A and H8B on a disposable owner console and a real loopback guest listener."""
import argparse
import hashlib
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import socket
import ssl
import sys
import tempfile
import threading
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def guest(profile, route, key=None, data=None):
    address = urlsplit(profile['origin'])
    assert address.scheme == 'https' and address.hostname == '127.0.0.1'
    context = ssl.create_default_context(cadata=profile['certificate_pem'])
    client = HTTPSConnection(address.hostname, address.port, context=context, timeout=5)
    try:
        client.connect()
        actual = hashlib.sha256(client.sock.getpeercert(binary_form=True)).hexdigest()
        assert actual == profile['certificate_sha256'].replace(':', '').lower()
        headers = {'Authorization': 'Bearer ' + key} if key else {}
        if data is not None:
            headers['Content-Type'] = 'application/json'
        client.request('POST' if data else 'GET', '/api/guest/v1/' + route,
                       json.dumps(data) if data else None, headers)
        response = client.getresponse()
        content = response.read()
        return response.status, json.loads(content) if response.status < 300 else None
    finally:
        client.close()


def exercise(browser, server, width, height, root, screenshot):
    from playwright.sync_api import expect
    base = f'http://127.0.0.1:{server.server_port}'
    context = browser.new_context(viewport={'width': width, 'height': height}, has_touch=width == 1280,
                                  http_credentials={'username': 'openrf', 'password': server.admin_token})
    context.add_init_script(path=ROOT / 'tools/browser_service_worker_guard.js')
    context.route('**/*', lambda r: r.continue_() if r.request.url.startswith(base + '/') else r.abort())
    page = context.new_page()
    page.set_default_timeout(8000)
    errors = []
    page.on('pageerror', lambda error: errors.append(error.name))
    select = page.locator

    def click(selector, approve=True):
        page.once('dialog', lambda d: d.accept() if approve else d.dismiss())
        select(selector).click()

    def pair(profile):
        code = select('#community-pair-code').text_content()
        assert len(code) == 32
        status, body = guest(profile, 'pair', data={'code': code})
        assert status == 201
        select('#community-manage-refresh').click()
        expect(select('#community-pair-pending')).to_be_hidden()
        return body['key']

    def connection_profile():
        select('#community-pair-tools summary').click()
        with page.expect_download() as download:
            select('#community-pair-downloads').get_by_text('Download Companion connection profile').click()
        descriptor = json.loads(download.value.path().read_text())
        assert set(descriptor) == {'format', 'version', 'origin', 'certificate_sha256', 'certificate_pem'}
        expect(select('#community-pair-fingerprint')).to_contain_text(descriptor['certificate_sha256'])
        return descriptor

    try:
        page.goto(base + '/')
        expect(select('html')).to_have_attribute('data-openrf-startup', 'ready')
        select('.nav-btn[data-page="community"]').click()
        select('#community-setup').click()
        expect(select('#community-pair-state')).to_have_text('Off')
        expect(select('#page-emergency')).to_be_hidden()
        expect(select('#community-pair-title')).to_be_focused()
        select('#community-pair-address').fill('127.0.0.1')
        expect(select('#community-pair-start')).to_be_enabled()
        assert server.survival_sharing.session is None
        if screenshot and width == 1280:
            # Only record the idle interface before creating any credentials.
            select('#community-pair-address').blur()
            select('#community-pairing').screenshot(path=screenshot)
        # A busy port must leave the selected port editable and the service off.
        select('#community-pair-minutes').select_option('until_stopped')
        with socket.socket() as busy:
            busy.bind(('127.0.0.1', 0))
            busy.listen(1)
            port = busy.getsockname()[1]
            select('#community-pair-port').fill(str(port))
            click('#community-pair-start')
            expect(select('#community-pair-result')).to_contain_text('in use')
            expect(select('#community-pair-port')).to_have_value(str(port))
            assert server.survival_sharing.session is None
        click('#community-pair-start')
        expect(select('#community-pair-live')).to_be_visible()
        expect(select('#community-toggle')).to_have_text('Enable Community')
        expect(select('#community-pair-qr')).to_be_visible()
        expect(select('#community-pair-discovery')).to_contain_text('discovery is off')
        profile = connection_profile()
        assert urlsplit(profile['origin']).port == port
        expect(select('#community-pair-status')).to_contain_text(f'{port} (fixed)')
        expect(select('#community-pair-status')).to_contain_text('Until stopped')
        name = 'Synthetic guest ' + str(width)
        for cancel in (True, False):
            select('#community-pair-name').fill(name)
            select('#community-pair-label').fill('Field camp')
            select('#community-pair-grant').set_checked(cancel)
            click('#community-pair-invite')
            expect(select('#community-pair-pending')).to_be_visible()
            expect(select('#community-pair-private')).to_be_visible()
            expect(select('#community-pair-compare')).to_contain_text('Profile + Community' if cancel else 'Profile only')
            assert select('#community-pair-private').evaluate('img => img.naturalWidth > 200')
            assert select('#community-pair-ticket').text_content().startswith('ORF1|')
            assert select('#community-pair-private').get_attribute('src') != select('#community-pair-qr').get_attribute('src')
            if cancel:
                click('#community-pair-cancel')
                expect(select('#community-pair-pending')).to_be_hidden()
                assert not select('#community-pair-private').get_attribute('src')
                assert not select('#community-pair-ticket').text_content()
        key = pair(profile)
        expect(select('#community-pair-list')).to_contain_text('Profile access only')
        assert guest(profile, 'community/feed', key)[0] == 403
        click('#community-pair-list button:has-text("Grant Community access")')
        expect(select('#community-pair-list')).to_contain_text('Profile + Community grant')
        assert guest(profile, 'community/feed', key)[0] == 403
        click('#community-toggle')
        expect(select('#community-toggle')).to_have_text('Pause Community')
        assert guest(profile, 'community/post', key, {'text': 'Synthetic post'})[0] == 201
        select('#community-manage-refresh').click()
        expect(select('#community-moderation')).to_contain_text('Synthetic post')
        select('#community-review summary').click()
        click('#community-moderation button:has-text("Remove post #")')
        expect(select('#community-moderation')).not_to_contain_text('Synthetic post')
        click('#community-pair-list button:has-text("Suspend")')
        expect(select('#community-pair-list')).to_contain_text('Suspended')
        assert guest(profile, 'me', key)[0] == 401
        click('#community-pair-list button:has-text("Resume")')
        expect(select('#community-pair-list')).to_contain_text('Profile + Community grant')
        assert guest(profile, 'community/feed', key)[0] == 200
        click('#community-pair-stop')
        expect(select('#community-pair-state')).to_have_text('Off')
        page.reload()
        expect(select('html')).to_have_attribute('data-openrf-startup', 'ready')
        select('.nav-btn[data-page="community"]').click()
        if not select('#community-manage-view').is_visible():
            select('#community-setup').click()
        expect(select('#community-pair-port')).to_have_value(str(port))
        expect(select('#community-pair-address')).to_have_value('127.0.0.1')
        click('#community-pair-start')
        expect(select('#community-pair-live')).to_be_visible()
        restarted = connection_profile()
        assert profile['origin'] == restarted['origin']
        assert profile['certificate_sha256'] == restarted['certificate_sha256']
        profile = restarted
        assert guest(profile, 'me', key)[0] == 200
        assert guest(profile, 'community/feed', key)[0] == 403
        click('#community-pair-list button:has-text("Recover key")')
        expect(select('#community-pair-invite-label')).to_contain_text('Recovery')
        assert guest(profile, 'me', key)[0] == 401
        replacement = pair(profile)
        assert replacement != key and guest(profile, 'me', replacement)[0] == 200
        select('#community-pair-danger summary').click()
        click('#community-pair-revoke-all', False)
        assert guest(profile, 'me', replacement)[0] == 200
        click('#community-pair-list button:has-text("Revoke")')
        expect(select('#community-pair-list')).to_contain_text('Revoked')
        assert guest(profile, 'me', replacement)[0] == 401
        click('#community-pair-list button:has-text("Forget")')
        expect(select('#community-pair-list')).to_contain_text('No paired participants')
        click('#community-pair-stop')
        expect(select('#community-pair-state')).to_have_text('Off')
        select('#community-pair-danger summary').click()
        click('#community-pair-recover-identity', False)
        assert server.survival_sharing.session is None
        # Start file sharing through the same manager with a disposable text fixture.
        library = server.survival_library
        folder = root / 'library'
        folder.mkdir(exist_ok=True)
        (folder / 'guide.txt').write_text('Field fixture')
        library.set_root(folder)
        library.scan()
        file = library.resources()[0]
        sharing = server.survival_sharing
        state = sharing.start('127.0.0.1', [{'file':file['relative_path'], 'revision':file['revision']}],
                              15, enable_board=True, bulletin='Local fixture')
        select('.nav-btn[data-page="emergency"]').click()
        select('#emergency-tab-library').click()
        select('#survival-subtab-settings').click()
        if not select('#survival-library-sharing-panel').evaluate('n=>n.open'):
            select('#survival-library-sharing-panel > summary').click()
        expect(select('#survival-library-share-board-status')).to_contain_text('Local fixture')
        assert select('#survival-library-share-password').text_content() == state['password']
        select('#feature-search-open').click()
        select('#feature-search-input').fill('pairing')
        select('.feature-search-result').filter(has_text='Participants & Pairing').click()
        expect(select('#community-pair-stop')).to_have_text('Stop library sharing')
        expect(select('#community-pair-live')).to_be_hidden()
        assert state['password'] not in select('#page-community').text_content()
        expect(select('#survival-library-share-password')).to_have_text('')
        click('#community-pair-stop', False)
        assert sharing.status()['listener_id'] == state['listener_id']
        click('#community-pair-stop')
        expect(select('#community-pair-state')).to_have_text('Off')
        assert sharing.session is None
        click('#community-pair-start')
        expect(select('#community-pair-live')).to_be_visible()
        select('#community-feed-tab').click()
        expect(select('#community-feed-view')).to_be_visible()
        select('.nav-btn[data-page="emergency"]').click()
        expect(select('#survival-library-share-conflict')).to_be_visible()
        expect(select('#survival-library-share-stop')).to_be_disabled()
        select('#survival-library-open-pairing').click()
        expect(select('#community-pair-live')).to_be_visible()
        click('#community-pair-stop')
        expect(select('#community-pair-state')).to_have_text('Off')
        assert not errors, errors
        print(f'PASS {width}×{height} owner pairing, HTTPS guest lifecycle, moderation, search and file sharing', flush=True)
    finally:
        context.close()


def main():
    from playwright.sync_api import sync_playwright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium')
    parser.add_argument('--idle-screenshot', type=Path, help='Optional output for the stopped panel only')
    args = parser.parse_args()
    if not args.chromium:
        os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(
            Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / 'ms-playwright'))
    with tempfile.TemporaryDirectory(prefix='openrf-owner-') as directory:
        root = Path(directory)
        os.environ.update(HOME=str(root), XDG_DATA_HOME=str(root / 'data'), XDG_CONFIG_HOME=str(root / 'config'),
                          XDG_CACHE_HOME=str(root / 'cache'), OPENRF_DISABLED_FEATURES='', OPENRF_DISABLE_NATIVE_KIWIX='1')
        sys.path.insert(0, str(ROOT))
        from openrf.server import create_server
        from openrf.storage import Repository
        server = create_server(Repository(root / 'db' / 'openrf.sqlite3'), port=0)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=args.chromium, args=['--no-sandbox'])
                try:
                    for width, height in ((1280,800), (1920,1080)):
                        exercise(browser, server, width, height, root, args.idle_screenshot)
                finally:
                    browser.close()
        finally:
            server.shutdown()
            worker.join(5)
            server.server_close()


if __name__ == '__main__':
    main()
