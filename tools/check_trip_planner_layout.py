#!/usr/bin/env python3
"""Isolated trip planner UI check using synthetic local responses; no real contact data."""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'


def main():
    from playwright.sync_api import sync_playwright, expect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT/'index.html').read_text(), flags=re.S | re.I)
    css = '\n'.join((ROOT/name).read_text() for name in ('app.css','appearance-colors.css'))
    html = html.replace('</head>', '<style>'+css+'</style></head>', 1)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, args=['--no-sandbox'])
        try:
            for width,height,touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page = browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                page.route('**/*', lambda route:route.abort())
                page.on('dialog',lambda dialog:dialog.accept())
                page.set_content(html,wait_until='domcontentloaded')
                page.evaluate('''() => {document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-field-toolkit'));let plans=[],id=0;window.OpenRFCore={requestJSON:async(url,opts)=>{if(url!=='/api/field/trip-plans')throw Error('Unexpected API');if(opts.method==='POST'){const b=JSON.parse(opts.body);const {action,confirmed,...rest}=b;if(!confirmed)throw Error('Not confirmed');if(action==='create'){plans.unshift({...rest,id:++id,revision:1,state:'draft'});}else if(action==='update'){plans=plans.map(p=>p.id===b.id?{...p,...rest,revision:p.revision+1}:p);}else if(action==='delete'){plans=plans.filter(p=>p.id!==b.id);}else{plans=plans.map(p=>p.id!==b.id?p:{...p,revision:p.revision+1,...(action==='arm'?{state:'armed',next_checkin:'2026-12-13T17:00:00+00:00',checkin_overdue:true}:action==='checkin'?{last_checkin:'2026-12-13T17:20:00+00:00',last_location:b.location,checkin_overdue:false}:action==='complete'?{state:'completed'}:{state:'cancelled'})});}}return {plans:structuredClone(plans),limit:100,now_utc:'2026-12-13T17:20:00+00:00',monitor:{running:true,error:false,last_checked_utc:'2026-12-13T17:20:00+00:00'}};}};}''')
                for name in ('field-calculations.js','field-toolkit.js','field-trip-planner.js'):
                    page.add_script_tag(content=(ROOT/name).read_text())
                def press(locator):
                    locator.tap() if touch else locator.click()
                def field(name):return page.locator('#field-trip-'+name)
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("theme=>{if(theme==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}",theme)
                    press(page.locator('#field-toolkit-tab-trip-planner'))
                    expect(page.locator('#field-toolkit-trip-planner')).to_be_visible()
                    expect(page.locator('#field-toolkit-specialized')).to_be_hidden()
                    press(field('refresh'));expect(field('status')).to_contain_text('0 / 100')
                    for key,val in {'name':'Fixture trip','destination':'Camp','route':'Trail','contact':'Fixture contact','departure':'2026-12-13T16:00:00+00:00','expected_return':'2026-12-13T20:00:00+00:00'}.items():field(key).fill(val)
                    press(field('form').get_by_role('button',name='Save draft'));expect(field('list')).to_contain_text('Fixture trip')
                    press(field('list').get_by_role('button',name='Edit draft'));field('name').fill('Edited trip');press(field('form').get_by_role('button',name='Save changes'));expect(field('list')).to_contain_text('Edited trip')
                    press(field('list').get_by_role('button',name='Arm local monitoring'));expect(field('list')).to_contain_text('CHECK-IN OVERDUE')
                    field('list').get_by_role('textbox',name='Operator-reported location for Edited trip').fill('Manual camp')
                    press(field('list').get_by_role('button',name='Record check-in'));expect(field('list')).to_contain_text('Manual camp')
                    press(field('list').get_by_role('button',name='Prepare unsent message'));expect(field('draft')).to_have_value(re.compile('Manual camp'))
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme)
                    press(page.locator('#field-toolkit-tab-radio'));expect(field('list')).to_be_empty();expect(field('draft')).to_have_value('')
                    press(page.locator('#field-toolkit-tab-trip-planner'));press(field('refresh'));expect(field('list')).to_contain_text('Edited trip')
                    press(field('list').get_by_role('button',name='Confirm return'));expect(field('list')).to_contain_text('COMPLETED')
                    press(field('list').get_by_role('button',name='Delete plan'));expect(field('list')).to_contain_text('No saved plans')
                    press(page.locator('#field-toolkit-tab-radio'))
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()


if __name__=='__main__':main()
