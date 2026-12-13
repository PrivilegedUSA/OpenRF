#!/usr/bin/env python3
"""Isolated NOAA radio UI exercise with synthetic responses only, no RF or live warnings."""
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
                page.route('**/*',lambda route:route.abort())
                page.on('dialog',lambda dialog:dialog.accept())
                page.set_content(html,wait_until='domcontentloaded')
                page.evaluate('''() => {
                    document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-weather'));
                    window.fixtureCalls=[];let record=null;
                    window.OpenRFCore={requestJSON:async(url,opts)=>{
                        const b=opts.body?JSON.parse(opts.body):null;window.fixtureCalls.push([url,b]);
                        if(url==='/api/radio/start'){if(b.mode!=='nfm'||b.duration_seconds!==15)throw Error('Unexpected capture');record={id:'a'.repeat(16),settings:{frequency_mhz:b.frequency_mhz,mode:b.mode},state:'READY',finished_at_utc:'2026-12-13T16:05:00Z'};return {radio:record};}
                        if(url==='/api/radio/status')return {current:record,running:false,rtl_fm_available:true};
                        if(url==='/api/weather/same/analyze'){if(b.id!==record.id||b.confirmed!==true||b.counties[0]!=='006005')throw Error('Unexpected analysis');return {fresh_sample:true,headers:[{test:true,event:'RWT',event_name:'Required Weekly Test',originator:'WXR',sender:'KFIX/NWS',repeats:3,locations:['006005'],matched:true,issued_utc:'2026-12-13T16:00:00Z',expires_utc:'2026-12-13T16:15:00Z',active:true,notice:'not_eligible',header:'SYNTHETIC TEST FIXTURE'}]};}
                        throw Error('Unexpected API '+url);
                    }};
                }''')
                for name in ('weather.js','weather-same.js'):
                    page.add_script_tag(content=(ROOT/name).read_text())
                def press(locator):
                    locator.tap() if touch else locator.click()
                def field(name):return page.locator('#weather-same-'+name)
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("theme=>{if(theme==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}",theme)
                    press(page.locator('#weather-tab-same'));expect(page.locator('#weather-panel-same')).to_be_visible()
                    expect(field('analyze')).to_be_disabled();expect(field('frequency')).to_have_value('162.400') if theme=='classic' else None
                    field('frequency').select_option('162.550');press(field('start'));expect(field('status')).to_contain_text('RECORDED SAMPLE',timeout=5000)
                    expect(field('audio')).to_be_visible();field('counties').fill('6005');press(field('analyze'));expect(field('analysis-status')).to_contain_text('six-digit')
                    field('counties').fill('006005');press(field('analyze'));expect(field('results')).to_contain_text('TEST / DEMO CODE');expect(field('results')).to_contain_text('not an all-clear');expect(field('results')).to_contain_text('not eligible')
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme)
                    press(page.locator('#weather-tab-dashboard'));expect(field('results')).to_be_empty();expect(field('counties')).to_have_value('');expect(field('audio')).to_be_hidden()
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()


if __name__=='__main__':main()
