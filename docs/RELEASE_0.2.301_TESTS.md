# OpenRF v0.2.301 — Phase 0G native reader listener verification

Baseline: exact cumulative v0.2.300 archive. No new feature work or 0H changes.

## Implementation and validation

- `openrf/survival_kiwix.py`: check actual Linux procfs IPv4 listening socket ownership before readiness HTTP requests and publication, and on ongoing reader status/validation. Reject unrelated and wildcard listeners, fail closed on inaccessible procfs, stop the child and revoke its session on loss of ownership. Guest and multi-archive readers reuse this implementation. Existing native Kiwix process command, native frame permissions, authentication and guest selection contracts remain unchanged.
- `tests/test_survival_kiwix_v265.py`: three additional tests (actual child socket vs unrelated listener, ownership loss revocation, no HTTP probing without verification). These are subprocess/socket tests using a substitute for Kiwix, not actual archive parsing.
- Release identifiers and cache-version test assertions updated; generated HTML rebuilt. Previous release records retained.
- Python 3.13.5: all 133 Survival Library test entries passed (including 8 native-reader substitute tests), and all 10 local authentication tests passed. Full Python suite not rerun for this narrowly scoped patch.
- Python 3.11 AST grammar checks: 352 files passed. Python compilation and generated HTML check passed. This is not a Python 3.11 runtime test.
- Node 22.16: 227/227 JavaScript suites and 97/97 first-party syntax checks passed.

## Limitations and manual testing

Actual native Kiwix, WSL procfs compatibility, browser/Electron and physical hardware remain unverified. The reader must directly own its IPv4 listening socket; wrappers that delegate the listener or environments with inaccessible procfs may be refused. This point-in-time check is not atomic with HTTP connection establishment and does not authenticate direct Kiwix HTTP access by other local processes. Existing native reader loopback and viewer sandbox configuration retained for compatibility. 0G remains open.

Install using the existing PowerShell updater and exact v0.2.301 ZIP, restart from WSL, and retrieve the per-launch credential as usual. Try opening a known valid local ZIM, navigating, searching, stopping and reopening it; try multi-archive search and explicit guest ZIM browsing if already configured. Report any native startup errors without credentials. Do not expose native Kiwix or the admin port to the LAN.
