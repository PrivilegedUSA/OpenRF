#!/usr/bin/env python3
"""Isolated aircraft-only UI checks with synthetic sample and map adapters."""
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
                page.route('**/*',lambda route:route.abort());page.set_content(html,wait_until='domcontentloaded')
                page.evaluate("() => document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-scanner'))")
                page.add_script_tag(content='''window.fixture=true;window.sources={};window.layers={};window.mapFixture={getSource:k=>sources[k],addSource:(k,v)=>sources[k]={data:v.data,setData(d){this.data=d;}},removeSource:k=>delete sources[k],getLayer:k=>layers[k],addLayer:v=>layers[v.id]=v,removeLayer:k=>delete layers[k]};window.OpenRFDroneBridge={sample:async()=>{if(fixture===null)throw Error('fixture failure');return {schema:1,source:'BLUEZ_REMOTE_ID_SAMPLE',freshness:'UNVERIFIED_CACHED_PROPERTIES_POSSIBLE',retrieved_at_utc:new Date().toISOString(),aircraft_location_reports:fixture?[{latitude:12.3,longitude:-23.4,geodetic_altitude_m:200,barometric_altitude_m:null,ground_track_deg:220,ground_speed_mps:12,seconds_into_hour:123.4}]:[]}},redraw:()=>window.OpenRFDroneSample?.vector(mapFixture),open:()=>true};''')
                page.add_script_tag(content=(ROOT/'drone-remote-id.js').read_text())
                def el(name):return page.locator('#rid-'+name)
                def click(locator):locator.tap() if touch else locator.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("theme=>{if(theme==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}",theme)
                    expect(el('scan')).to_be_disabled();click(el('confirm'));page.evaluate('fixture=true');click(el('scan'));expect(el('status')).to_contain_text('1 distinct aircraft location report');expect(el('rows')).to_contain_text('200 m (ellipsoid)');click(el('show'))
                    assert page.evaluate("sources['rid-aircraft-data'].data.features.length===1")
                    page.evaluate("()=>{const node=document.createElement('div');OpenRFDroneSample.raster(node,{center:[-23.4,12.3],zoom:5},200,200,()=>[100,100]);if(node.querySelectorAll('circle').length!==1)throw Error('missing raster point');}")
                    click(el('clear'));expect(el('rows')).to_be_empty();assert page.evaluate("!sources['rid-aircraft-data']")
                    click(el('confirm'));page.evaluate('fixture=false');click(el('scan'));expect(el('status')).to_contain_text('0 distinct');expect(el('show')).to_be_disabled()
                    page.evaluate('fixture=null');click(el('scan'));expect(el('status')).to_contain_text('fixture failure');page.evaluate("OpenRFDroneSample.leave('weather')");expect(el('scan')).to_be_disabled()
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),'document overflow'
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()


if __name__=='__main__':main()
