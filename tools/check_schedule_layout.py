#!/usr/bin/env python3
"""Isolated schedule UI check using synthetic API responses, no actual alarms."""
import argparse
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]/'openrf/static'

def main():
    from playwright.sync_api import sync_playwright, expect
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--chromium');args=parser.parse_args()
    html=re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>','',(ROOT/'index.html').read_text(),flags=re.S|re.I)
    html=html.replace('</head>','<style>'+'\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>',1)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
        try:
            for width,height,touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page=browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                page.route('**/*',lambda r:r.abort());page.on('dialog',lambda d:d.accept());page.set_content(html,wait_until='domcontentloaded')
                page.evaluate('''()=>{document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-field-toolkit'));let items=[],id=0,enabled=false;window.OpenRFCore={requestJSON:async(url,opts)=>{if(url!=='/api/field/schedule')throw Error('unexpected API');if(opts.method==='POST'){const b=JSON.parse(opts.body);if(!b.confirmed)throw Error('confirmation missing');if(b.action==='create')items.push({id:++id,revision:1,title:b.title,kind:b.kind,start_utc:b.start,repeat:b.repeat,notify:b.notify,next_due:b.notify?b.start:null,completed:0});else if(b.action==='timer')items.push({id:++id,revision:1,title:b.title,kind:'timer',start_utc:'2026-12-13T17:30:00Z',next_due:'2026-12-13T17:30:00Z',repeat:'none',notify:1});else if(b.action==='delete')items=items.filter(i=>i.id!==b.id);else if(b.action==='complete')items=items.map(i=>i.id===b.id?{...i,completed:1,next_due:null}:i);else if(b.action==='inventory')enabled=b.enabled;}return {items:structuredClone(items),limit:500,now_utc:'2026-12-13T16:00:00Z',settings:{inventory_enabled:enabled,inventory_checked:null},monitor:{running:true,error:false,last_checked_utc:'2026-12-13T16:00:00Z'}};}};}''')
                for name in ('field-calculations.js','field-toolkit.js','field-schedule.js'):page.add_script_tag(content=(ROOT/name).read_text())
                def field(name):return page.locator('#field-schedule-'+name)
                def press(loc):loc.tap() if touch else loc.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("theme=>{if(theme==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}",theme)
                    press(page.locator('#field-toolkit-tab-schedule'));expect(page.locator('#field-toolkit-specialized')).to_be_hidden();press(field('refresh'));expect(field('status')).to_contain_text('0 / 500')
                    field('title').fill('Camp task');field('kind').select_option('task');field('start').fill('2026-12-14T17:00');field('notify').check();press(field('form').get_by_role('button',name='Save entry'));expect(field('list')).to_contain_text('Camp task');expect(field('list')).to_contain_text('Armed')
                    field('date').fill('2026-12-13');field('view').select_option('month');expect(field('calendar').locator('button')).to_have_count(31);field('view').select_option('week');expect(field('calendar').locator('button')).to_have_count(7);field('view').select_option('agenda')
                    press(field('list').get_by_role('button',name='Complete task'));expect(field('list')).to_contain_text('Completed');field('timer-name').fill('Camp stove');press(field('timer-form').get_by_role('button',name='Start local timer'));expect(field('list')).to_contain_text('Camp stove');press(field('inventory-on'));expect(field('inventory-status')).to_contain_text('enabled');press(field('inventory-off'));expect(field('inventory-status')).to_contain_text('disabled');press(field('watch-start'));page.wait_for_timeout(350);press(field('watch-stop'));assert field('stopwatch').inner_text()!='0.0 s';press(field('watch-reset'));expect(field('stopwatch')).to_have_text('0.0 s')
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme)
                    press(page.locator('#field-toolkit-tab-radio'));expect(field('list')).to_be_empty();press(page.locator('#field-toolkit-tab-schedule'));press(field('refresh'));expect(field('list')).to_contain_text('Camp task')
                    for _ in range(2):press(field('list').get_by_role('button',name='Delete').first)
                    expect(field('list')).to_contain_text('No entries');press(page.locator('#field-toolkit-tab-radio'));print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()

if __name__=='__main__':main()
