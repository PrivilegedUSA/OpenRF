#!/usr/bin/env python3
"""Regenerate optional color-only UI overrides (developer tool: tinycss2==1.5.1).
Classic stylesheets remain untouched. The generated file is shipped, so no
CSS parser or third-party runtime dependency is needed by OpenRF.
"""
from __future__ import annotations

import argparse
import colorsys
import re
from pathlib import Path

import tinycss2 as css

ROOT = Path(__file__).resolve().parents[1] / 'openrf/static'
THEMES = ('daylight', 'contrast', 'night-vision')
# Geographic markers, color legends, data visualization and media surfaces keep
# their own semantics. No page-wide filters or external content modifications.
EXCLUDED = re.compile(r'(?i)(?:canvas|waterfall|spectrum-(?:plot|chart)|legend-dot|map-pin|map-marker|location-marker|recenter-control|maplibregl-marker|thermal-(?:scale|palette)|coverage-(?:swatch|color)|video|brand-wordmark)')
PROPS = re.compile(r'^(?:color|background(?:-color|-image)?|border(?:-(?:top|right|bottom|left|block|inline))?(?:-color)?|outline(?:-color)?|box-shadow|text-shadow|accent-color|--(?:panel|muted|line|accent2?))$')
COLORS: set[str] = set()


def color_key(value: str) -> str | None:
    value = value.lower()
    if value in ('white', 'black'):
        return {'white':'ffffff', 'black':'000000'}[value]
    if not re.fullmatch(r'[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8}', value):
        return None
    return ''.join(c*2 for c in value) if len(value) in (3,4) else value


def transform(key: str, theme: str) -> str:
    r,g,b = (int(key[i:i+2],16)/255 for i in (0,2,4))
    h,l,s = colorsys.rgb_to_hls(r,g,b)
    # Retain meaningful hue differences for colored controls, rather than
    # making every success/warning/error indicator identical.
    neutral = s < .23 or (.43 < h < .68 and l < .32)
    if theme == 'daylight':
        l = .97 - .86*l
        s = min(s, .28) if neutral else min(s,.82)
    elif theme == 'contrast':
        l = l*.40 if l < .30 else min(1,.28+.85*l)
        s = 0 if neutral else min(1,s*1.12)
    else:
        # Dim red-tinted surfaces, restrained warm text; keep distinct hues
        # for bright non-neutral status colors. Not a night-vision certification.
        if neutral or .42 < h < .68:
            h,s = .015,.48
        elif l < .30:
            h,s = .015,.48
        l = .49 + .15*((l-.5)/.5) if l >= .5 else l*.64
    rgb = colorsys.hls_to_rgb(h,l,s)
    return '#' + ''.join(f'{round(c*255):02x}' for c in rgb) + key[6:]


def mapped(tokens):
    parts = []
    for token in tokens:
        key = color_key(token.value) if token.type == 'hash' else color_key(token.value) if token.type == 'ident' and token.value.lower() in ('white','black') else None
        if token.type=='function' and token.lower_name in ('rgb','rgba'):
            m=re.fullmatch(r'\s*(\d+),\s*(\d+),\s*(\d+)(?:,\s*(\d*\.?\d+))?\s*',css.serialize(token.arguments))
            if m and all(0<=int(v)<=255 for v in m.groups()[:3]) and (m[4] is None or 0<=float(m[4])<=1):
                key=''.join(f'{int(v):02x}' for v in m.groups()[:3])+(f'{round(float(m[4])*255):02x}' if m[4] is not None else '')
        if key:
            COLORS.add(key)
            parts.append(f'var(--orf-color-{key},#{key})')
        elif token.type == 'function' and token.lower_name not in ('url','var'):
            parts.append(token.name+'('+mapped(token.arguments)+')')
        else:
            parts.append(css.serialize([token]))
    return ''.join(parts)


def scoped_selectors(tokens):
    groups=[[]]
    for token in tokens:
        if token.type == 'literal' and token.value == ',':
            groups.append([])
        else:
            groups[-1].append(token)
    result=[]
    for group in groups:
        selector=css.serialize(group).strip()
        if EXCLUDED.search(selector):
            continue
        if selector.startswith(':root'):
            result.append(selector.replace(':root', ':root:where([data-openrf-theme])', 1))
        else:
            result.append(':where(:root[data-openrf-theme]) '+selector)
    return ','.join(result)


def rules(items):
    output=[]
    for item in items:
        if item.type == 'at-rule' and item.content and item.lower_at_keyword in ('media','container','supports'):
            inner=rules(css.parse_rule_list(item.content,skip_comments=True,skip_whitespace=True))
            if inner:
                output.append('@'+item.at_keyword+' '+css.serialize(item.prelude).strip()+'{\n'+inner+'\n}')
        elif item.type=='qualified-rule':
            selector=scoped_selectors(item.prelude)
            if not selector:
                continue
            decl=[]
            for d in css.parse_declaration_list(item.content,skip_whitespace=True,skip_comments=True):
                if d.type=='declaration' and PROPS.fullmatch(d.lower_name):
                    value=mapped(d.value).strip()
                    decl.append(d.name+':'+value+('!important' if d.important else '')+';')
            if decl:
                output.append(selector+'{'+''.join(decl)+'}')
    return '\n'.join(output)


def render():
    COLORS.clear()
    body='\n'.join(rules(css.parse_stylesheet((ROOT/name).read_text(),skip_comments=True,skip_whitespace=True)) for name in ('app.css','surveillance.css'))
    head=['/* Generated by tools/build_appearance_css.py; opt-in overrides only. */']
    for theme in THEMES:
        head.append(f':root[data-openrf-theme="{theme}"]{{color-scheme:{"light" if theme=="daylight" else "dark"};'+''.join(f'--orf-color-{key}:{transform(key,theme)};' for key in sorted(COLORS))+'}')
    # Only optional themes get these intentional overrides. Keep the original
    # light logo legible on daylight without changing the underlying asset.
    return '\n'.join(head)+'\n'+body+'\n'+''':root[data-openrf-theme="daylight"] .brand-wordmark{filter:brightness(.25)}
:root[data-openrf-theme="daylight"] .panel p{color:#405b6b}
:root[data-openrf-theme="daylight"] .btn.primary{color:#fff;background:#08756a;border-color:#08756a}
:root[data-openrf-theme="daylight"] .btn.primary:hover{background:#075f57}
:root[data-openrf-theme="contrast"]{--muted:#dedede;--line:#858585;--accent:#ffe45c;--accent2:#b9e6ff}
:root[data-openrf-theme="contrast"] :is(button,input,select,textarea):focus-visible{outline:3px solid #ffe45c;outline-offset:2px}
:root[data-openrf-theme="contrast"] :is(.btn.outline,.btn.ghost,.field,select,input:not([type="checkbox"]):not([type="radio"]),textarea){border-color:#858585}
:root[data-openrf-theme="night-vision"] .btn.primary{color:#160605;background:#c9786c;border-color:#c9786c}
:root[data-openrf-theme="night-vision"] .btn.primary:hover{background:#d0867a}
:root[data-openrf-theme="night-vision"] .brand-wordmark{filter:brightness(.55) sepia(1) saturate(3) hue-rotate(315deg)}
'''


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');args=p.parse_args()
    path=ROOT/'appearance-colors.css';text=render()
    if args.check:
        if path.read_text()!=text:
            p.exit(1,'Optional appearance CSS is stale; regenerate it.\n')
    else:
        path.write_text(text)


if __name__=='__main__':
    main()
