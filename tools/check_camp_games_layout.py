#!/usr/bin/env python3
"""Isolated game UI tests: no radio, network, or application authentication."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'

def main():
    from playwright.sync_api import sync_playwright, expect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    html = re.sub(r'<script\b[^>]*>.*?</script>|<link\b[^>]*>', '', (ROOT/'index.html').read_text(), flags=re.S|re.I)
    html = html.replace('</head>', '<style>'+'\n'.join((ROOT/n).read_text() for n in ('app.css','appearance-colors.css'))+'</style></head>', 1)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium, args=['--no-sandbox'])
        try:
            for w,h,touch in ((1280,800,True),(1280,800,False),(1920,1080,False),(390,700,True)):
                page = browser.new_page(viewport={'width':w,'height':h},has_touch=touch,accept_downloads=True)
                page.route('**/*', lambda r:r.abort())
                page.on('dialog',lambda d:d.accept())
                page.set_content(html)
                page.evaluate("document.querySelectorAll('.page').forEach(e=>e.classList.toggle('active',e.id==='page-field-toolkit'))")
                for script in ('field-calculations.js','field-toolkit.js','camp-games.js'):
                    page.add_script_tag(content=(ROOT/script).read_text())
                def press(target):
                    target.tap() if touch else target.click()
                def node(i): return page.locator('#camp-game-'+i)
                press(page.locator('#field-toolkit-tab-media'))
                press(node('panel').locator('summary'))
                for theme in ('classic','daylight','contrast','night-vision'):
                    page.evaluate('t=>document.documentElement.dataset.openrfTheme=t',theme)
                    node('kind').select_option('c'); press(node('local'))
                    expect(node('board').locator('button')).to_have_count(64)
                    assert node('board').evaluate('(e)=>e.getBoundingClientRect().right <= document.documentElement.clientWidth+1')
                    press(node('board').get_by_role('button',name='e2: P',exact=True));press(node('board').get_by_role('button',name='e4: empty',exact=True))
                    expect(node('summary')).to_contain_text('Black to move')
                    node('kind').select_option('t');press(node('invite'))
                    invite=node('out').input_value();gid=invite.split()[1]
                    def incoming(message):
                        node('in').fill(message);node('consent').check();press(node('receive'))
                    incoming('ORF1 '+gid+' A');press(node('board').locator('button').nth(0))
                    assert node('out').input_value()==f'ORF1 {gid} M 1 1'
                    incoming(f'ORF1 {gid} M 2 5');expect(node('summary')).to_contain_text('2 moves')
                    incoming(f'ORF1 {gid} M 2 5');expect(node('status')).to_contain_text('Duplicate')
                    with page.expect_download() as pending: press(node('export'))
                    data=Path(pending.value.path()).read_bytes()
                    assert json.loads(data)['game']['moves']==['1','5']
                    press(node('clear')); node('import').set_input_files({'name':'game.json','mimeType':'application/json','buffer':data})
                    expect(node('summary')).to_contain_text('2 moves')
                    press(node('clear'))
                    print(f'PASS {w}x{h} touch={touch} {theme}',flush=True)
                page.close()
        finally:
            browser.close()

if __name__=='__main__':main()
