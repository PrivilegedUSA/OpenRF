# OpenRF v0.3.18 — Phase 4E validation

Regional water-source reference points with reported potability categories and conservative warnings. No automatic downloads, live flow, verified water quality, mandatory dependencies or database migration. See [Map Intelligence](MAP_INTELLIGENCE.md).

## Changed files

- Backend: `openrf/map_hazards.py`, `openrf/routes/maps.py`, `openrf/router.py`.
- UI: `openrf/static/map-intelligence.js`, `openrf/static/app.css`, `tools/frontend_html/page-map.html`, generated `openrf/static/index.html`.
- Tests: new `tests/test_map_water_v318.py`, extended `tests/test_map_hazards_v315.js`, updated `tests/test_router.py`.
- Documentation: README, roadmap, changelog, API inventory, Map Intelligence, release index and this record; standard synchronized version references.

## Validation

Real provider data, rendered browser, Windows updater, GitHub CI and hardware testing not performed. Manual regional imports only; no automatic acquisition or verified potability. The 30-day warning is a display policy, not a safety threshold.

- Four new Python tests passed (categories, default unknown, 30-day age policy, independent caches, invalid replacement preservation and authenticated HTTP).
- All 18 router regression tests and all 244 JavaScript regression suites passed, including separate water marker colors, independent visibility and warning text in the mock vector and raster renderers.
- All 426 Python source files passed compilation and best-effort Python 3.11 grammar checks. Generated frontend, version synchronization, API inventory and release-history checks passed.
- Installed-wheel smoke test passed: 301 package files checked byte-for-byte, authenticated loopback startup, credential rotation, offline assets and reduced profile.

- Full Python regression: 1,297 tests run in 227.855 seconds; zero failures/errors, one skipped.
- Cumulative release ZIP passed structural verification.
