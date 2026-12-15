#!/usr/bin/env python3
"""Exercise the real guest pages at phone/tablet widths using disposable TLS data.

Only this isolated localhost browser fixture accepts the temporary test leaf;
production browsers and companion clients must verify the base certificate.
"""
import argparse
from pathlib import Path
import ssl
import sys
import tempfile
from http.client import HTTPSConnection
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from playwright.sync_api import sync_playwright, expect
    from openrf.guest_mobile import SECTIONS
    from openrf.survival_library import Library
    from openrf.survival_sharing import Sharing

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        sharing = Sharing(Library(Path(tmp)/'library.sqlite3'))
        try:
            state = sharing.start('127.0.0.1', [], 15, pairing_only=True)
            session = sharing.session
            origin = state['url'].rstrip('/')
            # Verify the disposable listener using the actual public leaf before
            # exercising browser rendering. Never apply this fixture's exception
            # to a production browser profile or arbitrary network service.
            base = urlsplit(origin)
            conn = HTTPSConnection(base.hostname, base.port,
                                   context=ssl.create_default_context(cadata=state['certificate_public_pem']), timeout=4)
            try:
                conn.request('GET', '/')
                response = conn.getresponse()
                assert response.status == 303
                response.read()
            finally:
                conn.close()
            invitation = sharing.moderate(session.id, 'pair_invite', 'Mobile fixture '+('x'*30))['pairing']['invitation']['code']
            profile, key = session.pair(invitation)
            sharing.moderate(session.id, 'community_grant', profile['id'])
            sharing.moderate(session.id, 'community_enable', True)
            session.community.publish(profile['id'], 'A test post with a long word: '+('w'*200))
            session.community.publish(profile['id'], 'A second test post.')
            peer_invite = sharing.moderate(session.id, 'pair_invite', 'Fixture peer')['pairing']['invitation']['code']
            peer, _ = session.pair(peer_invite)
            sharing.moderate(session.id, 'community_grant', peer['id'])
            session.messages.send(peer['id'], profile['id'], 'A private test message.')
            session.albums.create(profile['id'], 'Trail photos')
            sharing.moderate(session.id, 'community_poll_create', {
                'kind':'movie', 'title':'Movie night', 'choices':['Film A','Film B']})
            sharing.moderate(session.id, 'community_event_create', {
                'title':'Trail walk', 'kind':'hike', 'start':'2026-12-20T09:00-08:00',
                'meeting':'Trailhead', 'details':'Bring water'})
            session.games.create(peer['id'], profile['id'], 'ORF1 '+'0'*24+' I c')
            browser = pw.chromium.launch(executable_path=args.chromium, args=['--no-sandbox'])
            try:
                for width,height in ((320,568),(390,844),(768,1024),(1280,800)):
                    ctx = browser.new_context(viewport={'width':width,'height':height},
                                              has_touch=True, ignore_https_errors=True)
                    try:
                        # Restrict the disposable TLS exception to requests to this test base.
                        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
                        page = ctx.new_page()
                        page.goto(origin+'/')
                        expect(page.get_by_role('heading', name='OpenRF Guest')).to_be_visible()
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                        page.get_by_label('Participant key').fill(key)
                        page.get_by_role('button', name='Reconnect').click()
                        expect(page.get_by_role('heading', name='Community', exact=True)).to_be_visible()
                        for route,full,_ in SECTIONS:
                            page.get_by_role('navigation', name='Community').get_by_role('link', name=full, exact=True).click()
                            expect(page.locator('nav a[aria-current=page]')).to_have_attribute('href', session.path+route)
                            expect(page.get_by_role('button', name='Sign out')).to_be_visible()
                            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width, route)
                            assert page.evaluate("Array.from(document.querySelectorAll('nav a')).every(a=>a.getBoundingClientRect().height>=44)"), (width,route)
                        page.get_by_role('link', name='Community feed', exact=True).click()
                        assert page.evaluate("""()=>{const a=[...document.querySelectorAll('article')];
                            return a.length>=2 && a.slice(1).every((e,i)=>e.getBoundingClientRect().top-a[i].getBoundingClientRect().bottom>=12)}""")
                        page.get_by_label('New post').fill('Phone layout '+str(width))
                        page.get_by_role('button', name='Publish to Community').click()
                        expect(page.locator('article').first).to_contain_text('Phone layout '+str(width))
                        page.get_by_role('link', name='Group events', exact=True).click()
                        page.get_by_role('button', name='Sign out').click()
                        expect(page.get_by_role('button', name='Reconnect')).to_be_visible()
                        print(f'PASS guest browser {width}x{height}', flush=True)
                    finally:
                        ctx.close()
            finally:
                browser.close()
        finally:
            sharing.stop()


if __name__ == '__main__':
    main()
