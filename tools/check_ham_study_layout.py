#!/usr/bin/env python3
"""Isolated frontend fixtures; no live official pool or physical speaker validation."""
import argparse
import re
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--chromium'); args = parser.parse_args()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT/'index.html').read_text(), flags=re.S|re.I)
    html = html.replace('</head>', '<style>'+ '\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>',1)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chromium,args=['--no-sandbox','--autoplay-policy=no-user-gesture-required'])
        try:
            for width,height,touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page=browser.new_page(viewport={'width':width,'height':height},has_touch=touch,accept_downloads=True)
                page.route('**/*',lambda r:r.abort()); page.set_content(html,wait_until='domcontentloaded')
                page.evaluate("()=>document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-hamradio'))")
                for script in ('ham-tabs.js','ham-study.js'):page.add_script_tag(content=(ROOT/script).read_text())
                def el(name):return page.locator('#hamstudy-'+name)
                def click(l):l.tap() if touch else l.click()
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate('t=>document.documentElement.dataset.openrfTheme=t',theme)
                    click(page.locator('#ham-tab-study')); el('class').select_option('G'); click(el('start')); expect(el('question')).to_contain_text('Original example'); click(el('answers').locator('button').first); expect(el('progress')).to_contain_text('answered');click(el('next'))
                    el('class').select_option('T');details=el('pool-text').locator('xpath=ancestor::details');details.evaluate('(e)=>e.open=true');el('pool-text').fill('T1A01 (B)\nFixture question?\nA. No\nB. Yes\nC. Other\nD. None\n~~');click(el('import'));expect(el('period')).to_contain_text('1 imported text questions');click(el('start'));expect(el('question')).to_contain_text('Fixture question');click(el('answers').get_by_text('Yes',exact=True));expect(el('feedback')).to_contain_text('Correct');click(el('next'));expect(el('question')).to_contain_text('1 / 1')
                    with page.expect_download() as download:click(el('export'))
                    assert download.value.suggested_filename=='openrf-ham-study-progress.json'
                    el('morse-text').fill('TEST');click(el('play'));expect(el('audio-status')).to_contain_text('Playing local');click(el('stop'));expect(el('audio-status')).to_contain_text('stopped')
                    click(el('challenge'));expect(el('morse-result')).to_contain_text('five characters');click(page.locator('#ham-tab-console'));expect(el('morse-text')).to_have_value('');expect(el('morse-result')).to_be_empty();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
                    print(f'PASS {width}x{height} touch={touch} {theme}',flush=True)
                page.close()
        finally:browser.close()
if __name__=='__main__':main()
