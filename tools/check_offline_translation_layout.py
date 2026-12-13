#!/usr/bin/env python3
"""Isolated translation interface exercise; fixture responses, no installed engine."""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'


def main():
    from playwright.sync_api import expect, sync_playwright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT/'index.html').read_text(), flags=re.S|re.I)
    html = html.replace('</head>', '<style>'+'\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>', 1)
    count = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chromium, args=['--no-sandbox'])
        try:
            for w, h, touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page = browser.new_page(viewport={'width':w,'height':h}, has_touch=touch)
                page.route('**/*', lambda r:r.abort())
                page.set_content(html, wait_until='domcontentloaded')
                page.evaluate("document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-hardware'))")
                page.add_script_tag(content=(ROOT/'hardware-tabs.js').read_text())
                page.evaluate("OpenRFHardwareTabs.open('radios')")
                page.evaluate('''() => {window.calls=[]; window.OpenRFCore={request:async (url,options)=>{if(url!=='/api/device/offline-translation')throw Error('unexpected request');calls.push(options.method);if(options.method==='GET')return {ok:true,json:async()=>({state:'configured'})};let b=JSON.parse(options.body);return {ok:true,json:async()=>({text:'Hola (fixture)',source:b.source,target:b.target})};}};}''')
                page.add_script_tag(content=(ROOT/'offline-translation.js').read_text())
                def el(id): return page.locator('#offline-translation-'+id)
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("t=>{if(t==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=t;calls.length=0;}",theme)
                    el('clear').click(); el('phrase').select_option('0'); expect(el('phrase-result')).to_contain_text('Necesito ayuda.'); assert page.evaluate('calls.length===0')
                    el('check').click(); expect(el('engine')).to_contain_text('Executable configured'); el('input').fill('Hello'); expect(el('run')).to_be_disabled(); el('consent').check(); el('run').click(); expect(el('result')).to_have_value('Hola (fixture)'); expect(el('consent')).not_to_be_checked()
                    el('large').check(); assert float(el('result').evaluate("e=>parseFloat(getComputedStyle(e).fontSize)"))>=20
                    el('input').fill('Changed'); expect(el('result')).to_have_value(''); expect(el('run')).to_be_disabled(); page.locator('#offline-speech-text').evaluate("e=>e.value='Reviewed sample'");el('transcript').click();expect(el('input')).to_have_value('Reviewed sample');expect(el('run')).to_be_disabled()
                    page.evaluate("document.getElementById('page-hardware').classList.remove('active')");expect(el('input')).to_have_value('');expect(el('phrase-result')).to_have_text('');page.evaluate("document.getElementById('page-hardware').classList.add('active')")
                    assert page.evaluate('calls.join(",")==="GET,POST"')
                    count+=1;print(f'PASS {w}x{h} touch={touch} {theme}',flush=True)
                page.close()
        finally:
            browser.close()
    print(f'PASS {count} isolated combinations')


if __name__=='__main__': main()
