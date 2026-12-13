#!/usr/bin/env python3
"""Isolated saved-sweep comparison UI; synthetic fixture API, no receiver."""
import argparse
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
                page = browser.new_page(viewport={'width': width, 'height': height}, has_touch=touch, accept_downloads=True)
                page.route('**/*', lambda route: route.abort())
                page.set_content(html, wait_until='domcontentloaded')
                page.evaluate('''() => {
                  document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-spectrum'));
                  const ids=['1234567890abcdef','1234567890abcdee'];
                  const captures=ids.map((id,i)=>({id,state:'COMPLETE',started_at_utc:`2026-11-13T0${8+i}:00:00Z`,finished_at_utc:`2026-11-13T0${8+i}:00:10Z`,settings:{start_mhz:88,stop_mhz:89,step_khz:100,duration_seconds:10},summary:{frames:2,accepted_rows:2,reported_bins:10}}));
                  window.badGrid=false;
                  window.OpenRFCore={requestJSON:async url=>{if(url==='/api/sdr/captures')return {captures};throw Error('Unexpected fixture request '+url);},request:async url=>{
                    const id=ids.find(x=>url===`/api/sdr/captures/${x}.csv`);if(!id)throw Error('Unexpected fixture request '+url);
                    const current=id===ids[1], vals=current?'-60,-90,-80,-70,-78':'-90,-60,-90,-60,-80';
                    const offset=window.badGrid&&current?10000:0;
                    return {ok:true,text:async()=>[0,1].map(i=>`2026-11-13, 08:00:0${i}, ${88000000+offset}, ${88500000+offset}, 100000, 1, ${vals}`).join('\\n')};
                  }};
                }''')
                for name in ('spectrum-analysis.js','spectrum.js','sdr-history.js'):
                    page.add_script_tag(content=(ROOT/name).read_text())
                def click(locator):
                    locator.tap() if touch else locator.click()
                def el(name):
                    return page.locator('#sdr-anomaly-'+name)
                click(el('details').locator('summary'))
                expect(el('baseline').locator('option')).to_have_count(3)
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate('theme=>{if(theme===\'classic\')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}',theme)
                    el('baseline').select_option('1234567890abcdef')
                    el('current').select_option('1234567890abcdee')
                    el('conditions').fill('Fixture only, same setup')
                    el('level').fill('-75'); el('change').fill('10')
                    el('confirmed').check(); click(el('run'))
                    expect(el('status')).to_contain_text('1 crossed above, 1 crossed below, 1 increased, 1 decreased')
                    expect(el('rows').locator('tr')).to_have_count(4)
                    expect(el('export')).to_be_enabled()
                    with page.expect_download() as download:
                        click(el('export'))
                    import json
                    report=json.loads(download.value.path().read_text())
                    assert report['provenance']=='RECORDED_NOT_LIVE' and len(report['rows'])==5
                    page.evaluate('window.badGrid=true'); click(el('run'))
                    expect(el('status')).to_contain_text('frequency grids differ')
                    expect(el('export')).to_be_disabled()
                    expect(el('rows').locator('tr')).to_have_count(0)
                    page.evaluate('window.badGrid=false'); click(el('clear'))
                    expect(el('conditions')).to_have_value('')
                    expect(el('confirmed')).not_to_be_checked()
                    assert page.evaluate('''() => document.documentElement.scrollWidth <= innerWidth + 2'''), 'Document overflow'
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:
            browser.close()


if __name__ == '__main__':
    main()
