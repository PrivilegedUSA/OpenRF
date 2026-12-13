#!/usr/bin/env python3
"""Isolated bearing panel and map overlay contracts using synthetic exercise data."""
import argparse
import json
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
        browser = p.chromium.launch(executable_path=args.chromium, args=['--no-sandbox'])
        try:
            for width, height, touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page = browser.new_page(viewport={'width':width,'height':height},has_touch=touch,accept_downloads=True)
                page.route('**/*',lambda route:route.abort())
                page.set_content(html,wait_until='domcontentloaded')
                page.evaluate('''() => {
                  document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-spectrum'));
                  window.sources=new Map();window.layers=new Map();window.mapStub={getSource:id=>sources.get(id),addSource:(id,v)=>sources.set(id,{...v,setData(data){this.data=data;}}),removeSource:id=>sources.delete(id),getLayer:id=>layers.get(id),addLayer:l=>layers.set(l.id,l),removeLayer:id=>layers.delete(id)};
                  window.OpenRFBearingBridge={redraw:()=>window.OpenRFBearingMap?.vector(mapStub),open:()=>true};
                }''')
                page.add_script_tag(content=(ROOT/'rf-bearing.js').read_text())
                def el(name): return page.locator('#rf-bearing-'+name)
                def click(locator): locator.tap() if touch else locator.click()
                click(el('panel').locator('summary'))
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("theme=>{if(theme==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}",theme)
                    el('authorized').check()
                    for lat,lon,heading in [('0','0','90'),('-0.003','0.003','0')]:
                        for k,v in {'latitude':lat,'longitude':lon,'heading':heading,'offset':'0','uncertainty':'5','accuracy':'2','frequency':'146.5','utc':'2026-12-13T00:00:00Z'}.items():el(k).fill(v)
                        click(el('add'))
                    expect(el('rows').locator('tr')).to_have_count(2)
                    el('extent').fill('1000');click(el('run'));expect(el('status')).to_contain_text('Conditional overlap')
                    click(el('show'))
                    assert page.evaluate("sources.get('rf-bearing-data').data.features.some(f=>f.properties.kind==='overlap') && layers.size===3")
                    assert page.evaluate('''()=>{const parent=document.createElement('div');OpenRFBearingMap.raster(parent,{center:[0,0],zoom:10},800,600,(lon,lat)=>[131072+lon*728,131072-lat*728]);return parent.querySelectorAll('polygon').length===1&&parent.querySelectorAll('circle').length===2&&parent.querySelectorAll('polyline').length===3;}''')
                    with page.expect_download() as dl:click(el('export'))
                    assert json.loads(dl.value.path().read_text())['status']=='CONDITIONAL_OVERLAP'
                    click(el('clear'));expect(el('rows').locator('tr')).to_have_count(0);expect(el('authorized')).not_to_be_checked();expect(el('latitude')).to_have_value('');expect(el('export')).to_be_disabled();assert page.evaluate('sources.size===0&&layers.size===0')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 2'), 'Document overflow'
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()


if __name__=='__main__':main()
