#!/usr/bin/env python3
"""Isolated calculator browser acceptance using generated markup and local assets."""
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
                    press(page.locator('#field-toolkit-tab-calculator'))
                    expect(page.locator('#field-toolkit-calculator')).to_be_visible()
                    expect(page.locator('#field-toolkit-specialized')).to_be_hidden()
                    expect(page.locator('#field-toolkit-context')).to_be_hidden()
                    expect(page.locator('#radio-terrain-panel')).to_be_hidden()
                    result=page.locator('#field-calculator-result')
                    press(page.locator('[data-calculator-key="clear"]'))
                    for key in ('1','/','2','+','1','/','4'):
                        press(page.locator(f'[data-calculator-key="{key}"]'))
                    press(page.locator('.field-calculator-equals'))
                    expect(result).to_have_text('Result: 0.75 · Approximate fraction: 3/4')
                    details=page.locator('.field-calculator-scientific')
                    if not details.evaluate('el=>el.open'):
                        press(details.locator('summary'))
                    page.locator('#field-calculator-angle').select_option('rad')
                    expr=page.locator('#field-calculator-expression');expr.fill('sin(pi/2)');expr.press('Enter')
                    expect(result).to_have_text('Result: 1')
                    expr.fill('1/0');expr.press('Enter');expect(result).to_contain_text('Cannot divide by zero')
                    for box in page.locator('.field-calculator-keypad button').evaluate_all('els=>els.map(el=>({width:el.getBoundingClientRect().width,height:el.getBoundingClientRect().height}))'):
                        assert box['width']>=44 and box['height']>=44,(width,theme,box)
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme)
                    press(page.locator('#field-toolkit-tab-conversions'))
                    expect(page.locator('#field-toolkit-conversions')).to_be_visible()
                    expect(page.locator('#field-toolkit-calculator')).to_be_hidden()
                    expect(page.locator('#field-toolkit-context')).to_be_hidden()
                    expect(page.locator('#radio-terrain-panel')).to_be_hidden()
                    category=page.locator('#field-conversion-category')
                    amount=page.locator('#field-conversion-value')
                    source=page.locator('#field-conversion-from')
                    target=page.locator('#field-conversion-to')
                    converted=page.locator('#field-conversion-result')
                    category.select_option('volume');source.select_option('galUS');target.select_option('L');amount.fill('1')
                    expect(converted).to_have_text('Result: 3.785411784 — Liter (L)')
                    press(page.locator('#field-conversion-swap'))
                    expect(source).to_have_value('L');expect(target).to_have_value('galUS')
                    expect(converted).to_contain_text('0.264172052358')
                    category.select_option('temperature');source.select_option('F');target.select_option('C');amount.fill('-40')
                    expect(converted).to_have_text('Result: -40 — Celsius (°C)')
                    amount.fill('-500');expect(converted).to_contain_text('below absolute zero')
                    press(page.locator('#field-conversion-clear'));expect(converted).to_have_text('Enter an amount.')
                    for box in page.locator('#field-conversion-form button,#field-conversion-form .field').evaluate_all('els=>els.map(el=>({width:el.getBoundingClientRect().width,height:el.getBoundingClientRect().height}))'):
                        assert box['width']>=44 and box['height']>=44,(width,theme,box)
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme)
                    press(page.locator('#field-toolkit-tab-camping'))
                    expect(page.locator('#field-toolkit-context')).to_be_hidden()
                    expect(page.locator('#radio-terrain-panel')).to_be_hidden()
                    expect(page.locator('#field-toolkit-specialized')).to_be_visible()
                    selector=page.locator('#field-toolkit-selector')
                    form=page.locator('#field-toolkit-form')
                    results=page.locator('#field-toolkit-results')
                    selector.select_option('camp-water')
                    for name,value in {'people':'2','days':'3','rate':'4','reserve':'25','stock':'20'}.items():
                        form.locator(f'[name="{name}"]').fill(value)
                    press(form.locator('button[type="submit"]'))
                    expect(results).to_contain_text('30 L');expect(results).to_contain_text('10 L')
                    form.locator('[name="people"]').fill('0');expect(results).to_contain_text('Inputs changed')
                    press(form.locator('button[type="submit"]'));expect(results).to_contain_text('People must be between')
                    for tool in ('camp-food','camp-endurance','camp-stove','camp-travel','camp-pace','camp-energy','battery','solar','camp-chill','camp-heat'):
                        selector.select_option(tool)
                        expect(results.locator('.field-toolkit-result').first).to_be_visible()
                        expect(results.locator('.field-toolkit-error')).to_have_count(0)
                    selector.select_option('camp-fuel')
                    mode=form.locator('[name="mode"]')
                    if mode.input_value().startswith('Metric'):mode.select_option('US (mi, mpg, gal)')
                    mode.select_option('Metric (km, L/100 km, L)')
                    expect(form.locator('[name="distance"]')).to_have_value('')
                    expect(results).to_contain_text('Units changed')
                    for name,value in {'distance':'200','efficiency':'8','stock':'10','reserve':'25'}.items():
                        form.locator(f'[name="{name}"]').fill(value)
                    press(form.locator('button[type="submit"]'));expect(results).to_contain_text('20 L')
                    for box in page.locator('#field-toolkit-form button,#field-toolkit-form .field,#field-toolkit-selector').evaluate_all('els=>els.map(el=>({width:el.getBoundingClientRect().width,height:el.getBoundingClientRect().height}))'):
                        assert box['width']>=44 and box['height']>=44,(width,theme,box)
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme)
                    press(page.locator('#field-toolkit-tab-radio'))
                    expect(page.locator('#field-toolkit-conversions')).to_be_hidden()
                    expect(page.locator('#field-toolkit-specialized')).to_be_visible()
                    expect(page.locator('#field-toolkit-calculator')).to_be_hidden()
                    expect(page.locator('#field-toolkit-context')).to_be_visible()
                    expect(page.locator('#field-toolkit-selector')).to_have_value('antenna')
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:
            browser.close()


if __name__ == '__main__':
    main()
