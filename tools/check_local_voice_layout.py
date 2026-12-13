#!/usr/bin/env python3
"""Isolated voice UI lifecycle checks; synthetic media and peer, no actual packets."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'
FIXTURE = r'''() => {
  Object.defineProperty(window,'isSecureContext',{configurable:true,value:true});
  window.fixture={tracks:[],peers:[],delay:false,release:null,play:0};
  const sdp=['v=0','o=- 123 1 IN IP4 127.0.0.1','s=-','t=0 0','m=audio 9 UDP/TLS/RTP/SAVPF 111','c=IN IP4 0.0.0.0','a=rtcp:9 IN IP4 0.0.0.0','a=rtcp-mux','a=fingerprint:sha-256 '+Array(32).fill('AA').join(':'),'a=ice-ufrag:abc','a=ice-pwd:abcdefgh12345678','a=candidate:1 1 udp 123 192.168.1.2 50001 typ host','a=sendrecv'].join('\r\n')+'\r\n';
  window.fixture.sdp=sdp;
  const videoSdp=sdp.replace('m=audio','a=group:BUNDLE 0 1\r\nm=audio').replace('a=sendrecv','a=mid:0\r\na=sendrecv')+['m=video 9 UDP/TLS/RTP/SAVPF 96','c=IN IP4 0.0.0.0','a=mid:1','a=rtcp-mux','a=fingerprint:sha-256 '+Array(32).fill('AA').join(':'),'a=sendrecv'].join('\r\n')+'\r\n';
  fixture.videoSdp=videoSdp;
  const createMedia=opts=>{const tracks=(opts.video?['audio','video']:['audio']).map(kind=>({kind,enabled:true,stopped:false,stop(){this.stopped=true},addEventListener(){}}));fixture.tracks.push(...tracks);return {getTracks:()=>tracks,getAudioTracks:()=>tracks.filter(t=>t.kind==='audio'),getVideoTracks:()=>tracks.filter(t=>t.kind==='video')};};
  Object.defineProperty(navigator,'mediaDevices',{configurable:true,value:{getUserMedia:async opts=>{fixture.options=opts;if(fixture.delay)return new Promise(resolve=>fixture.release=()=>resolve(createMedia(opts)));return createMedia(opts);}}});
  window.RTCPeerConnection=class extends EventTarget {
    constructor(config){super();if(config.iceServers.length)throw Error('relay not permitted');this.iceGatheringState='complete';this.connectionState='new';fixture.peers.push(this);}
    addTrack(track){if(track.kind==='video')this.video=true;} async createOffer(){return {type:'offer',sdp:this.video?videoSdp:sdp}} async createAnswer(){return {type:'answer',sdp:this.video?videoSdp:sdp}}
    async setLocalDescription(d){this.localDescription=d;}
    async setRemoteDescription(d){this.remoteDescription=d;}
    close(){this.closed=true;}
    connect(){this.connectionState='connected';this.ontrack({track:{kind:'audio'}});if(this.video)this.ontrack({track:{kind:'video'}});this.onconnectionstatechange();}
  };
  window.MediaStream=class{};for(const id of ['audio','preview','remote-video']){const media=document.getElementById('local-voice-'+id);Object.defineProperty(media,'srcObject',{writable:true,value:null});media.play=async()=>{fixture.play++;};media.pause=()=>{};}
}'''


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
                page.add_script_tag(content=(ROOT/'local-voice.js').read_text())
                def el(id): return page.locator('#local-voice-'+id)
                def click(locator): locator.tap() if touch else locator.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("theme=>{if(theme==='classic')delete document.documentElement.dataset.openrfTheme;else document.documentElement.dataset.openrfTheme=theme;}",theme)
                    expect(el('offer')).to_be_disabled();click(el('consent'));el('input').fill('invalid');click(el('answer'));expect(el('status')).to_contain_text('Paste a complete');assert page.evaluate('fixture.peers.length===0||fixture.peers.every(p=>p.closed)')
                    click(el('offer'));expect(el('output')).not_to_have_value('');assert page.evaluate('fixture.tracks.at(-1).enabled===false');expect(el('mic')).to_be_disabled()
                    desc=page.evaluate("JSON.stringify({type:'answer',sdp:fixture.sdp})");el('input').fill(desc);click(el('apply'));expect(el('status')).to_contain_text('Connecting directly')
                    page.evaluate('fixture.peers.at(-1).connect()');expect(el('status')).to_contain_text('Connected (peer identity');click(el('mic'));assert page.evaluate('fixture.tracks.at(-1).enabled');click(el('listen'));assert page.evaluate('fixture.play>0');click(el('mic'));assert page.evaluate('!fixture.tracks.at(-1).enabled');click(el('hangup'));assert page.evaluate('fixture.tracks.at(-1).stopped && fixture.peers.at(-1).closed');expect(el('output')).to_have_value('');expect(el('consent')).not_to_be_checked()
                    click(el('consent'));el('input').fill(page.evaluate("JSON.stringify({type:'offer',sdp:fixture.sdp})"));click(el('answer'));expect(el('output')).not_to_have_value('');page.evaluate("OpenRFHardwareTabs.open('dashboard')");expect(el('status')).to_contain_text('cleared');assert page.evaluate('fixture.tracks.at(-1).stopped');page.evaluate("OpenRFHardwareTabs.open('radios')")
                    page.evaluate('fixture.delay=true');click(el('consent'));click(el('offer'));expect(el('status')).to_contain_text('Requesting microphone');click(el('hangup'));page.evaluate('fixture.release();fixture.delay=false');page.wait_for_function('fixture.tracks.at(-1).stopped');expect(el('consent')).not_to_be_checked()
                    # Video opt-in; incompatible offers must be rejected before requesting capture.
                    click(el('consent'));click(el('video-consent'));el('input').fill(page.evaluate("JSON.stringify({type:'offer',sdp:fixture.sdp})"));click(el('answer'));expect(el('status')).to_contain_text('Expected one encrypted');assert page.evaluate('fixture.options.video===false')
                    click(el('offer'));expect(el('output')).not_to_have_value('');assert page.evaluate('fixture.options.video.width.max===640 && fixture.options.video.frameRate.max===15 && fixture.tracks.slice(-2).every(t=>!t.enabled)')
                    el('input').fill(page.evaluate("JSON.stringify({type:'answer',sdp:fixture.videoSdp})"));click(el('apply'));page.evaluate('fixture.peers.at(-1).connect()');expect(el('camera')).to_be_enabled();expect(el('remote-video')).to_be_hidden();click(el('camera'));expect(el('preview')).to_be_visible();assert page.evaluate('fixture.tracks.at(-1).enabled');click(el('view'));expect(el('remote-video')).to_be_visible();click(el('camera'));expect(el('preview')).to_be_hidden();assert page.evaluate('!fixture.tracks.at(-1).enabled');click(el('hangup'));expect(el('remote-video')).to_be_hidden();assert page.evaluate('fixture.tracks.slice(-2).every(t=>t.stopped)')
                    click(el('consent'));click(el('video-consent'));page.evaluate('fixture.delay=true');click(el('offer'));expect(el('status')).to_contain_text('camera permission');click(el('hangup'));page.evaluate('fixture.release();fixture.delay=false');page.wait_for_function('fixture.tracks.slice(-2).every(t=>t.stopped)');expect(el('video-consent')).not_to_be_checked()
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),'document overflow'
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:
            browser.close()

if __name__=='__main__':main()
