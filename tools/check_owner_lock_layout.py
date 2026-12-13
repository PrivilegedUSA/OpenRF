#!/usr/bin/env python3
"""Isolated lock-page rendering with actual shipped script; no authentication navigation."""
import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from openrf.browser_sessions import BrowserSessions  # noqa: E402


def main():
    from playwright.sync_api import sync_playwright, expect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium', help='Use installed Chromium')
    args = parser.parse_args()
    sessions = BrowserSessions(8765)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        try:
            for width, height, touch in ((1280,800,True),(1920,1080,False),(390,700,True)):
                for mode in ('password','pin','locked'):
                    page = browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                    page.route('**/*', lambda route: route.abort())
                    html = sessions.page(False, pin_enabled=mode!='password', locked=mode=='locked', medical_enabled=mode=='locked').decode()
                    html = re.sub(r'<script\b[^>]*>.*?</script>', '', html, flags=re.S)
                    page.set_content(html)
                    page.add_script_tag(content=(ROOT/'openrf/static/owner-lock.js').read_text())
                    expect(page.locator('#owner-clock')).not_to_be_empty()
                    expect(page.locator('#owner-date')).not_to_be_empty()
                    expect(page.locator('h1')).to_have_text('Device locked' if mode=='locked' else 'Sign in')
                    expect(page.locator('input[type=password]')).to_be_visible()
                    expect(page.locator('button[type=submit]')).to_have_text('Unlock' if mode=='locked' else 'Sign in')
                    assert page.locator('button[type=submit]').bounding_box()['height'] >= 44
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    assert page.locator('a[href="/medical-id"]').count() == (mode=='locked')
                    if touch:
                        page.locator('input[type=password]').tap()
                    page.locator('input[type=password]').fill('fixture-only')
                    assert page.locator('input[type=password]').input_value()=='fixture-only'
                    page.close()
                    print(f'PASS {width}x{height} {mode}',flush=True)
        finally:
            browser.close()


if __name__ == '__main__':
    main()
