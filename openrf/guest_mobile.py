"""Script-free participant browser shell and guest v1 client capabilities.

No assets, third-party resources, local storage, or service worker are needed.
User-supplied content is escaped by the individual page renderers.
"""
from html import escape

SECTIONS = (
    ('', 'Community feed', 'Feed'),
    ('messages', 'Direct messages', 'Messages'),
    ('albums', 'Shared albums', 'Albums'),
    ('polls', 'Polls & movie night', 'Polls'),
    ('games', 'Game invitations', 'Games'),
    ('events', 'Group events', 'Events'),
)

CSS = """
:root{color-scheme:dark;--bg:#101820;--surface:#19252f;--line:#384957;
--text:#edf2f6;--muted:#bdc9d3;--accent:#9ee9dc;--action:#235951}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 system-ui,sans-serif}
.shell{max-width:48rem;margin:auto;padding:clamp(12px,3vw,24px);padding-bottom:max(24px,env(safe-area-inset-bottom))}
header{display:flex;gap:12px;align-items:center;justify-content:space-between;margin:0 0 16px}
.brand{font-size:1.25rem;font-weight:700;letter-spacing:.02em}
.identity{font-size:.875rem;color:var(--muted);margin:2px 0 0}
header>div{min-width:0}
header form{margin:0;flex-shrink:0}
main{min-width:0}
h1{font-size:clamp(1.45rem,4vw,2rem);line-height:1.2;margin:0 0 12px}
h2{font-size:1.25rem;line-height:1.3;margin:0 0 10px}
h3{font-size:1.1rem;line-height:1.35;margin:0 0 8px}
p{margin:8px 0;overflow-wrap:anywhere}
small{color:var(--muted)}
strong,code,summary,button,label,a,h1,h2,h3{overflow-wrap:anywhere}
a{color:var(--accent);text-underline-offset:3px}
a:not(.nav-link){display:inline-flex;align-items:center;min-height:44px}
nav{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-bottom:20px}
.nav-link{display:flex;align-items:center;justify-content:center;text-align:center;min-height:46px;
padding:8px 4px;border:1px solid var(--line);border-radius:8px;text-decoration:none;background:var(--surface);color:var(--text)}
.nav-link[aria-current=page]{background:var(--action);border-color:var(--accent);font-weight:700}
@media(min-width:600px){nav{grid-template-columns:repeat(6,minmax(0,1fr))}}
article,.panel,.composer{border:1px solid var(--line);background:var(--surface);
border-radius:12px;padding:16px;margin:16px 0;min-width:0}
label{display:block;font-size:.96rem;font-weight:600;margin:8px 0}
input:not([type=hidden]),select,textarea,button{font:inherit;font-size:1rem;min-height:44px;border:1px solid #5b707e;
border-radius:8px;padding:10px 12px;color:var(--text);max-width:100%}
input:not([type=hidden]),select,textarea{display:block;width:100%;min-width:0;margin:6px 0 12px;background:#101820}
textarea{resize:vertical;display:block}
input[type=file]{padding:8px}
button{display:block;width:100%;margin:8px 0;background:var(--action);font-weight:600;cursor:pointer}
button.secondary{background:var(--surface);width:auto;margin:0;color:var(--accent)}
form{min-width:0;margin:8px 0}
details{border-top:1px solid var(--line);margin:12px 0 0;padding-top:4px}
summary{display:list-item;min-height:44px;padding:10px 0;cursor:pointer;color:var(--accent)}
img{display:block;width:auto;max-width:100%;height:auto;border-radius:8px;margin:10px 0}
code{display:block;word-break:break-all;padding:12px;background:var(--bg);border-radius:8px}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.notice{color:var(--muted)}
footer{margin-top:20px;padding-top:14px;border-top:1px solid var(--line);font-size:.875rem;color:var(--muted)}
"""


def render_page(content, *, path, section='', profile=None, community=False, title=None):
    """Path is the generated session route; content is already escaped markup."""
    title = title or (next(full for route, full, _ in SECTIONS if route == section) + ' · OpenRF' if community else 'OpenRF Guest')
    header = '<header><div><div class="brand">OpenRF</div>'
    if profile:
        header += '<p class="identity">Signed in as <strong>'+escape(profile['name'])+'</strong></p>'
    header += '</div>'
    if profile:
        header += ('<form method="post" action="'+path+
                   'logout"><button class="secondary">Sign out</button></form>')
    header += '</header>'
    nav = ''
    if community:
        nav = '<nav aria-label="Community">'
        for route, full, short in SECTIONS:
            current = ' aria-current="page"' if section == route else ''
            nav += ('<a class="nav-link" href="'+path+route+'" aria-label="'+escape(full, quote=True)+
                    '"'+current+'>'+escape(short)+'</a>')
        nav += '</nav>'
    heading = '' if community else '<h1>'+escape(title)+'</h1>'
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="theme-color" content="#101820"><title>'+escape(title)+'</title>'
            '<style>'+CSS+'</style></head><body><div class="shell">'+header+nav+
            '<main>'+heading+content+'</main><footer>Local OpenRF guest service · Internet not required. '
            'Reconnect to the base network to refresh or send.</footer></div></body></html>').encode('utf-8')


def capabilities(community_allowed, photo_upload_available):
    """Describe effective guest access only, not server/owner configuration."""
    features = {
        key: bool(community_allowed) for key in (
            'feed', 'comments', 'reactions', 'messages', 'photos', 'albums',
            'polls', 'game_invitations', 'events', 'event_routes', 'event_checkins',
        )
    }
    features['photo_upload'] = bool(community_allowed and photo_upload_available)
    return {'api_version': 1, 'participant_profile': True,
            'community_available': bool(community_allowed), 'features': features,
            'offline_action_queue': False}
