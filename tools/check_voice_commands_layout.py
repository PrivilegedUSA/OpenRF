#!/usr/bin/env python3
"""Isolated reviewed-command UI fixture, no real voices or device gauges."""
import argparse
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]/'openrf/static'
FIXTURE=r'''() => {
 window.fixture={calls:[],voices:[{lang:'en-US',localService:false}],utterances:[],cancels:0,delay:false,resolve:null};
 window.showPage=(page,options)=>{fixture.calls.push([page,options]);document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-'+page));};
 Object.defineProperty(window,'speechSynthesis',{configurable:true,value:{speaking:false,pending:false,getVoices:()=>fixture.voices,speak(u){fixture.utterances.push(u);this.speaking=true;},cancel(){fixture.cancels++;this.speaking=false;}}});
 window.SpeechSynthesisUtterance=class {constructor(text){this.text=text;}};
 window.fetch=async (url,options)=>{if(url!=='/api/device/power'||options.method!=='GET')throw Error('unexpected request');fixture.calls.push([url,options.method]);const response={ok:true,json:async()=>({source:'linux-sysfs-power-supply',battery:{batteries:[{capacity_percent:42}]}})};return fixture.delay?new Promise(resolve=>fixture.resolve=()=>resolve(response)):response;};
}'''

def main():
    from playwright.sync_api import sync_playwright, expect
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--chromium');parser.add_argument('--quick',action='store_true');args=parser.parse_args()
    html=re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '',(ROOT/'index.html').read_text(),flags=re.S|re.I)
    html=html.replace('</head>','<style>'+'\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>',1)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
        try:
            configs=((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True))
            for w,h,touch in (configs[:1] if args.quick else configs):
                page=browser.new_page(viewport={'width':w,'height':h},has_touch=touch);page.route('**/*',lambda r:r.abort());page.set_content(html,wait_until='domcontentloaded')
                page.evaluate("document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-hardware'))")
                page.add_script_tag(content=(ROOT/'hardware-tabs.js').read_text());page.evaluate("OpenRFHardwareTabs.open('radios')")
                page.evaluate(FIXTURE);page.add_script_tag(content=(ROOT/'frontend-core.js').read_text());page.add_script_tag(content=(ROOT/'offline-speech.js').read_text())
                def el(id):return page.locator('#offline-speech-'+id)
                def click(id):el(id).tap() if touch else el(id).click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("t=>{if(t==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=t;fixture.calls=[];fixture.utterances=[];fixture.voices=[{lang:'en-US',localService:false}];}",theme)
                    expect(el('confirm-command')).to_be_disabled();el('command').fill('send message');click('preview-command');expect(el('command-preview')).to_contain_text('Unsupported');expect(el('confirm-command')).to_be_disabled()
                    el('command').fill('open map');click('preview-command');el('command').fill('open weather');expect(el('confirm-command')).to_be_disabled();assert page.evaluate('fixture.calls.length===0')
                    el('command').fill('battery status');click('preview-command');assert page.evaluate('fixture.calls.length===0');click('confirm-command');expect(el('command-response')).to_contain_text('42 percent');expect(el('confirm-command')).to_be_disabled()
                    click('speak-response');expect(el('tts-status')).to_contain_text('No browser-reported local');assert page.evaluate('fixture.utterances.length===0')
                    page.evaluate("fixture.voices.push({lang:'en-GB',localService:true})");click('speak-response');assert page.evaluate("fixture.utterances.length===1&&fixture.utterances[0].voice.localService===true&&fixture.utterances[0].text.includes('42 percent')");expect(el('stop-response')).to_be_enabled();click('stop-response');expect(el('tts-status')).to_have_text('Speech stopped.')
                    page.evaluate('fixture.delay=true');click('preview-command');click('confirm-command');page.wait_for_function('fixture.resolve!==null');page.evaluate("OpenRFHardwareTabs.open('dashboard')");expect(el('command')).to_have_value('');page.evaluate("fixture.resolve();fixture.resolve=null;fixture.delay=false;OpenRFHardwareTabs.open('radios')");expect(el('command-response')).to_have_text('No response.')
                    el('command').fill('open map');click('preview-command');click('confirm-command');assert page.evaluate("fixture.calls.at(-1)[0]==='map'&&fixture.calls.at(-1)[1].autoLocate===false");expect(el('command')).to_have_value('');page.evaluate("document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-hardware'))")
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
                    print(f'PASS {w}x{h} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()

if __name__=='__main__':main()
