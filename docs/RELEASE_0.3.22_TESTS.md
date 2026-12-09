# OpenRF v0.3.22 — Phase 4I validation

Read-only inventory of 13 local Map Intelligence snapshots. No provider downloads, basemap readiness or geographic coverage verification; no new dependencies or database migration. Existing overlay and import workflows retained. Garage/gate control and OpenAutoDiag integration remain planned.

## Changed files

- Backend: `openrf/map_intelligence_status.py`, `openrf/map_hazards.py`, `openrf/routes/maps.py`.
- UI: `openrf/static/map-intelligence.js`, `openrf/static/app.css`, `tools/frontend_html/page-map.html`, generated `openrf/static/index.html`.
- Tests: `tests/test_map_intelligence_status_v322.py`, `tests/test_map_intelligence_status_v322.js`, `tests/test_router.py`, existing repeater and hazard JS mock fixtures.
- Documentation: README, changelog, roadmap, Map Intelligence, API inventory, release index, synchronized version references.

## Validation

- To reproduce: `bash tools/test-openrf-linux.sh` from the clean project root.
- Live providers, representative real data, rendered browser, native hardware, Windows installation and GitHub CI not verified.
- 28 focused Python tests passed (inventory, repeater, trail/elevation, router); all 245 JavaScript regression suites passed, including inventory states, safe text and invalidation. 431 Python sources compiled and passed best-effort Python 3.11 grammar checks. Shell/JavaScript syntax, generated HTML, version synchronization, 333-route API inventory and release history passed.
- Installed-wheel smoke test passed: 302 package files verified byte-for-byte, authenticated stdlib-only local startup, offline assets, credential rotation, shutdown and reduced profile. Release manifest and CRC checks passed; no files removed from v0.3.21.

- Full Python regression: 1,313 tests run in 232.272 seconds, zero failures or errors, one skipped.
