#!/usr/bin/env python3
"""Isolated synthetic API fixture, not authenticated end-to-end browser acceptance."""
import argparse
import re
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]/'openrf/static'

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--chromium');args=parser.parse_args()
    html=re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>','',(ROOT/'index.html').read_text(),flags=re.S|re.I)
    html=html.replace('</head>','<style>'+'\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>',1)
    fixture="""window.confirm=()=>true;window.rows=[];window.OpenRFCore={requestJSON:async(path,opts)=>{if(path!=='/api/radio/ham-logbook')throw Error('wrong route');if(opts.method==='POST'){const b=JSON.parse(opts.body);if(b.action==='create')rows.unshift({id:rows.length+1,revision:1,kind:b.kind,content:b.content});if(b.action==='delete')rows=rows.filter(i=>i.id!==b.id);if(b.action==='update'){const i=rows.find(i=>i.id===b.id);i.content=b.content;i.revision++;}}return {kind:'HAM_LOCAL_LOGBOOK',items:structuredClone(rows),limit:1000,adif:'fixture'};}};"""
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
        try:
            for width,height,touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page=browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                page.route('**/*',lambda r:r.abort());page.set_content(html,wait_until='domcontentloaded')
                page.evaluate("()=>document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-hamradio'))")
                for script in (fixture,(ROOT/'ham-tabs.js').read_text(),(ROOT/'ham-logbook.js').read_text()):page.add_script_tag(content=script)
                def el(name):return page.locator('#hamlog-'+name)
                def click(l):l.tap() if touch else l.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("t=>{document.documentElement.dataset.openrfTheme=t;rows=[];}",theme)
                    click(page.locator('#ham-tab-logbook'));click(el('refresh'));expect(el('status')).to_contain_text('0 / 1000')
                    for k,v in dict(call='TEST1',date='20261213',time='0345',freq='146.52',mode='FM').items():el('field-'+k).fill(v)
                    click(el('confirm'));click(el('form').get_by_role('button',name='Save record'));expect(el('list')).to_contain_text('TEST1')
                    click(el('list').get_by_role('button',name='Edit'));el('field-comment').fill('Edited');click(el('confirm'));click(el('form').get_by_role('button',name='Save record'));expect(el('list')).to_contain_text('Edited')
                    el('kind').select_option('message');expect(el('field-message')).to_be_visible();el('field-message').fill('Private fixture')
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
                    click(page.locator('#ham-tab-console'));expect(el('list')).to_be_empty();expect(el('kind')).to_have_value('qso');expect(el('field-call')).to_have_value('')
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()

if __name__=='__main__':main()
