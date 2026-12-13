#!/usr/bin/env python3
"""Isolated natural-building UI checks, using bundled assets and no network."""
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
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chromium)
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
                    press(page.locator('#field-toolkit-tab-natural-building'))
                    expect(page.locator('#field-toolkit-context')).to_be_hidden()
                    expect(page.locator('#radio-terrain-panel')).to_be_hidden()
                    form=page.locator('#field-toolkit-form');selector=page.locator('#field-toolkit-selector');results=page.locator('#field-toolkit-results')
                    expect(selector.locator('option')).to_have_count(6)
                    def fill(values):
                        for name,value in values.items():
                            form.locator(f'[name="{name}"]').fill(str(value))
                        press(form.locator('button[type="submit"]'))
                    ingredients={'soil':2,'sand':3,'fiber':0.1,'water':1}
                    selector.select_option('earth-ratio')
                    form.locator('[name="basis"]').select_option('L')
                    expect(form.locator('[name="soil"]')).to_have_value('')
                    expect(results).to_contain_text('Units changed')
                    fill({**ingredients,'total':51})
                    expect(results).to_contain_text('30 L')
                    for tool in ('adobe','ceb'):
                        selector.select_option('earth-'+tool)
                        fill({**ingredients,'blocks':100,'yield':12,'waste':10})
                        expect(results).to_contain_text('120 blocks')
                    for tool in ('cob','plaster'):
                        selector.select_option('earth-'+tool)
                        if form.locator('[name="unit"]').input_value()!='m':
                            form.locator('[name="unit"]').select_option('m')
                        fill({**ingredients,'length':4,'height':2,'openings':2,'depth':0.25,'yield':0.5,'waste':0})
                        expect(results).to_contain_text('1.5 m³')
                        fill({'yield':0})
                        expect(results).to_contain_text('yield must be between')
                        expect(results.locator('.field-toolkit-result')).to_have_count(0)
                    selector.select_option('earth-shrink')
                    fill({'fresh':100,'dry':90,'target':180})
                    expect(results).to_contain_text('200 mm')
                    for box in page.locator('#field-toolkit-form button,#field-toolkit-form .field,#field-toolkit-selector').evaluate_all('els=>els.map(el=>({width:el.getBoundingClientRect().width,height:el.getBoundingClientRect().height}))'):
                        assert box['width']>=44 and box['height']>=44,(width,theme,box)
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme)
                    press(page.locator('#field-toolkit-tab-construction'))
                    expect(selector.locator('option')).to_have_count(13)
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:
            browser.close()


if __name__ == '__main__':
    main()
