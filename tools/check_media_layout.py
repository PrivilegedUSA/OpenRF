#!/usr/bin/env python3
"""Isolated media UI check with synthetic local WAV files; no server or network."""
import argparse
import io
from pathlib import Path
import re
import wave
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'


def main():
    from playwright.sync_api import sync_playwright, expect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium')
    parser.add_argument('--video', type=Path, help='Optional synthetic local video fixture')
    args = parser.parse_args()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT / 'index.html').read_text(), flags=re.S | re.I)
    html = html.replace('</head>', '<style>' + '\n'.join((ROOT / n).read_text() for n in ('app.css', 'appearance-colors.css')) + '</style></head>', 1)
    data = io.BytesIO()
    with wave.open(data, 'wb') as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(8000)
        stream.writeframes(b'\0\0' * 80000)
    with TemporaryDirectory() as temp, sync_playwright() as pw:
        payload = [str(Path(temp)/n) for n in ('one.wav','two.wav')]
        for file in payload:
            Path(file).write_bytes(data.getvalue())
        browser = pw.chromium.launch(executable_path=args.chromium, args=['--mute-audio'])
        try:
            for w, h, touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page = browser.new_page(viewport={'width':w,'height':h}, has_touch=touch, accept_downloads=True)
                page.route('**/*', lambda route: route.abort())
                page.set_content(html)
                page.evaluate("document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-field-toolkit')); window.OpenRFCore={requestJSON:()=>{throw Error('unexpected request')}}")
                for name in ('field-calculations.js','field-toolkit.js','field-media.js'):
                    page.add_script_tag(content=(ROOT/name).read_text())
                def press(id):
                    target=page.locator('#'+id)
                    target.tap() if touch else target.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate("t=>{document.documentElement.dataset.openrfTheme=t;}",theme)
                    press('field-toolkit-tab-media')
                    expect(page.locator('#field-toolkit-media')).to_be_visible()
                    expect(page.locator('#field-toolkit-specialized')).to_be_hidden()
                    page.locator('#field-media-files').set_input_files(payload)
                    expect(page.locator('#field-media-count')).to_have_text('2 tracks · 2 available')
                    page.locator('#field-media-queue').select_option('1')
                    press('field-media-up')
                    expect(page.locator('#field-media-queue option').first).to_have_text('two.wav')
                    press('field-media-play')
                    page.wait_for_function("!document.getElementById('field-media-player').paused && document.getElementById('field-media-player').readyState>=2")
                    page.evaluate('OpenRFMediaPriority.pause()')
                    page.wait_for_function("document.getElementById('field-media-player').paused")
                    page.evaluate("document.getElementById('field-media-player').currentTime=3")
                    with page.expect_download() as download:
                        press('field-media-export')
                    saved=download.value.path().read_bytes()
                    import json
                    assert json.loads(saved)['tracks'][0]['seconds'] >= 2.9
                    press('field-media-clear')
                    page.locator('#field-media-import').set_input_files({'name':'playlist.json','mimeType':'application/json','buffer':saved})
                    expect(page.locator('#field-media-count')).to_have_text('2 tracks · 0 available')
                    page.locator('#field-media-files').set_input_files(payload)
                    expect(page.locator('#field-media-count')).to_have_text('2 tracks · 2 available')
                    page.locator('#field-media-queue').select_option('0')
                    press('field-media-play')
                    page.wait_for_function("!document.getElementById('field-media-player').paused && document.getElementById('field-media-player').currentTime>=2.9")
                    press('field-toolkit-tab-radio')
                    page.wait_for_function("document.getElementById('field-media-player').paused")
                    expect(page.locator('#field-toolkit-media')).to_be_hidden()
                    press('field-toolkit-tab-media')
                    assert page.evaluate("document.getElementById('field-toolkit-media').scrollWidth <= document.getElementById('field-toolkit-media').clientWidth+2")
                    press('field-media-clear')
                    print(f'PASS {w}x{h} touch={touch} {theme}',flush=True)
                if args.video:
                    page.locator('#field-media-files').set_input_files(str(args.video))
                    press('field-media-play')
                    page.wait_for_function("!document.getElementById('field-media-player').paused && document.getElementById('field-media-player').videoWidth>0")
                    press('field-media-clear')
                    print(f'PASS local video {w}x{h} touch={touch}',flush=True)
                page.close()
        finally:
            browser.close()


if __name__ == '__main__':
    main()
