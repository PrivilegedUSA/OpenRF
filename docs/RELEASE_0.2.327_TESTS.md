# OpenRF v0.2.327 validation

Baseline: complete v0.2.326 bundle. The operator confirmed installation; the v0.2.326 GitHub browser result has not been supplied or independently verified in this session. This is the first planned map expansion patch in Phase 0K; CI remains a required gate.

## Changes

- Expand `tools/check_browser.py` to cover the Map workspace at 1280×800, with real fine-pointer offline vector rendering using headless software WebGL and a separate touch context with Chromium WebGL disabled to exercise the application's actual fallback. Require real rendered regional geographic features and a successful local vector tile response, not just a canvas or loaded style. The fallback must show its WebGL limitation and explicitly identify the coordinate grid as lacking basemap data.
- Seed only the disposable origin's offline vector preference, without fake GPS, map objects, tile responses, or operator data. Check viewport fit for essential map controls, destination search open/close, layer checkbox and local preference persistence on reload, offline map tools, manual observation dialog open/cancel, workspace return and an unchanged empty observations database. No route submission, scanning, downloads or observation writes. Existing HTTP, CSP, sandbox, mutation, worker and page-error gates remain; collect response errors at context level including frames/workers. Real rendered assertions remain mandatory, not optional or silently downgraded.
- Extend HTTP-only preflight to verify the bundled regional archive status, offline style's local-only tile and glyph endpoints, a real bundled tile and glyph. The regional archive is not global coverage. No application logic, database schema, runtime dependencies, CI runner or CI tool version changes apart from normal synchronized release identifiers.

## Local results and limitations

- All 379 Python source compilation / Python 3.11 grammar checks passed; version synchronization and generated HTML checks passed.
- All 12 release regression tests, seven vector map tests, one browser workspace API test, and all JavaScript regression suites passed.
- HTTP authentication/security preflight and four additional map asset HTTP checks passed using installed Playwright 1.57.0. The local Chromium rendering attempt failed on its initial navigation with `ERR_BLOCKED_BY_ADMINISTRATOR`, before any rendered UI assertions. Managed browser policy was not changed. CI must validate the actual rendered map and fallback tests; the software renderer flag is test-only and is not a physical GPU or touchscreen certification.
- Complete cumulative ZIP and reproducibility checks performed; no prior managed file removed. Full Python regression suite, new coverage measurement and pinned Ruff/mypy execution not repeated locally for this testing-only release. Native hardware, Electron, Debian, Kiwix, online mapping, route computation and Raspberry Pi validation remain outstanding. Two previously recorded SQLite resource warnings remain under 0H.
