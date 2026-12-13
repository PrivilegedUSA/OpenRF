#!/usr/bin/env python3
"""Isolated tide UI with synthetic NOAA fixtures; no live data or network."""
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
    html = html.replace('</head>', '<style>'+'\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>', 1)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
        try:
            for width,height,touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page=browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                page.route('**/*',lambda route:route.abort())
                page.set_content(html,wait_until='domcontentloaded')
                page.evaluate('''() => {
                    document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-weather'));
                    const pack={station:'9414290',year:2027,name:'Synthetic station',state:'CA',latitude:37.8,longitude:-122.4,favorite:false,datum:'MLLW',event_count:3,hourly_count:8760,first_event:'2027-01-01 03:00',last_event:'2027-12-31 22:00',fetched_utc:'2026-12-13T00:00:00Z',expired:false};
                    window.calls=[];window.OpenRFCore={requestJSON:async(url,opts)=>{const body=opts.body?JSON.parse(opts.body):null;calls.push([url,body]);
                        if(url==='/api/weather/tides/packs'){if(body&&body.action==='download'&&!body.confirmed)throw Error('Confirmation missing');if(body&&body.action==='favorite')pack.favorite=body.favorite;return {packs:[pack]};}
                        if(url.startsWith('/api/weather/tides/day?'))return {pack,date:'2027-01-01',events:[['2027-01-01 03:00',.5,'L'],['2027-01-01 09:00',2.1,'H']],hourly:Array.from({length:24},(_,i)=>['2027-01-01 '+String(i).padStart(2,'0')+':00',i/12,null])};
                        throw Error('Unexpected API '+url);
                    }};
                    window.OpenRFTideMapBridge={redraw:()=>{},focus:()=>true};
                }''')
                for name in ('field-calculations.js','weather.js','weather-tides.js'):
                    page.add_script_tag(content=(ROOT/name).read_text())
                def field(name):return page.locator('#weather-tides-'+name)
                def press(loc):loc.tap() if touch else loc.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("t=>{if(t==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=t;}",theme)
                    press(page.locator('#weather-tab-tides'));expect(page.locator('#weather-panel-tides')).to_be_visible()
                    field('confirm').uncheck();press(field('download'));expect(field('status')).to_contain_text('Confirm')
                    field('id').fill('9414290');field('year').fill('2027');field('hourly').check();field('confirm').check();press(field('download'));expect(field('status')).to_contain_text('Pack saved');expect(field('confirm')).not_to_be_checked()
                    press(field('show'));expect(field('results')).to_contain_text('09:00 UTC');expect(field('results')).to_contain_text('2.10 m');expect(field('curve').locator('svg')).to_be_visible();expect(field('astro')).to_contain_text('Moon')
                    press(field('favorite'));expect(field('status')).to_contain_text('updated');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme)
                    press(page.locator('#weather-tab-dashboard'))
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()

if __name__=='__main__':main()
