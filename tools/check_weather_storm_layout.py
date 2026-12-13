#!/usr/bin/env python3
"""Isolated Storm UI with synthetic API fixtures; no actual receiver or inbox."""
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
                page.on('dialog',lambda dialog:dialog.accept())
                page.set_content(html,wait_until='domcontentloaded')
                page.evaluate('''() => {
                    document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-weather'));
                    const row={station_id:1,source_kind:'ECOWITT_GATEWAY_REPORTED',source_device:'FIXTURE',recording_session_id:2,observed_at_utc:'2026-12-13T15:55:00Z',temperature_c:35,humidity_pct:15,wind_speed_mps:10,pressure_hpa:1000};
                    window.calls=[];window.OpenRFCore={requestJSON:async(url,opts)=>{const body=opts.body?JSON.parse(opts.body):null;calls.push([url,body]);
                        if(url==='/api/weather/status')return {stations:[{id:1,name:'Synthetic station'}],server_time_utc:'2026-12-13T16:00:00Z',recording:{running:true,station_id:1,session_id:2,started_at_utc:'2026-12-13T12:00:00Z'}};
                        if(url.startsWith('/api/weather/readings?'))return {readings:[{...row,observed_at_utc:'2026-12-13T12:55:00Z',pressure_hpa:1004},row]};
                        if(url==='/api/weather/serial/ports')return {ports:['ttyACM0']};
                        if(url==='/api/hardware/hazard/read'){if(!body.confirm||body.kind!=='lightning'||body.port!=='ttyACM0')throw Error('Incorrect authorization');return {protocol:'openrf.hazard.serial.v1',kind:'lightning',source:'USB_SNAPSHOT',hardware_id:'FIXTURE',measurements:{event:'strike_reported',distance_km:12},captured_at_utc:'2026-12-13T15:59:00Z',received_at_utc:'2026-12-13T16:00:00Z',freshness:'DEVICE_TIME_UNVERIFIED'};}
                        if(url==='/api/automation/notifications'){if(!body.confirmed||body.action!=='create_notice')throw Error('Incorrect confirmation');return {};}
                        throw Error('Unexpected API '+url);
                    }};
                }''')
                for name in ('weather.js','weather-storm.js'):
                    page.add_script_tag(content=(ROOT/name).read_text())
                def field(name):return page.locator('#weather-storm-'+name)
                def press(loc):loc.tap() if touch else loc.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("t=>{if(t==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=t;}",theme)
                    press(page.locator('#weather-tab-storm'));expect(page.locator('#weather-panel-storm')).to_be_visible();expect(field('save')).to_be_disabled()
                    press(field('stations'));field('station').select_option('1');press(field('check'));expect(field('report')).to_contain_text('Pressure change -4.0 hPa');expect(field('warning')).to_contain_text('disabled');expect(field('save')).to_be_disabled()
                    field('enabled').check();press(field('check'));expect(field('warning')).to_contain_text('Pressure drop threshold met');expect(field('warning')).to_contain_text('Combined temperature');press(field('save'));expect(field('status')).to_contain_text('Operator notice saved');expect(field('save')).to_be_disabled()
                    press(field('ports'));field('port').select_option('ttyACM0');press(field('lightning'));expect(field('status')).to_contain_text('confirm one read');field('consent').check();press(field('lightning'));expect(field('lightning-result')).to_contain_text('12.0 km');expect(field('consent')).not_to_be_checked()
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,theme)
                    press(page.locator('#weather-tab-dashboard'));expect(field('report')).to_have_text('No analysis performed.');expect(field('enabled')).not_to_be_checked()
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()


if __name__=='__main__':main()
