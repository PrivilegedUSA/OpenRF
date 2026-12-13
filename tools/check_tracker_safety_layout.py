#!/usr/bin/env python3
"""Isolated UI fixtures for the private aggregate tracker safety panel."""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'


def main():
    from playwright.sync_api import sync_playwright, expect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT / 'index.html').read_text(), flags=re.S | re.I)
    css = '\n'.join((ROOT / name).read_text() for name in ('app.css', 'appearance-colors.css'))
    html = html.replace('</head>', '<style>' + css + '</style></head>', 1)
    scan = (ROOT / 'scan-capture-workspace.mjs').read_text().split('// Source function: scanBleOnce\n')[1].split('// Source function: saveBleReading')[0]
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chromium, args=['--no-sandbox'])
        try:
            for width, height, touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page = browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                page.route('**/*',lambda route:route.abort())
                page.set_content(html,wait_until='domcontentloaded')
                page.evaluate('''() => document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-scanner'))''')
                page.add_script_tag(content=(ROOT/'tracker-safety.js').read_text())
                page.add_script_tag(content='''const state={};const $=id=>document.getElementById(id);function renderBleScan(){} function renderMapSurveyPanel(){} function flash(){};window.fixture=true;async function api(){if(fixture===null)throw Error('fixture failure');return {source:'BLUEZ_BLE',records:[{address:'fixture private address'}],tracker_safety:{schema:1,marker:'FCB2_SERVICE_DATA',reported:fixture,freshness:'UNVERIFIED_CACHED_PROPERTIES_POSSIBLE'}};}\n'''+scan+"\n$('scan-ble-once').addEventListener('click',scanBleOnce);")
                def el(name): return page.locator('#tracker-safety-'+name)
                def click(locator): locator.tap() if touch else locator.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("theme=>{if(theme==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}",theme)
                    expect(el('status')).to_contain_text('Review off')
                    click(el('start'))
                    page.evaluate('fixture=true')
                    click(page.locator('#scan-ble-once'));expect(el('status')).to_contain_text('1 eligible scan')
                    click(page.locator('#scan-ble-once'));expect(el('status')).to_contain_text('Repeated marker reports')
                    expect(el('status')).not_to_contain_text('fixture private address')
                    page.evaluate('fixture=false');click(page.locator('#scan-ble-once'));expect(el('status')).to_contain_text('marker not reported')
                    page.evaluate('fixture=null');click(page.locator('#scan-ble-once'));expect(el('status')).to_contain_text('Latest scan unavailable')
                    click(el('clear'));expect(el('status')).to_contain_text('Review off')
                    click(el('start'));page.evaluate('OpenRFTrackerSafety.clear()');expect(el('status')).to_contain_text('Review off')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 2'), 'Document overflow'
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally: browser.close()


if __name__ == '__main__': main()
