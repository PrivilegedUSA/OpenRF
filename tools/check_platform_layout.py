#!/usr/bin/env python3
"""Isolated Chromium markup/controller checks; no server navigation or hardware.

Complements (does not replace) check_browser.py --platform-only.
"""
from pathlib import Path
import argparse
import re

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'


def source_function(file, name):
    text = (ROOT / file).read_text()
    return text.split('// Source function: ' + name + '\n', 1)[1].split('\n// Source function:', 1)[0]


def main():
    from playwright.sync_api import sync_playwright, expect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium', help='Use installed Chromium')
    args = parser.parse_args()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT / 'index.html').read_text(), flags=re.S | re.I)
    css = '\n'.join((ROOT / name).read_text() for name in ('app.css','surveillance.css','appearance-colors.css'))
    html = html.replace('</head>', '<style>' + css + '</style></head>', 1)
    compact = re.search(r'const compactNavigation = .*?;', (ROOT/'app.js').read_text()).group()
    shell = '''const $=id=>document.getElementById(id),mainSidebar=$('main-sidebar'),menuButton=$('menu-toggle'),menuBackdrop=$('menu-backdrop');const state={navigationOpen:false};'''
    shell += compact + '\n' + source_function('application-shell-workspace.mjs','syncNavigation')
    shell += '\n' + source_function('destination-preview-workspace.mjs','alignBottomMapPopup')
    shell += '''\nwindow.testShell={syncNavigation,alignBottomMapPopup,state}; syncNavigation();'''
    fixture = '''window.requests=[];window.failReadiness=false;window.OpenRFCore={preferences:{read:()=>null,write:()=>{}},requestJSON:async(path)=>{requests.push(path);if(path==='/api/device/field-readiness'&&failReadiness)throw Error('fixture unavailable');return null;}};'''
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        try:
            for width,height,touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page = browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                page.route('**/*',lambda route:route.abort())
                page.set_content(html,wait_until='domcontentloaded')
                page.add_script_tag(content=fixture)
                page.add_script_tag(content=shell)
                for name in ('settings-workspace.js','app-settings.js','appearance.js','feature-search.js'):
                    page.add_script_tag(content=(ROOT/name).read_text())
                page.evaluate('''() => {window.activateFixture=name=>{document.body.classList.toggle('map-workspace',name==='map');document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-'+name));};activateFixture('settings');OpenRFFeatureSearch.bind({navigate:activateFixture,validPage:()=>true,recordSearch:async()=>[]});}''')
                def press(locator):
                    locator.tap() if touch else locator.click()
                sidebar=page.locator('#main-sidebar');menu=page.locator('#menu-toggle')
                assert sidebar.evaluate('el=>el.inert') == (width<=900)
                if width<=900:
                    page.evaluate('testShell.state.navigationOpen=true;testShell.syncNavigation()')
                    assert page.locator('.main').evaluate('el=>el.inert')
                    page.evaluate('testShell.state.navigationOpen=false;testShell.syncNavigation()')
                else:
                    expect(sidebar).to_be_visible();expect(menu).to_be_hidden()
                for theme in ('classic','daylight','contrast','night-vision'):
                    press(page.locator('#settings-tab-appearance'))
                    page.locator('#appearance-theme').select_option(theme)
                    assert page.evaluate("document.documentElement.dataset.openrfTheme || 'classic'")==theme
                    for name in ('appearance','system','storage','devices','exchange','vault','automation','notifications'):
                        tab=page.locator('#settings-tab-'+name);press(tab)
                        expect(tab).to_have_attribute('aria-selected','true')
                        expect(page.locator('#settings-section-'+name)).to_be_visible()
                        assert page.locator('#settings-tabs [aria-selected=true]').count()==1
                        assert tab.bounding_box()['height']>=44
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme,name)
                    page.evaluate("activateFixture('map');document.getElementById('map-survey-panel').hidden=false;testShell.alignBottomMapPopup(document.getElementById('map-survey-panel'))")
                    bounds=page.locator('#map-survey-panel').bounding_box();m=page.locator('#map').bounding_box()
                    assert bounds['x']>=m['x']-1 and bounds['x']+bounds['width']<=min(width,m['x']+m['width'])+1,(width,theme,bounds,m)
                    if touch:
                        for selector in ('#map-survey-toggle','#map-add-observation','#feature-search-open'):
                            box=page.locator(selector).bounding_box();assert min(box['width'],box['height'])>=44,(selector,box)
                    page.evaluate("document.getElementById('map-survey-panel').hidden=true;activateFixture('settings')")
                    print(f'PASS {width}x{height} touch={touch} {theme}: tabs and map bounds',flush=True)
                assert '/api/device/field-readiness' not in page.evaluate('requests')
                press(page.locator('#settings-tab-appearance'));page.locator('#settings-tab-appearance').press('ArrowRight')
                expect(page.locator('#settings-tab-system')).to_be_focused()
                press(page.locator('#self-test-run'));expect(page.locator('#self-test-results .app-field-row')).to_have_count(13)
                page.evaluate('failReadiness=true');press(page.locator('#app-field-check'))
                expect(page.locator('#app-field-status')).to_contain_text('unavailable or timed out')
                press(page.locator('#settings-tab-storage'));expect(page.locator('#self-test-results .app-field-row')).to_have_count(0)
                press(page.locator('#feature-search-open'));page.locator('#feature-search-scope').select_option('journal')
                page.locator('#feature-search-input').fill('private fixture query');page.keyboard.press('Escape')
                expect(page.locator('#feature-search-input')).to_have_value('');expect(page.locator('#feature-search-open')).to_be_focused()
                page.close()
        finally:
            browser.close()


if __name__=='__main__':
    main()
