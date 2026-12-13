#!/usr/bin/env python3
"""Isolated speech UI fixture; no actual recognition or microphone."""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'
FIXTURE = r'''() => {
  Object.defineProperty(window,'isSecureContext',{configurable:true,value:true});
  window.fixture={tracks:[],requests:[],delay:false,release:null,delayResult:false,releaseResult:null};
  const media=()=>{const t={stopped:false,stop(){this.stopped=true},addEventListener(){}};fixture.tracks.push(t);return {getTracks:()=>[t],getAudioTracks:()=>[t]};};
  Object.defineProperty(navigator,'mediaDevices',{configurable:true,value:{getUserMedia:async()=>fixture.delay?new Promise(resolve=>fixture.release=()=>resolve(media())):media()}});
  const node=()=>({connect(){},disconnect(){}});
  window.AudioContext=class {constructor(){this.sampleRate=48000;this.destination=node();}async resume(){}async close(){this.closed=true;}createMediaStreamSource(){return node();}createScriptProcessor(){return fixture.processor=node();}createGain(){return {...node(),gain:{value:1}};}};
  fixture.feed=()=>{for(let i=0;i<4;i++)fixture.processor.onaudioprocess({inputBuffer:{getChannelData:()=>new Float32Array(4096).fill(.25)}});};
  window.fetch=async(url,opts)=>{if(url!=='/api/device/offline-speech')throw Error('Unexpected request');fixture.requests.push(opts.method);if(opts.method==='GET')return {ok:true,json:async()=>({state:'configured'})};const payload=JSON.parse(opts.body);if(!payload.consent||atob(payload.pcm16_base64).length<8000)throw Error('Invalid sample');const response={ok:true,json:async()=>({text:'Synthetic transcript only'})};return fixture.delayResult?new Promise(resolve=>fixture.releaseResult=()=>resolve(response)):response;};
}'''


def main():
    from playwright.sync_api import sync_playwright, expect
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--chromium');args=parser.parse_args()
    html=re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT/'index.html').read_text(), flags=re.S|re.I)
    html=html.replace('</head>','<style>'+'\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>',1)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
        try:
            for w,h,touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page=browser.new_page(viewport={'width':w,'height':h},has_touch=touch)
                page.route('**/*',lambda r:r.abort())
                page.set_content(html,wait_until='domcontentloaded')
                page.evaluate("document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-hardware'))")
                page.add_script_tag(content=(ROOT/'hardware-tabs.js').read_text());page.evaluate("OpenRFHardwareTabs.open('radios')")
                page.evaluate(FIXTURE);page.add_script_tag(content=(ROOT/'frontend-core.js').read_text());page.add_script_tag(content=(ROOT/'offline-speech.js').read_text())
                def el(id):return page.locator('#offline-speech-'+id)
                def click(loc):loc.tap() if touch else loc.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("t=>{if(t==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=t;}",theme)
                    expect(el('start')).to_be_disabled();click(el('check'));expect(el('engine')).to_contain_text('Configured');click(el('consent'));click(el('start'));expect(el('status')).to_contain_text('Recording');page.evaluate('fixture.feed()');click(el('stop'));expect(el('run')).to_be_enabled();assert page.evaluate('fixture.tracks.at(-1).stopped');click(el('run'));expect(el('text')).to_have_value('Synthetic transcript only');expect(el('start')).to_be_disabled()
                    # Leaving the tab discards all private displayed state.
                    page.evaluate("OpenRFHardwareTabs.open('dashboard')");expect(el('text')).to_have_value('');page.evaluate("OpenRFHardwareTabs.open('radios')")
                    click(el('check'));expect(el('engine')).to_contain_text('Configured');click(el('consent'));page.evaluate('fixture.delay=true');click(el('start'));expect(el('status')).to_contain_text('Requesting');page.wait_for_function('fixture.release!==null');click(el('clear'));page.evaluate('fixture.release();fixture.release=null;fixture.delay=false');page.wait_for_function('fixture.tracks.at(-1).stopped');expect(el('text')).to_have_value('')
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
                    print(f'PASS {w}x{h} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()

if __name__=='__main__':main()
