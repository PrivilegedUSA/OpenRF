# OpenRF v0.3.21 — Phase 4H validation

Independent regional trail line and reported elevation point references, source metadata, 90-day warnings and vector/raster rendering. Existing GPX, HGT and route elevation tools retained. No automatic downloads, verified access, continuous terrain grids, mandatory dependencies or database migration. Garage/gate control and OpenAutoDiag integration remain planned.

## Changed files

- Backend: `openrf/map_hazards.py`, `openrf/routes/maps.py`, `openrf/router.py`.
- UI: `openrf/static/map-intelligence.js`, `openrf/static/app.css`, `tools/frontend_html/page-map.html`, generated `openrf/static/index.html`.
- Tests: `tests/test_map_terrain_v321.py`, `tests/test_map_hazards_v315.js`, `tests/test_router.py`.
- Documentation: README, changelog, roadmap, Map Intelligence, API inventory, release index and synchronized version references.

## Validation

- 36 focused Python tests passed, including four new tests, router and existing GPX/HGT/terrain API tests. Mock vector/raster regression passed.
- Real provider data, rendered browser, native hardware, Windows installation and GitHub CI not verified.
- To reproduce: `bash tools/test-openrf-linux.sh` from the clean project root.
- All 244 JavaScript suites passed; 429 Python sources compiled and passed best-effort Python 3.11 grammar checks. Generated HTML, synchronized version, API inventory and release history checks passed.
- Installed-wheel smoke test passed: 301 package files verified byte-for-byte; authenticated local startup, offline assets, credential rotation, shutdown and reduced profile.

- Full Python regression: 1,309 tests run in 228.991 seconds, zero failures or errors, one skipped.
