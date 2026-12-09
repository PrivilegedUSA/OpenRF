# OpenRF v0.3.19 — Phase 4F validation

Independent regional road closure/restriction snapshots, point and line geometry, source-reported details and 24-hour age warnings. No routing integration, official data adapters, live road conditions, mandatory dependencies or database migration. See [Map Intelligence](MAP_INTELLIGENCE.md).

## Changed files

- Backend: `openrf/map_hazards.py`, `openrf/routes/maps.py`, `openrf/router.py`.
- UI: `openrf/static/map-intelligence.js`, `openrf/static/app.css`, `tools/frontend_html/page-map.html`, generated `openrf/static/index.html`.
- Tests: new `tests/test_map_roads_v319.py`, extended `tests/test_map_hazards_v315.js`, updated `tests/test_router.py`.
- Documentation: README, roadmap, changelog, API inventory, Map Intelligence, release index and this record; synchronized version references.

## Validation

Manual regional imports only. Red/amber/slate colors represent reported categories, not present road conditions. The 24-hour warning is not a validity period. Rendered browser, real provider, native hardware, Windows updater and GitHub CI validation remain pending.

- Four new Python tests passed (point/line/multipart geometry, reported category defaults, source age, independent snapshots, invalid replacement preservation, authentication, locking and failed cache read).
- All 18 router tests passed. Focused mock vector/raster regression passed (separate colors, open line paths, warning, style reset and independent visibility).
- All 244 JavaScript regression suites passed; all 427 Python source files passed compilation and best-effort Python 3.11 grammar checks. Generated frontend, version synchronization, API inventory and release-history checks passed.
- Installed-wheel smoke test passed: 301 package files checked byte-for-byte, authenticated loopback startup, credential rotation, offline assets and reduced profile.
- Full Python regression: 1,301 tests run in 230.859 seconds; zero failures/errors, one skipped.
- Complete cumulative ZIP passed structural and CRC verification. Reproducible release build verified; comparison against v0.3.18 found no removed source files.
