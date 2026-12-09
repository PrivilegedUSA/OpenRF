# OpenRF v0.3.10 — Phase 3A Network Toolkit

Add an explicit passive local network inventory to the existing Hardware / Radios & Networks field-network panel. Reuse existing authenticated local HTTP and frontend core. New private GET route, no database migrations or mandatory dependencies. See [Network Toolkit](NETWORK_TOOLKIT.md) for limits, data provenance and future phases. Operator reported v0.3.9 installed cleanly; its GitHub result was not reported.

## Validation

Four targeted Python tests and one new JavaScript harness passed: real authenticated HTTP access, cross-origin rejection, query validation, no-store, simulated OS output, unavailable tools, malformed output/timeouts, explicit UI consent, cancellation and safe rendering. A real local Linux inventory returned successfully. Broader checks are recorded below.

- All 239 JavaScript suites, 413 Python source/3.11 grammar checks, 18 router tests, five existing field-network tests, 15 release tests and 855 local documentation links passed. API inventory, generated HTML/runtime and release identifiers checked.
- Clean wheel: 292 files verified; authenticated installed startup, reduced profile, credential rotation and shutdown passed. Synthetic upgrade from v0.3.9: 14 snapshot sections, six databases per stage and two restarts verified. Windows updater not executed.
- Isolated Chromium with stubbed API responses passed at 800 and 1280 px: explicit inspection, literal HTML-like text, routes/resolvers and clear. Added corresponding authenticated browser smoke steps. HTTP preflight passed; full browser smoke could not launch the missing managed browser, and system Chromium was blocked by local policy at navigation. No security policy weakened. Fresh GitHub CI, coverage, pinned Ruff/mypy and physical WSL/Pi network validation remain outstanding.
- Existing expansion roadmap and archived Android code unchanged. No changes to hotspot activation or other radio controls.

- Full Python regression: 1,270 tests in 213.733 s, 1,269 passed, zero failures/errors, one Landlock-dependent skip. No ResourceWarnings in the captured log.
