"""Render the guest landing page from the frozen session selection.

No disk access, private metadata lookup, scripting, or external resources.
The existing guest handler remains responsible for authorization and expiry.
"""
from html import escape
from pathlib import Path
from .survival_guest_board import render_board


GROUPS = (
    ('reading', 'Reading room', ('text', 'html', 'pdf', 'epub')),
    ('archives', 'Offline archives', ('zim',)),
    ('media', 'Audio and video', ('audio', 'video')),
    ('maps', 'Offline map files', ('map',)),
    ('other', 'Other selected files', ('file',)),
)


def render_portal(files, *, https: bool, zim_enabled: bool, remaining_seconds: int, board=None) -> bytes:
    groups: dict[str, list[str]] = {key: [] for key, _, _ in GROUPS}
    for i, item in enumerate(files):
        fmt = item['format']
        key = next((key for key, _, formats in GROUPS if fmt in formats), 'other')
        name = escape(Path(item['file']).name)
        links = []
        if fmt in ('text', 'html'):
            links.append(f'<a href="/read/{i}">Read text</a>')
        if fmt == 'zim' and zim_enabled:
            links.append(f'<a href="/zim/{i}">Browse archive</a>')
        links.append(f'<a href="/file/{i}">Save original</a>')
        note = ('<p>Archive browsing disabled by the host security policy; save the original to use a compatible reader.</p>'
                if fmt == 'zim' and not zim_enabled else '')
        if fmt in ('map', 'file'):
            note = '<p>Download only. Use a compatible trusted reader; contents and coverage are not verified by this portal.</p>'
        groups[key].append(f'<li><strong>{name}</strong><p>{item["size"]:,} bytes</p>{note}'
                           f'<div class="actions">{" ".join(links)}</div></li>')
    sections = ''.join(f'<section id="{key}"><h2>{label}</h2><ul>{"".join(groups[key])}</ul></section>'
                       for key, label, _ in GROUPS if groups[key])
    nav = ''.join(f'<a href="#{key}">{label}</a>' for key, label, _ in GROUPS if groups[key])
    transport = ('HTTPS with a temporary self-signed certificate (TLS). Verify the fingerprint with the host.'
                 if https else 'Unencrypted HTTP: network observers may read credentials and content.')
    minutes, seconds = divmod(max(0, remaining_seconds), 60)
    board_html = render_board(board) if board is not None else ''
    session_label = 'Temporary session — shared board enabled' if board is not None else 'Temporary, read-only session'
    services = ('Interactive maps are not available through this portal yet.' if board is not None else
                'Interactive maps, emergency bulletins and local messaging are not available through this portal yet.')
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>OpenRF Offline Information Portal</title>
<style>html{{color-scheme:dark}}*{{box-sizing:border-box}}body{{font:16px/1.5 system-ui,sans-serif;background:#101820;color:#e9eef4;margin:0}}main{{max-width:760px;margin:auto;padding:clamp(16px,4vw,32px)}}h1{{font-size:clamp(24px,5vw,34px);line-height:1.2;margin:6px 0 12px}}h2{{font-size:20px;margin:24px 0 8px}}p{{margin:6px 0;overflow-wrap:anywhere}}.muted{{color:#b9c5d0}}.notice,li{{border:1px solid #384957;border-radius:10px;padding:14px;background:#19252f}}.notice{{margin:16px 0}}ul{{list-style:none;padding:0;display:grid;gap:10px}}li{{overflow-wrap:anywhere}}nav,.actions{{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}}a{{color:#9ee9dc;text-decoration:underline;text-underline-offset:3px;display:inline-flex;align-items:center;min-height:44px;padding:8px 12px;border:1px solid #496c70;border-radius:7px}}a:focus-visible{{outline:3px solid #fff;outline-offset:2px}}footer{{margin-top:24px;border-top:1px solid #384957;padding-top:12px}}</style></head>
<body><main><header><p class="muted">OPENRF · GUEST ACCESS</p><h1>Offline information portal</h1><p>Browse the {len(files)} files explicitly selected by the host. No internet connection is needed for this portal.</p></header>
<div class="notice"><strong>{session_label}</strong><p>{minutes} min {seconds:02d} sec remaining at page load. Refresh this page for an updated time; the host can end access earlier.</p><p>{transport}</p></div>
<nav aria-label="Available content">{nav}</nav>{board_html}{sections}
<section><h2>Other services</h2><p class="muted">{services} Map packages and other files are offered only as original downloads. Downloaded files may require a separate reader.</p></section>
<footer><p class="muted">Only selected files are listed. Availability is checked when opened. No private dashboard or management controls are exposed here. Saved information may be outdated.</p></footer></main></body></html>'''.encode('utf-8')
