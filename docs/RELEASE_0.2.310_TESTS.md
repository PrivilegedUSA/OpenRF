# OpenRF v0.2.310 — Phase 0H guest and recording shutdown

Baseline: v0.2.309, manifest and integrity verified. Seven backend files changed: server, library routes, survival sharing, guest ZIM, Kiwix reader, recording and live motion. One frontend behavior file changed (survival-library.js); other changes are version markers, tests and docs.

## Validation performed

- Targeted Python regression run: 226 tests, all passed, no skips or ResourceWarning. Survival Library, surveillance, server shutdown, HTTP drain, auth and frontend HTTP/HTML checks. This run preceded the final guest launch ownership adjustment and two new tests.
- Final focused run: 21 tests passed, covering guest sharing, guest ZIM, HTTPS and all seven new fault-injection tests. No ResourceWarning. Actual loopback guest requests and simulated native subprocess failures; existing synthetic FFmpeg recording tests passed in the broader run. No real camera or native Kiwix validation.
- All 228 JS suites passed, then the updated guest UI assertion passed in a targeted retest. 103 JS syntax checks and 359 Python 3.11 grammar checks passed (runtime 3.13.5).
- All 1,079 baseline files retained. Bundle manifest and archive integrity checked after packaging. No full Python regression suite this patch. No install or GitHub CI verification.

## Remaining work

Shutdown remains cooperative, not a global deadline. Timer lifetimes, schedule ownership and remaining hardware/native subprocess contracts still need review. The previous two SQLite warnings did not appear in the targeted runs; their origins are unknown. Native Kiwix authentication and physical/browser/Electron verification remain deferred. No schema, login or dependency changes.
