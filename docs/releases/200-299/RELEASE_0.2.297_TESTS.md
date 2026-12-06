# v0.2.297 — Phase 0G local authentication foundation

Baseline: reconciled v0.2.296, manifest verified. One subphase only. See
[security and login notes](../../PHASE_0G_SECURITY.md) for the new startup flow.

## Container validation

- Full Python run: 1,010 tests, one failed source-architecture assertion because
  the health exemption was inline in do_GET. Moved the GET authentication
  classification to local_auth.py. All four domain extraction tests passed
  after this correction; all seven new authentication tests (including a new
  guest/admin separation test) passed against final source. 1,011 distinct
  tests passed across these runs; full Python suite was not rerun after the
  final correction and additional test.
- Full JavaScript rerun: 227 suites passed after updating four stale version
  assertions. Includes desktop credential validation and packaging allowlist.
- Python compilation, generated HTML check and JS/MJS syntax checks passed.
- Source file inventory: all v0.2.296 files retained. Offline map, Field Toolkit
  calculation code, Survival Library frontend and native Kiwix/guest services
  preserved byte-for-byte.
- Chromium navigation attempted with HTTP credentials and blocked by
  ERR_BLOCKED_BY_ADMINISTRATOR. No native Electron, actual browser login,
  native Kiwix or hardware success is claimed.

## Local verification when hardware is available

1. Start the server with the normal CLI; check `admin-8765.token` is mode 0600
   and the directory 0700. Browse to the loopback address and authenticate.
2. Verify incorrect credentials and unauthenticated GET/POST/DELETE are
   rejected before a handler, including streaming and binary uploads.
3. Verify map/tiles, recordings, downloads, Kiwix iframe and browser preview.
4. Stop and restart; old password must fail, new one works; orderly shutdown
   removes token. Test native desktop shell with both owned and already running
   backend. Do not expose port to LAN.
5. If sharing is explicitly enabled, verify selected guest resources only;
   guest credentials cannot access private API and admin credentials cannot
   access guest server. No private data should be published.

Changed functional source: openrf/local_auth.py, openrf/server.py,
Start-OpenRF.ps1, tools/openrf-electron/local-auth.js/main.js and package
metadata. Remaining differences: version/cache references, legacy HTTP test
fixtures (explicit auth opt-out to exercise domain contracts), new security
regression tests, docs. No new runtime dependencies or changes to Kiwix.
