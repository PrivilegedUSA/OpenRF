#!/usr/bin/env python3
"""Isolated Medical ID editor layout/consent checks, no personal data or HTTP."""
import argparse
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]/'openrf/static'


def main():
    from playwright.sync_api import sync_playwright, expect
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--chromium'); args=parser.parse_args()
    html=re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>','',(ROOT/'index.html').read_text(),flags=re.S|re.I)
    html=html.replace('</head>','<style>'+'\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>',1)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
        try:
            for width,height,touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page=browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                page.route('**/*',lambda r:r.abort());page.on('dialog',lambda d:d.accept());page.set_content(html,wait_until='domcontentloaded')
                page.evaluate('''()=>{document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-field-toolkit'));let state={revision:0,enabled:false,fields:{}};window.OpenRFCore={requestJSON:async(url,opts)=>{if(url!=='/api/field/medical-id')throw Error('unexpected API');if(opts.method==='POST'){const b=JSON.parse(opts.body);if(!b.confirmed||b.revision!==state.revision)throw Error('confirmation missing');if(b.action==='save')state={revision:state.revision+1,enabled:b.enabled,fields:b.fields};else state={revision:state.revision+1,enabled:false,fields:b.action==='delete'?{}:state.fields};}return structuredClone(state);}};}''')
                for name in ('field-calculations.js','field-toolkit.js','medical-id.js'):page.add_script_tag(content=(ROOT/name).read_text())
                def field(name): return page.locator('#medical-id-'+name)
                def press(loc): loc.tap() if touch else loc.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("theme=>{if(theme==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}",theme)
                    press(page.locator('#field-toolkit-tab-medical-id'));expect(field('form')).to_be_hidden();press(field('refresh'));expect(field('status')).to_contain_text('disabled');expect(field('value-name')).to_be_disabled()
                    field('select-name').check();field('value-name').fill('Synthetic example');field('select-other').check();field('value-other').fill('Do not save');field('select-other').uncheck();expect(field('value-other')).to_have_value('');field('enabled').check();press(field('form').get_by_role('button',name='Save selected fields'));expect(field('status')).to_contain_text('ENABLED');expect(field('public-link')).to_be_visible()
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme)
                    press(page.locator('#field-toolkit-tab-radio'));expect(field('value-name')).to_have_value('');expect(field('form')).to_be_hidden();press(page.locator('#field-toolkit-tab-medical-id'));press(field('refresh'));expect(field('value-name')).to_have_value('Synthetic example');press(field('disable'));expect(field('public-link')).to_be_hidden();expect(field('print')).to_be_visible();press(field('delete'));expect(field('value-name')).to_have_value('');expect(field('links')).to_be_hidden();press(page.locator('#field-toolkit-tab-radio'));print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()

if __name__=='__main__':main()
