#!/usr/bin/env python3
"""Isolated movie-night browser check: local synthetic video and board fixtures only."""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'


def main():
    from playwright.sync_api import sync_playwright, expect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium')
    parser.add_argument('--video', required=True, type=Path)
    args = parser.parse_args()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT/'index.html').read_text(), flags=re.S|re.I)
    html = html.replace('</head>', '<style>'+'\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>', 1)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium, args=['--mute-audio'])
        try:
            for w,h,touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page=browser.new_page(viewport={'width':w,'height':h},has_touch=touch)
                page.route('**/*',lambda r:r.abort())
                page.set_content(html)
                page.evaluate('''()=>{document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-field-toolkit')); window.boardSession='a'.repeat(32); window.OpenRFCore={requestJSON:async url=>{if(url!=='/api/emergency/survival-library/sharing')throw Error('Unexpected request');const code=document.getElementById('movie-night-notice').value.match(/Movie night ([A-F0-9]{8})/)[1];return {state:'running',transport:'https',board:{session_id:window.boardSession,messages:[{id:'1'.repeat(32),text:`MOVIE ${code} 2`},{id:'2'.repeat(32),text:`MOVIE ${code} 2`},{id:'3'.repeat(32),text:`MOVIE ${code} 1`}]}};}}}''')
                for script in ('field-calculations.js','field-toolkit.js','field-media.js'):
                    page.add_script_tag(content=(ROOT/script).read_text())
                def press(id):
                    target=page.locator('#'+id)
                    target.tap() if touch else target.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate('t=>document.documentElement.dataset.openrfTheme=t',theme)
                    press('field-toolkit-tab-media')
                    page.evaluate("window.boardSession='a'.repeat(32)")
                    page.locator('#field-media-files').set_input_files([{'name':n,'mimeType':'video/webm','buffer':args.video.read_bytes()} for n in ('private1.webm','private2.webm')])
                    for i,title in enumerate(('First movie','Second movie')):
                        page.locator('#field-media-queue').select_option(str(i))
                        page.locator('#movie-night-title').fill(title)
                        press('movie-night-add')
                    press('movie-night-start')
                    notice=page.locator('#movie-night-notice').input_value()
                    assert 'private' not in notice and 'First movie' in notice and 'Second movie' in notice
                    press('movie-night-refresh')
                    expect(page.locator('#movie-night-choices option').nth(1)).to_contain_text('2 board posts')
                    assert page.locator('#field-media-player').evaluate('v=>v.paused')
                    page.locator('#movie-night-choices').select_option('1')
                    press('movie-night-select')
                    expect(page.locator('#field-media-queue')).to_have_value('1')
                    press('field-media-play')
                    page.wait_for_function("!document.getElementById('field-media-player').paused && document.getElementById('field-media-player').readyState>=2")
                    page.evaluate('OpenRFMediaPriority.pause()')
                    page.wait_for_function("document.getElementById('field-media-player').paused")
                    page.evaluate("window.boardSession='b'.repeat(32)")
                    press('movie-night-refresh')
                    expect(page.locator('#movie-night-status')).to_contain_text('session changed')
                    expect(page.locator('#movie-night-choices option').nth(1)).to_contain_text('not counted')
                    press('movie-night-end')
                    expect(page.locator('#movie-night-notice')).to_have_value('')
                    press('field-media-clear')
                    print(f'PASS {w}x{h} touch={touch} {theme}',flush=True)
                page.close()
        finally:
            browser.close()

if __name__=='__main__':
    main()
