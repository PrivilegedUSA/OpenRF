#!/usr/bin/env python3
"""Isolated offline camp album UI; no server or real external display."""
import argparse
import base64
import json
from pathlib import Path
import re
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'

def png(rgb):
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 8, 8, 8, 2, 0, 0, 0)) +
            chunk(b'tEXt', b'GPS\x00PRIVATE_LOCATION_FIXTURE') + chunk(b'IDAT', zlib.compress((b'\0' + bytes(rgb)*8)*8)) + chunk(b'IEND', b''))

def main():
    from playwright.sync_api import sync_playwright, expect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium')
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--single', action='store_true', help='Run only target touchscreen Classic')
    parser.add_argument('--video', type=Path, help='Optional short synthetic WebM clip')
    args = parser.parse_args()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT/'index.html').read_text(), flags=re.S|re.I)
    html = html.replace('</head>', '<style>'+'\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>',1)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium, args=['--mute-audio'])
        try:
            for w,h,touch in (((1280,800,True),) if args.single else ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True))):
                page=browser.new_page(viewport={'width':w,'height':h},has_touch=touch,accept_downloads=True)
                page.route('**/*',lambda r:r.abort())
                page.on('dialog',lambda d:d.accept())
                page.set_content(html)
                page.evaluate("document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-field-toolkit')); window.OpenRFCore={requestJSON:()=>{throw Error('unexpected request')}}")
                for script in ('field-calculations.js','field-toolkit.js','field-media.js','camp-album.js'):
                    page.add_script_tag(content=(ROOT/script).read_text())
                def press(id):
                    target=page.locator('#'+id)
                    target.tap() if touch else target.click()
                for theme in (('classic',) if args.single else ('classic','daylight','contrast','night-vision')):
                    page.evaluate('t=>document.documentElement.dataset.openrfTheme=t',theme)
                    press('field-toolkit-tab-media')
                    for i,rgb in enumerate(((255,0,0),(0,255,0))):
                        page.locator('#camp-album-files').set_input_files({'name':'private-location.png','mimeType':'image/png','buffer':png(rgb)})
                        expect(page.locator('#camp-album-approve')).to_be_enabled()
                        press('camp-album-approve')
                        expect(page.locator('#camp-album-count')).to_have_text(f'{i+1}/24 approved photos')
                    press('camp-album-next')
                    assert page.locator('#camp-album-list').input_value()=='0'
                    page.locator('#camp-album-interval').select_option('3')
                    press('camp-album-start')
                    if not args.quick:
                        expect(page.locator('#camp-album-list')).to_have_value('1',timeout=5000)
                    press('camp-album-stop')
                    with page.expect_download() as download:
                        press('camp-album-export')
                    saved=download.value.path().read_bytes(); data=json.loads(saved)
                    assert len(data['photos'])==2 and b'private-location' not in saved
                    for item in data['photos']:
                        decoded=base64.b64decode(item); assert decoded[:3]==b'\xff\xd8\xff' and b'PRIVATE_LOCATION_FIXTURE' not in decoded
                    press('camp-album-clear')
                    expect(page.locator('#camp-album-count')).to_have_text('0/24 approved photos')
                    page.locator('#camp-album-import').set_input_files({'name':'album.json','mimeType':'application/json','buffer':saved})
                    expect(page.locator('#camp-album-count')).to_have_text('2/24 approved photos')
                    page.locator('#camp-album-files').set_input_files({'name':'wrong.png','mimeType':'image/png','buffer':b'<svg/>'})
                    expect(page.locator('#camp-album-status')).to_contain_text('Photo rejected')
                    press('camp-album-next')
                    assert page.evaluate("document.getElementById('field-toolkit-media').scrollWidth <= document.getElementById('field-toolkit-media').clientWidth+2")
                    press('field-toolkit-tab-radio')
                    expect(page.locator('#camp-album-photo')).to_be_hidden()
                    assert page.locator('#camp-album-photo').get_attribute('src') is None
                    press('field-toolkit-tab-media')
                    press('camp-album-clear')
                    if args.video:
                        page.locator('#camp-album-video-file').set_input_files(str(args.video))
                        expect(page.locator('#camp-album-video')).to_be_visible()
                        page.locator('#camp-album-video').evaluate('v=>v.play()')
                        page.wait_for_function("!document.getElementById('camp-album-video').paused && document.getElementById('camp-album-video').videoWidth>0")
                        assert page.locator('#camp-album-video').evaluate('v=>v.muted')
                        press('camp-album-stop')
                        expect(page.locator('#camp-album-video')).to_be_hidden()
                    print(f'PASS {w}x{h} touch={touch} {theme}',flush=True)
                page.close()
        finally:
            browser.close()

if __name__=='__main__':
    main()
