#!/usr/bin/env python3
"""Isolated group-call fixture; no real media transport."""
import argparse
import re
from check_local_voice_layout import ROOT, FIXTURE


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
            for width,height,touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page = browser.new_page(viewport={'width':width,'height':height},has_touch=touch)
                page.route('**/*',lambda route:route.abort())
                page.set_content(html, wait_until='domcontentloaded')
                page.evaluate("document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-hardware'))")
                page.add_script_tag(content=(ROOT/'hardware-tabs.js').read_text())
                page.evaluate("OpenRFHardwareTabs.open('radios')")
                page.evaluate(FIXTURE)
                page.evaluate("""() => {Object.defineProperty(HTMLMediaElement.prototype,'srcObject',{configurable:true,writable:true,value:null});HTMLMediaElement.prototype.play=async()=>{fixture.play++};HTMLMediaElement.prototype.pause=()=>{};}""")
                page.add_script_tag(content=(ROOT/'local-voice.js').read_text())
                def el(id): return page.locator('#local-room-'+id)
                def click(locator): locator.tap() if touch else locator.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("theme=>{if(theme==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}",theme)
                    expect(el('join')).to_be_disabled();click(el('generate'));assert len(el('code').input_value())==32
                    click(el('consent'));click(el('video'));click(el('join'));expect(el('status')).to_contain_text('Room prepared')
                    assert page.evaluate('fixture.options.video.width.max===480 && fixture.options.video.frameRate.max===10 && fixture.tracks.slice(-2).every(t=>!t.enabled)')
                    expect(el('2-answer')).to_be_disabled();expect(page.locator('#local-voice-offer')).to_be_disabled()
                    for slot in (2,3):
                        click(el(f'{slot}-offer'));expect(el(f'{slot}-output')).not_to_have_value('');assert page.evaluate('fixture.tracks.slice(-2).every(t=>!t.enabled)')
                        response=page.evaluate("slot=>{const e=JSON.parse(document.getElementById('local-room-'+slot+'-output').value);return JSON.stringify({...e,from:slot,to:1,description:{type:'answer',sdp:fixture.videoSdp}})}",slot)
                        bad=page.evaluate("s=>JSON.stringify({...JSON.parse(s),nonce:'f'.repeat(32)})",response)
                        el(f'{slot}-input').fill(bad);click(el(f'{slot}-apply'));expect(el(f'{slot}-apply')).to_be_enabled()
                        el(f'{slot}-input').fill(response);click(el(f'{slot}-apply'));page.evaluate('fixture.peers.at(-1).connect()');expect(el('mic')).to_be_enabled();click(el('mic'));click(el('camera'));click(el(f'{slot}-listen'));click(el(f'{slot}-view'));expect(el(f'{slot}-video')).to_be_visible()
                    click(el('3-remove'));assert page.evaluate('fixture.tracks.slice(-2).every(t=>!t.enabled)&&fixture.peers.at(-1).closed');assert page.evaluate('fixture.peers.slice(-2).filter(p=>!p.closed).length===1')
                    click(el('leave'));assert page.evaluate('fixture.tracks.slice(-2).every(t=>t.stopped)&&fixture.peers.every(p=>p.closed)');expect(el('code')).to_have_value('')
                    click(el('generate'));el('self').select_option('3');click(el('consent'));click(el('join'));expect(el('status')).to_contain_text('Room prepared');expect(el('1-offer')).to_be_disabled()
                    offer=page.evaluate("""()=>JSON.stringify({v:1,room:document.getElementById('local-room-code').value,from:1,to:3,video:false,nonce:'a'.repeat(32),description:{type:'offer',sdp:fixture.sdp}})""")
                    el('1-input').fill(offer);click(el('1-answer'));expect(el('1-output')).not_to_have_value('');page.evaluate("OpenRFHardwareTabs.open('dashboard')");expect(el('status')).to_contain_text('cleared');assert page.evaluate('fixture.tracks.at(-1).stopped');page.evaluate("OpenRFHardwareTabs.open('radios')")
                    el('self').select_option('1');click(el('generate'));click(el('consent'));page.evaluate('fixture.delay=true');click(el('join'));expect(el('status')).to_contain_text('Requesting media');click(el('leave'));page.evaluate('fixture.release();fixture.delay=false');page.wait_for_function('fixture.tracks.at(-1).stopped')
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),'document overflow'
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:
            browser.close()

if __name__=='__main__':main()
