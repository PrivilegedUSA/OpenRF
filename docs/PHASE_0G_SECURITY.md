# Phase 0G — local administration security (v0.2.301)

> Historical security foundation. As of v0.3.158, normal interactive launches use a reusable browser password after one-time setup. Follow the [current device security plan](DEVICE_SECURITY_PLAN.md) rather than retrieving the developer token for normal testing. The token instructions below remain relevant to legacy tooling.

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
  and guest credentials remain independent. See the v0.2.300 guest hardening below. Future public information portal must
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

## v0.2.300 credential lifecycle and guest listener

Credential files are published by directory-relative atomic replacement, with an
exclusive 0600 temporary file and an owner-only, non-symlink runtime directory.
Cleanup opens the credential without following a leaf symlink, does not block on
named pipes, and checks owner, regular-file type, permissions, length, contents
and identity before unlinking. The CLI removes its credential before relinquishing
the listening port, including exceptions after publication. This protects normal
cooperating launches; it is not a guarantee against a malicious same-user process
or SIGKILL, and a stale credential after an abrupt termination is still possible.
The next successful launch replaces it. The password command and login stay the same.

The guest listener checks exactly one matching Host and Authorization; Origin and
Sec-Fetch-Site, if present, must be singular and match the guest origin or direct
navigation. Cross-site and same-site-but-cross-origin requests are denied, even
with a correct password. Duplicate Range fields are rejected. Same-origin resource
policy is sent on guest GET responses along with existing no-store and CSP headers.
Guests should open the displayed URL directly or scan the QR code, not embed it
from another service. HTTP sharing is still unencrypted and opt-in; optional
HTTPS uses the existing self-signed certificate and fingerprint verification.
Guest sessions retain their own passwords, selected files and expiry; a new
session does not accept the old password. No administrative routes are exposed.

Native Kiwix still has its own loopback listener and is not protected by the main
administration credential. Other local processes can potentially access its
currently loaded archive; guest text browsing uses a separate reader and sanitized
HTML. This is an outstanding native-reader boundary, not a new public portal.
No claim of complete isolation from all local services is made. Preserve current
reader compatibility until the native installation and replacement boundary can
be tested. The main shell still permits sandboxed HTTPS previews and loopback
reader frames; narrowing those permissions further needs real browser tests.

## v0.2.301 native reader listener verification

On Linux/WSL, the native Kiwix subprocess must own the exact IPv4 loopback listening socket before OpenRF probes HTTP or publishes a reader URL. The check compares Linux procfs TCP listener inodes with the child process file descriptors, rejects wildcard listeners on the selected port, and refuses unverifiable ownership. The check repeats after readiness and during reader status checks (including the existing watchdog and search/article validation). Loss of ownership stops the child and invalidates the reader URL and session. Guest ZIM and multi-archive search inherit the same check.

This does not authenticate native Kiwix HTTP requests, prevent local processes from accessing the archive directly, or guarantee atomic protection against listener changes between verification and connection. It requires accessible Linux procfs and a native Kiwix process that directly owns its listener; a wrapper that delegates listening to another process may fail closed. Real Kiwix and WSL compatibility must be checked on the target device. Existing native viewer sandbox permissions are preserved rather than changing script/storage behavior without a working native browser test.

## v0.2.302 native browser frame boundary

Electron IPC for browser actions and microphone arm/disarm now requires the
actual main frame of the application's WebContents, the exact configured
local origin, and the root or /index.html shell document (fragment navigation
is allowed; arbitrary local paths and query strings are not). The temporary
microphone grant is cleared when the main frame starts a cross-document
navigation. Media permission requests require that same main document and
exactly one requested media type, audio. Permission checks also require the
main document and reject video (the previous non-video check is retained for
Chromium's preliminary/unknown media checks). Both the native shell and
remote tab sessions explicitly deny device-permission grants and screen capture.
Main-frame navigations and redirects cannot leave the shell; remote-tab
main-frame redirects must use a permitted HTTP(S) hostname. Reader subframe
navigation remains unchanged. Browser address validation now consistently
rejects localhost, local, internal, lan, test and home.arpa names/subdomains.
This is hostname validation, not a DNS/IP-level firewall; public-looking names
can resolve to private IP addresses. Standard-browser previews retain their
opaque sandbox and the native viewer retains its separate origin. The direct
Kiwix endpoint remains unauthenticated on loopback. No change to the Python
server or guest-sharing implementation.

Electron API references checked for event and permission signatures:
https://www.electronjs.org/docs/latest/api/session and
https://www.electronjs.org/docs/latest/api/web-contents.

## v0.2.303 native reader security policy

The reader ownership check now examines both `/proc/<pid>/net/tcp` and `tcp6`. It accepts only the selected child's exact IPv4 127.0.0.1 listener on the chosen port and refuses any other IPv4 or IPv6 listener on that port. This is conservative, requires access to both procfs tables, and is still a point-in-time check. No native HTTP authentication is implied.

Set `OPENRF_DISABLE_NATIVE_KIWIX=1 python3 -m openrf` when starting OpenRF to prevent all managed Kiwix subprocess launches (including guest ZIM browsing and AI ZIM retrieval). Any nonempty value other than `0` disables native Kiwix. Leave the variable unset or set it to `0` for normal operation. A disabled reader reports `enabled: false` and `access: disabled`; enabled readers report `access: unauthenticated_loopback`. The UI hides the disabled reader, and the guest portal no longer offers ZIM browsing links; direct browse requests are refused. Explicitly shared original files can still be downloaded. The launch policy does not delete files or settings, change administrative authentication, or control independently started Kiwix processes. It is not a network sandbox. Existing managed readers stop on the next ownership/status check if the policy changes in-process.

The native reader remains enabled by default for compatibility. Only open trusted, non-sensitive archives. Upstream server options were checked at https://kiwix-tools.readthedocs.io/en/latest/kiwix-serve.html and https://github.com/kiwix/kiwix-tools/blob/main/src/server/kiwix-serve.cpp ; no documented native authentication switch was identified. A standalone reverse proxy would not prevent direct access to its upstream listener. Authenticated native viewing requires a separately validated isolation architecture; it is not implemented here. Keep native reader ports off the LAN.

## v0.2.337 managed native reader process hardening

All managed Kiwix launches (admin reader, guest text reader and AI/archive
search) use the same `KiwixReader.start` boundary. The child receives only
PATH, HOME, TZ and explicitly enumerated locale variables; OpenRF and other
application credentials, arbitrary environment variables, proxies, Python
and dynamic-loader overrides are not inherited. The process starts with a
private 077 umask, root-directory working directory and closed extra file
descriptors. A short isolated Python launcher sets Linux `PR_SET_NO_NEW_PRIVS`,
verifies it using `PR_GET_NO_NEW_PRIVS`, and execs the selected native executable
in place, preserving the child PID for existing socket ownership checks. There
is no threaded `preexec_fn`. Failure to establish this protection or exec the
binary fails startup; no reader URL/session is published. No unprotected fallback
is attempted. The native reader UI explicitly warns that its HTTP service is
not password-protected.

These are defense-in-depth controls, not process, network or filesystem
isolation. The executable retains the invoking user's existing privileges and
filesystem access; HOME/PATH are not secret stores. Do not run OpenRF as root.
Other local programs may still connect to the reader port; a local user able to
inspect processes or files is not isolated by environment filtering. No proxy
or undocumented Kiwix authentication flags were added. The default enabled
behavior and hardened disable switch are unchanged. The upstream options
reference was rechecked at https://kiwix-tools.readthedocs.io/en/latest/kiwix-serve.html .
Manually installed Kiwix builds that depend on LD_LIBRARY_PATH or other removed
environment variables may now fail to launch. Use an installed binary with
properly configured native library resolution; do not weaken the child policy
as a troubleshooting shortcut. Linux kernel/procfs compatibility and the actual
native executable require testing on the target systems. See
[release validation](RELEASE_0.2.337_TESTS.md).

## Remaining 0G work

Authenticated real browser startup (including images, map workers, streaming,
PDF/audio/video, uploads/downloads, Kiwix frames, external preview and reload
with rotated credentials), native Electron challenge handling and further CSP
separation must be verified. Audit non-main-server reader/guest boundaries before
marking 0G complete. Hardware, native Kiwix and physical network validation
remain outstanding. No existing services are exposed by this patch.

## v0.2.341 final private HTTP review

All private exact route declarations and one resolving witness per parameterized declaration are checked for credential and cross-site denial before dispatch. Static alias rejection and parser diagnostic redaction tests are included. Request logs retain known API domain, method and numeric status, but unrecognized paths/methods are generalized and default HTTP parser error text is no longer logged. This does not establish exhaustive endpoint fuzzing or sanitization of all crash diagnostics. The native Kiwix, Electron and OS limitations above remain; see [completion assessment](PHASE_0_COMPLETION.md).

## Phase 9A separate vault boundary

See [Personal Vault](PERSONAL_VAULT.md) for its threat model and internal encryption foundation. The current private dashboard, SQLite database, logs and guest sharing are not made encrypted by this work. No vault route or data storage is exposed in 9A.

Phase 12H enrollment receipts are local unencrypted controller-reported metadata, not authenticated pairing or control authority. The private read-only adapter accepts only inventoried USB ports, bounded strict responses, and a fresh transaction nonce. No RF code or credential import, pairing or transmit commands. Profile revision is checked again before committing, and local removal does not revoke enrollment on equipment.
