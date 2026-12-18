#!/usr/bin/env python3
"""Isolated responsive Community and shared header layout (synthetic data)."""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'

def main():
    from playwright.sync_api import sync_playwright, expect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT/'index.html').read_text(), flags=re.S|re.I)
    html = html.replace('</head>', '<style>'+'\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>', 1)
    # Same footprint as the authenticated account control; real markup tested separately.
    html = html.replace('<!-- OWNER_SESSION_LINK -->','<details class="header-account-menu"><summary aria-label="My Account"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="12" cy="6" r="5"/><path d="M2.5 23v-2.8a9.5 9.5 0 0 1 19 0V23z"/></svg></summary></details>')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
        try:
            for w,h in ((1920,1080),(1280,800),(1192,720),(1024,600),(900,700),(390,700)):
                page=browser.new_page(viewport={'width':w,'height':h},has_touch=w<=1280)
                page.route('**/*',lambda r:r.abort())
                page.set_content(html)
                page.evaluate("document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-community'))")
                page.evaluate('''window.OpenRFCore={requestJSON:async()=>({state:'running',mode:'pairing',transport:'https',listener_id:'fixture',url:'https://192.168.4.1:12345/',remaining_seconds:1450,certificate_sha256:Array(32).fill('AB').join(':'),pairing:{session_id:'fixture',participants:[{id:'fixture-id',name:'Example guest',enabled:true}],invitation:{code:'DEMO'.repeat(8),name:'Example guest',remaining_seconds:120},community:{enabled:true,counts:{posts:2,comments:1,reactions:2,messages:0,reports:0},posts:[{id:'1',author_name:'Example participant',created_at:'2026-12-15T01:00:00Z',text:'<script>literal text</script>',reactions:{like:2},comments:[{author_name:'Example reply',text:'Comment'}]},{id:'2',author_name:'Other participant',created_at:'2026-12-14T01:00:00Z',text:'Another post'}],photos:[],polls:[],events:[{id:"event1",title:"Trail walk",kind:"hike",start_utc:"2026-12-20T17:00+00:00",meeting:"Trailhead",details:"Bring water",cancelled:false,counts:{going:1,maybe:0,declined:0},route:{name:"Shared ridge walk",distance_m:2000,attribution:"Test source"},checkins_open:true,attendance:[{name:"Example participant",arrived_at:"2026-12-20T17:00:00Z",completed_at:null,access_active:true}]}]}}})}''')
                page.add_script_tag(content=(ROOT/'community-pairing.js').read_text())
                page.add_script_tag(content=(ROOT/'community-management.js').read_text())
                page.locator('#community-refresh').click()
                expect(page.locator('.community-post')).to_have_count(2)
                expect(page.locator('.community-post-body').first).to_have_text('<script>literal text</script>')
                expect(page.locator('#community-event-feed')).to_contain_text('Shared ridge walk')
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate('t=>document.documentElement.dataset.openrfTheme=t',theme)
                    assert page.evaluate('''()=>{const r=s=>document.querySelector(s).getBoundingClientRect(),a=r('.topbar'),b=r('.header-center'),c=r('.header-actions');return Math.abs((a.left+a.right-b.left-b.right)/2)<2 && (b.right<=c.left+1 || b.bottom<=c.top+1) && c.right<=a.right+1}'''), (w,theme,'header overlap or center')
                    assert page.evaluate('''()=>{const [a,b]=document.querySelectorAll('.community-post');return b.getBoundingClientRect().top-a.getBoundingClientRect().bottom>=12}''')
                    assert page.evaluate('''()=>{const a=document.querySelector('.header-account-menu summary'),s=a.querySelector('svg').getBoundingClientRect();return s.width===20&&s.height===20&&a.getBoundingClientRect().width>=44&&a.getBoundingClientRect().height>=44}''')
                    page.locator('#community-setup' if theme=='classic' else '#community-manage-tab').click()
                    expect(page.locator('#community-pair-list')).to_contain_text('Example guest')
                    expect(page.locator('#community-pair-code')).to_have_text('DEMO'*8)
                    expect(page.locator('#community-pair-stop')).to_be_visible()
                    assert page.evaluate('''()=>[...document.querySelectorAll('#community-pairing .btn')].filter(b=>b.offsetHeight).every(b=>b.offsetHeight>=44&&b.getBoundingClientRect().right<=innerWidth+1)'''), (w,theme,'pairing buttons')
                    expect(page.locator('#community-feed-view')).to_be_hidden()
                    expect(page.locator('#community-events')).to_contain_text('Voluntary attendance')
                    expect(page.locator('#community-events')).to_contain_text('Example participant')
                    assert page.evaluate('''()=>{const cards=[...document.querySelectorAll('#community-manage-view > .panel')];return cards.length===7&&cards[0].id==="community-pairing"&&cards.every((c,i)=>!i||c.getBoundingClientRect().top-cards[i-1].getBoundingClientRect().bottom>=12)}''')
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    page.locator('#community-feed-tab').click()
                    expect(page.locator('.community-post').first).to_be_visible()
                    expect(page.locator('#community-pair-code')).to_have_text('')
                    print(f'PASS {w}x{h} {theme}',flush=True)
                page.close()
        finally:
            browser.close()

if __name__=='__main__':main()
