# OpenRF v0.2.324 validation

Baseline: complete v0.2.323 ZIP; user confirmed its GitHub CI checks passed. This release is the initial Phase 0K batch only.

- Source checks: 379 Python files compile and pass best-effort Python 3.11 grammar checks; generated frontend and release versions synchronized.
- Existing JavaScript checks: all 103 application/Electron syntax checks and 228 regression suites passed. Modified shell launcher passes Bash syntax.
- Browser HTTP preflight: seven requests passed against a fresh authenticated loopback server, including public health, anonymous private requests, forbidden cross-origin and embedded requests, authenticated shell CSP/frame headers and empty private observation list. Server cleanup passed.
- Browser rendering: local installed Chromium 144.0.7559.96 is subject to managed URL blocking policy and fails loopback page navigation (`ERR_BLOCKED_BY_ADMINISTRATOR`). No rendered UI, touch-layout, navigation, reload or browser CSP enforcement result is claimed. The full CI browser gate remains mandatory on Python 3.11. Do not alter managed policy.
- Pinned development packages are configured; local Ruff/mypy are unavailable, and the exact CI dependency set/browser binary was not installed locally. Python 3.13.5, coverage 7.13.3 and Playwright 1.57.0 are available locally. Native Python 3.11/3.14 CI confirmation remains pending.
- Complete cumulative ZIP checked against v0.2.323: no prior managed files removed. No changes to application runtime logic or data schema. Archive staging built twice deterministically.
- Native Kiwix, Electron, actual Debian/ARM64 builds, physical hardware, third-party redistribution, residual 0H resource audit and wider 0K browser testing remain outstanding.

See [Phase 0K](PHASE_0K_BROWSER_COVERAGE.md) for reproduction and scope.
