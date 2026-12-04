# Phase 0G — local administration security (v0.2.299)

## Starting and logging in

The private server remains bound to `127.0.0.1`. Start OpenRF as usual with
`python3 -m openrf` or `Start-OpenRF.ps1`. Open `http://localhost:8765/`.
The browser's HTTP authentication prompt uses username `openrf`. Retrieve the
random password in a second Linux/WSL terminal:

```sh
cat ~/.local/share/openrf/runtime/admin-8765.token
```

Use the selected port in the filename if you launch on a custom port. Paste the
password into the browser prompt; do not put it in URLs, bookmarks, screenshots,
Git or shared messages. A fresh token is created at every server launch, and the
credential file is removed on orderly shutdown. An abrupt stop can leave a stale
file which is replaced on the next start. The runtime directory must be owned
by the current OS user and have no group/other access (0700), and the file is
0600. If the directory fails that check, the server refuses to start.

For command-line HTTP use, `curl -u openrf http://localhost:8765/api/meta` prompts
for the password without putting it into the shell command history. API clients
can also use an `Authorization: Bearer ...` header, not a query parameter. The
health endpoint exposes only status and release version so the desktop launcher
can identify its backend. Static code and branding assets are not private data.

The optional Electron shell reads the same owner-only token file and responds
only to the exact Basic challenge for its own main-window loopback origin and
realm. It never supplies credentials to remote tabs, proxy challenges, or other
ports. A new packaged desktop build is required to get this change. The code
and credential matching are tested, but the actual Electron login and browser
session startup are not verified here.

## Boundaries and limitations

- The private HTTP handler checks exact loopback Host, exact request Origin
  when supplied, and rejects cross-site and same-site-but-cross-origin fetch
  metadata. Auth is checked before route dispatch, including early binary POST
  handlers. All private GET, POST, DELETE operations require a credential;
  health and allowlisted static assets are intentionally public on loopback.
- No LAN listener for private administration, no implicit sharing, no remote
  administrative login or public API. Existing Survival Library guest sharing
  uses its separate read-only server and explicit selections; its implementation
  and guest credentials are unchanged. Future public information portal must
  use a separate least-privilege listener; never bind this private server to LAN.
- This is an OS-local access barrier, not isolation from a malicious process
  running as the same OS user or root, browser extensions with privileges, or a
  compromised browser. HTTP Basic is only appropriate here on loopback. WSL
  host forwarding, OS permissions, and other local services remain part of the
  threat model. No TLS or remote security guarantee is made. Do not port-forward.
- Removed unused unpkg script/style/connect permission from the main CSP; added
  object-src, base-uri, form-action and frame-ancestors restrictions. Retained
  inline styles for existing map/layout code, HTTPS frames for the existing
  general web preview, and loopback frames for the native Kiwix reader. Further
  narrowing requires a separate browser/reader document and verified compatibility.
- Existing legacy domain HTTP contract fixtures explicitly opt out of auth via
  the server factory's test flag. The normal CLI does not expose such a flag.
  New default-enabled tests use the actual server, assert pre-dispatch denial
  for every exact private registered route, exercise parameterized/unknown paths,
  valid Basic and Bearer credentials, invalid/duplicated headers, exact origins,
  body-decoding order and credential file permissions. Do not treat the older
  domain tests alone as authentication evidence.

## v0.2.299 response isolation

The private listener now uses an explicit response policy in
`openrf/response_security.py`. The main shell retains its existing CSP and is
never allowed as a frame. Scripts retain their local/online-map worker
permissions but cannot host frames. JSON, styles, images and other data
responses use an inert CSP; standalone generated HTML investigation reports
allow only their own inline CSS. Personal document streaming retains its
sandbox. Surveillance thumbnails, live and recording streams use the same
header helper, without changing range, cache or streaming semantics.
`Cross-Origin-Resource-Policy: same-origin` supplements (does not replace)
the authentication, Host, Origin and Fetch Metadata gates. Browser requests
for the shell with frame/object destinations are rejected before dispatch.
Kiwix frontend reader URLs must be numeric loopback HTTP on a separate valid
non-default port, different from the administration port even when the host
alias differs. Native reader sandbox permissions and the separate guest
server are unchanged. The shell still allows arbitrary HTTPS preview frames
and numeric-loopback reader frames for compatibility; these are not an
assertion that remote sites or archives are trusted or that all network access
from embedded content is prevented. A separate preview/reader architecture
and native service audit remain future 0G work. No remote administration.

## Remaining 0G work

Authenticated real browser startup (including images, map workers, streaming,
PDF/audio/video, uploads/downloads, Kiwix frames, external preview and reload
with rotated credentials), native Electron challenge handling and further CSP
separation must be verified. Audit non-main-server reader/guest boundaries before
marking 0G complete. Hardware, native Kiwix and physical network validation
remain outstanding. No existing services are exposed by this patch.
