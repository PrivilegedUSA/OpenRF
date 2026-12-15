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
    html = html.replace('<!-- OWNER_SESSION_LINK -->','<details class="header-account-menu"><summary aria-label="My Account">●</summary></details>')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
        try:
            for w,h in ((1920,1080),(1280,800),(1192,720),(1024,600),(900,700),(390,700)):
                page=browser.new_page(viewport={'width':w,'height':h},has_touch=w<=1280)
                page.route('**/*',lambda r:r.abort())
                page.set_content(html)
                page.evaluate("document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-community'))")
                page.evaluate('''window.OpenRFCore={requestJSON:async()=>({state:'running',pairing:{session_id:'fixture',community:{enabled:true,counts:{posts:2,comments:1,reactions:2,messages:0,reports:0},posts:[{id:'1',author_name:'Example participant',created_at:'2026-12-15T01:00:00Z',text:'<script>literal text</script>',reactions:{like:2},comments:[{author_name:'Example reply',text:'Comment'}]},{id:'2',author_name:'Other participant',created_at:'2026-12-14T01:00:00Z',text:'Another post'}],photos:[],polls:[]}}})}''')
                page.add_script_tag(content=(ROOT/'community-management.js').read_text())
                page.locator('#community-refresh').click()
                expect(page.locator('.community-post')).to_have_count(2)
                expect(page.locator('.community-post-body').first).to_have_text('<script>literal text</script>')
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate('t=>document.documentElement.dataset.openrfTheme=t',theme)
                    assert page.evaluate('''()=>{const r=s=>document.querySelector(s).getBoundingClientRect(),a=r('.topbar'),b=r('.header-center'),c=r('.header-actions');return Math.abs((a.left+a.right-b.left-b.right)/2)<2 && (b.right<=c.left+1 || b.bottom<=c.top+1) && c.right<=a.right+1}'''), (w,theme,'header overlap or center')
                    assert page.evaluate('''()=>{const [a,b]=document.querySelectorAll('.community-post');return b.getBoundingClientRect().top-a.getBoundingClientRect().bottom>=12}''')
                    page.locator('#community-manage-tab').click()
                    expect(page.locator('#community-feed-view')).to_be_hidden()
                    assert page.evaluate('''()=>{const cards=[...document.querySelectorAll('#community-manage-view > .panel')];return cards.length===5&&cards.every((c,i)=>!i||c.getBoundingClientRect().top-cards[i-1].getBoundingClientRect().bottom>=12)}''')
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    page.locator('#community-feed-tab').click()
                    expect(page.locator('.community-post').first).to_be_visible()
                    print(f'PASS {w}x{h} {theme}',flush=True)
                page.close()
        finally:
            browser.close()

if __name__=='__main__':main()
