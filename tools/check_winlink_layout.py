#!/usr/bin/env python3
"""Isolated Winlink workspace checks with a synthetic authenticated API fixture."""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'


def main():
    from playwright.sync_api import sync_playwright, expect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium'); args = parser.parse_args()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT/'index.html').read_text(), flags=re.S|re.I)
    html = html.replace('</head>', '<style>'+'\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>', 1)
    fixture = '''window.confirm=()=>true;window.rows=[];window.calls=[];window.OpenRFCore={requestJSON:async(path,options)=>{if(path!=='/api/radio/winlink')throw Error('unexpected path');if(options.method==='POST'){const b=JSON.parse(options.body);calls.push(b.action);if(b.action==='create'||b.action==='record_incoming'){rows.unshift({...b,id:calls.length,revision:1,state:b.action==='create'?'draft':'received_operator_reported',updated_at_utc:'2026-12-13T00:00:00Z'});}else{const i=rows.find(r=>r.id===b.id);if(b.action==='delete')rows=rows.filter(r=>r!==i);else if(b.action==='update')Object.assign(i,b,{revision:i.revision+1});else Object.assign(i,{state:{queue:'queued_not_sent',unqueue:'draft',handoff:'handed_off_unverified'}[b.action],revision:i.revision+1});}}return {kind:'WINLINK_LOCAL_MAIL',limit:200,pat_executable_found:false,items:structuredClone(rows)};}};'''
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
        try:
            for width,height,touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page=browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                page.route('**/*',lambda route:route.abort());page.set_content(html,wait_until='domcontentloaded')
                page.evaluate("() => document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-hamradio'))")
                page.add_script_tag(content=fixture)
                page.add_script_tag(content=(ROOT/'ham-tabs.js').read_text())
                page.add_script_tag(content=(ROOT/'winlink-mail.js').read_text())
                def el(name):return page.locator('#winlink-'+name)
                def click(locator):locator.tap() if touch else locator.click()
                def act(name):click(el('list').get_by_role('button',name=name,exact=True))
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("theme=>{if(theme==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;rows=[];calls=[];}",theme)
                    click(page.locator('#ham-tab-winlink'));click(el('refresh'));expect(el('status')).to_contain_text('0 / 200')
                    el('address').fill('TEST');el('subject').fill('<b>Fixture</b>');click(el('template'));expect(el('message')).to_have_value(re.compile('Next planned check-in'))
                    el('message').fill('Synthetic <img src=x onerror=alert(1)>');click(el('confirm'));click(el('form').get_by_role('button',name='Save local record'))
                    expect(el('list')).to_contain_text('<b>Fixture</b>');assert el('list').locator('img').count()==0
                    act('Edit');el('subject').fill('Edited');click(el('confirm'));click(el('form').get_by_role('button',name='Save local record'));expect(el('list')).to_contain_text('Edited')
                    act('Stage in local outbox');expect(el('list')).to_contain_text('Local outbox — not sent');click(el('list').get_by_text('Reviewed text for manual Pat copy'));expect(el('list').get_by_role('textbox',name='Reviewed message for manual copy')).to_have_value(re.compile('To: TEST'))
                    act('Return to drafts');act('Stage in local outbox');act('Record manual handoff');expect(el('list')).to_contain_text('delivery unverified');act('Delete local record');expect(el('list')).to_contain_text('No matching records')
                    el('type').select_option('record_incoming');el('address').fill('OTHER');el('subject').fill('Incoming');el('message').fill('Manual text');click(el('confirm'));click(el('form').get_by_role('button',name='Save local record'));expect(el('list')).to_contain_text('operator reported');assert el('list').get_by_role('button',name='Stage in local outbox').count()==0
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),'document overflow'
                    click(page.locator('#ham-tab-console'));expect(el('list')).to_be_empty();expect(el('message')).to_have_value('');print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()


if __name__=='__main__':main()
