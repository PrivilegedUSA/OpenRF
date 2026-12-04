# OpenRF v0.2.300 — Phase 0G credential lifecycle and guest boundary

Baseline: exact cumulative v0.2.299 archive. This release contains only Phase 0G security changes, not 0H resource management or new feature work.

## Changed implementation files
- `openrf/local_auth.py`: verified directory descriptor, exclusive atomic owner-only publication, bounded no-follow credential cleanup.
- `openrf/server.py`: cleanup on startup failure after publication, token removal before listener release, signal restoration in finally.
- `openrf/survival_sharing.py`: singular guest Host/Origin/Fetch Metadata/Authorization/Range fields, deny same-site cross-origin requests, same-origin resource response header. No new guest routes or automatic sharing.
- `tests/test_local_auth.py`, `tests/test_survival_sharing_v271.py`: added three regression test methods (including multiple negative subcases). Other test changes update version/cache markers only.
- Release metadata, generated index, cache versions, security and roadmap documentation updated. Historical release records retained.

## Validation
- Python 3.13.5: 10 local authentication/credential tests, 8 guest-sharing tests, 2 HTTPS guest tests (actual TLS), 3 guest ZIM tests (fake native reader), all passed in targeted runs.
- Actual isolated Linux CLI smoke: two launches using one temporary database and a custom local port, correct credential permissions, unauthorized rejection, valid bearer authentication, old token rejection after restart, token removal after SIGTERM and SIGINT. Valhalla autostart disabled for the test. No physical devices used.
- All 352 Python files parsed with Python 3.11 grammar using Python 3.13 AST; compileall passed. This is not a 3.11 runtime test.
- Node 22.16: 227/227 JavaScript suites passed on full rerun after correcting four escaped cache-version assertions. 97/97 first-party syntax checks and generated HTML check passed.
- Full Python suite: 1,015 test entries, OK (158.210 s); no failures, errors or reported skips.
- All 1,061 baseline source files retained; Field Toolkit, bundled maps, native Kiwix, reader UI, AI, Kolibri, existing API routes and guest selection/file serving logic preserved except for the listed security checks.

## Remaining limitations and installation
- Main admin remains loopback-only; no new LAN listener. Existing guest service remains explicit opt-in and independent. Native Kiwix is a separate loopback listener and does not share admin authentication; further isolation and native compatibility tests remain open. Guest HTTP is unencrypted; HTTPS uses the existing self-signed certificate and verification instructions.
- Actual browser, native Electron, native Kiwix and physical hardware were not tested in this patch. Python 3.11 runtime and GitHub Actions require external verification. 0G remains underway; no 0H work started.
- Stop OpenRF, use existing PowerShell updater with exact v0.2.300 ZIP, and restart from WSL with `python3 -m openrf`. Normal login command unchanged. Confirm password rotates after restart and try direct guest URL/QR, selected text/file range downloads, HTTPS if available, map, browser and library reader. Do not share your token in logs.
