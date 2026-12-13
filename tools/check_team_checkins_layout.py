#!/usr/bin/env python3
"""Isolated UI and map adapter checks with fictional team reports, no network."""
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
    html = html.replace('</head>', '<style>' + '\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css')) + '</style></head>', 1)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chromium, args=['--no-sandbox'])
        try:
            for width, height, touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page = browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                page.route('**/*',lambda route:route.abort())
                page.set_content(html, wait_until='domcontentloaded')
                page.evaluate("""()=>{document.body.classList.add('map-workspace');document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-map'));document.getElementById('map-survey-panel').hidden=false;}""")
                page.add_script_tag(content='''window.sources={};window.layers={};window.focused=null;window.mapFixture={getSource:k=>sources[k],addSource:(k,v)=>sources[k]={data:v.data,setData(d){this.data=d;}},removeSource:k=>delete sources[k],getLayer:k=>layers[k],addLayer:v=>layers[v.id]=v,removeLayer:k=>delete layers[k]};window.OpenRFTeamMapBridge={redraw:()=>window.OpenRFTeamMap?.vector(mapFixture),open:(lon,lat)=>{focused=[lon,lat];return true;}};''')
                page.add_script_tag(content=(ROOT/'team-checkins.js').read_text())
                def el(name): return page.locator('#team-map-'+name)
                def click(locator): locator.tap() if touch else locator.click()
                def fill(alias, kind, age=0):
                    el('kind').select_option(kind);el('alias').fill(alias);el('lat').fill('12.34');el('lon').fill('23.45');el('accuracy').fill('7')
                    if age: el('time').fill(page.evaluate('age=>new Date(Date.now()-age).toISOString().replace(/\\.\\d{3}Z$/,"Z")',age))
                    else: click(el('now'))
                    click(el('consent'));click(el('form').locator('button[type=submit]'))
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("theme=>{if(theme==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}",theme)
                    expect(el('rows')).to_contain_text('No current reports');fill('Fictional A','checkin');expect(el('rows')).to_contain_text('recent report');expect(el('rows')).to_contain_text('Reported accuracy 7 m');expect(el('consent')).not_to_be_checked()
                    click(el('visible'));assert page.evaluate("sources['team-checkin-data'].data.features.length===1")
                    fill('Fictional meeting point','waypoint',360000);expect(el('rows')).to_contain_text('last known');assert page.evaluate("sources['team-checkin-data'].data.features.length===2")
                    click(el('rows').get_by_role('button',name='Center Fictional A'));assert page.evaluate('focused[0]===23.45&&focused[1]===12.34')
                    assert page.evaluate("""()=>{const node=document.createElement('div');OpenRFTeamMap.raster(node,{center:[0,0],zoom:5},200,200,()=>[100,100]);return node.querySelectorAll('circle').length===2;}""")
                    click(el('rows').get_by_role('button',name='Remove Fictional A'));expect(el('rows')).not_to_contain_text('Fictional A')
                    page.evaluate("OpenRFTeamMap.leave('weather')");expect(el('rows')).to_contain_text('No current reports');expect(el('visible')).not_to_be_checked();assert page.evaluate("!sources['team-checkin-data']")
                    fill('Fictional B','checkin');page.evaluate("Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'));delete document.hidden;");expect(el('rows')).to_contain_text('No current reports')
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),'document overflow'
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:
            browser.close()


if __name__=='__main__':main()
