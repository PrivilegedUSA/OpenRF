#!/usr/bin/env python3
"""Isolated inventory UI regression; synthetic API only, no live records."""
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
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, args=['--no-sandbox'])
        try:
            for width, height, touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page = browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                page.route('**/*',lambda route:route.abort())
                page.on('dialog',lambda dialog:dialog.accept())
                page.set_content(html,wait_until='domcontentloaded')
                page.evaluate('''() => {document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-field-toolkit'));let items=[];let id=0;window.OpenRFCore={requestJSON:async(url,opts)=>{if(url!=='/api/field/supplies')throw Error('Unexpected API');let reminders; if(opts.method==='POST'){const b=JSON.parse(opts.body);if(b.action==='create'){const {action,confirmed,...rest}=b;items.unshift({...rest,id:++id,revision:1,expiration_state:'later',maintenance_state:'not_set'});}else if(b.action==='update'){const {action,confirmed,...rest}=b;items=items.map(i=>i.id===b.id?{...i,...rest,revision:i.revision+1}:i);}else if(b.action==='delete'){items=items.filter(i=>i.id!==b.id);}else if(b.action==='check_reminders'){reminders={delivered:1,pending_inbox_full:0};}}return {items:structuredClone(items),categories:['Food','Water','Custom'],today:'2026-12-13',limit:1000,reminders};}};}''')
                for name in ('field-calculations.js','field-toolkit.js','field-inventory.js'):
                    page.add_script_tag(content=(ROOT/name).read_text())
                def press(locator):
                    locator.tap() if touch else locator.click()
                def field(name):return page.locator('#field-inventory-'+name)
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate('theme=>{if(theme===\'classic\')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}',theme)
                    press(page.locator('#field-toolkit-tab-inventory'))
                    expect(page.locator('#field-toolkit-inventory')).to_be_visible()
                    expect(page.locator('#field-toolkit-specialized')).to_be_hidden()
                    press(field('refresh'));expect(field('status')).to_contain_text('0 / 1000')
                    field('name').fill('Fixture water');field('category').fill('Water');field('quantity').fill('2');field('unit').fill('galUS')
                    press(field('save'));expect(field('list')).to_contain_text('Fixture water')
                    press(field('list').get_by_role('button',name='Edit'));field('quantity').fill('3');press(field('save'));expect(field('list')).to_contain_text('3 galUS')
                    field('search').fill('missing');expect(field('list')).to_contain_text('No matching');field('search').fill('')
                    field('filter').select_option('Food');expect(field('list')).to_contain_text('No matching');field('filter').select_option('')
                    press(field('reminders'));expect(field('status')).to_contain_text('1 new inbox notices')
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme)
                    press(field('list').get_by_role('button',name='Copy to Water planning (L)'));expect(page.locator('#field-toolkit-specialized')).to_be_visible();assert abs(float(page.locator('#field-toolkit-form input[name=stock]').input_value())-11.356235352)<1e-9
                    expect(field('list')).to_be_empty()
                    press(page.locator('#field-toolkit-tab-inventory'));press(field('refresh'));expect(field('list')).to_contain_text('Fixture water');press(field('list').get_by_role('button',name='Delete'));expect(field('list')).to_contain_text('No matching')
                    press(page.locator('#field-toolkit-tab-radio'))
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()


if __name__=='__main__':main()
