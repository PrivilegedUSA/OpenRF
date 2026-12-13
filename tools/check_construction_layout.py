#!/usr/bin/env python3
"""Isolated construction calculator browser acceptance using generated markup and local assets."""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'


def main():
    from playwright.sync_api import sync_playwright, expect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium', help='Use installed Chromium')
    args = parser.parse_args()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT / 'index.html').read_text(), flags=re.S | re.I)
    css = '\n'.join((ROOT / name).read_text() for name in ('app.css', 'appearance-colors.css'))
    html = html.replace('</head>', '<style>' + css + '</style></head>', 1)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        try:
            for width, height, touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page = browser.new_page(viewport={'width': width, 'height': height}, has_touch=touch)
                page.route('**/*', lambda route: route.abort())
                page.set_content(html, wait_until='domcontentloaded')
                page.evaluate('''() => {document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-field-toolkit'));window.OpenRFCore={requestJSON:()=>{throw Error('Unexpected API access')}};}''')
                for name in ('field-calculations.js','field-toolkit.js'):
                    page.add_script_tag(content=(ROOT / name).read_text())
                def press(locator):
                    locator.tap() if touch else locator.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate('theme=>{if(theme===\'classic\')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}',theme)
                    press(page.locator('#field-toolkit-tab-construction'))
                    expect(page.locator('#field-toolkit-context')).to_be_hidden()
                    expect(page.locator('#radio-terrain-panel')).to_be_hidden()
                    form=page.locator('#field-toolkit-form');selector=page.locator('#field-toolkit-selector');results=page.locator('#field-toolkit-results')
                    expect(selector.locator('option')).to_have_count(13)
                    for tool in ('room','triangle','square','roof','fill','lumber','studs','sheets','tile','masonry','paint','deck'):
                        selector.select_option('build-'+tool)
                        expect(results.locator('.field-toolkit-result').first).to_be_visible()
                    selector.select_option('build-concrete')
                    form.locator('[name="unit"]').select_option('m')
                    expect(form.locator('[name="length"]')).to_have_value('')
                    expect(results).to_contain_text('Units changed')
                    for name,value in {'length':'3','width':'4','depth':'0.1','sections':'1','yield':'0.02','waste':'5'}.items():
                        form.locator(f'[name="{name}"]').fill(value)
                    press(form.locator('button[type="submit"]'))
                    expect(results).to_contain_text('1.2 m³')
                    form.locator('[name="yield"]').fill('0')
                    press(form.locator('button[type="submit"]'))
                    expect(results).to_contain_text('yield must be between')
                    expect(results.locator('.field-toolkit-result')).to_have_count(0)
                    form.locator('[name="unit"]').select_option('ft')
                    for name,value in {'length':'12','width':'10','depth':'0.3333333333333333','sections':'1','yield':'0.6','waste':'10'}.items():
                        form.locator(f'[name="{name}"]').fill(value)
                    press(form.locator('button[type="submit"]'))
                    expect(results).to_contain_text('74')
                    for box in page.locator('#field-toolkit-form button,#field-toolkit-form .field,#field-toolkit-selector').evaluate_all('els=>els.map(el=>({width:el.getBoundingClientRect().width,height:el.getBoundingClientRect().height}))'):
                        assert box['width']>=44 and box['height']>=44,(width,theme,box)
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme)
                    press(page.locator('#field-toolkit-tab-radio'))
                    expect(page.locator('#field-toolkit-context')).to_be_visible()
                    expect(selector).to_have_value('antenna')
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:
            browser.close()


if __name__ == '__main__':
    main()
