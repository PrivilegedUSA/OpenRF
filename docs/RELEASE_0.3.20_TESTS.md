# OpenRF v0.3.20 — Phase 4G validation

Independent regional hospital and emergency shelter references; source-reported operator, address, contact, services, access and status. Hospital 90-day and shelter 24-hour warnings are age policies, not verification. No live availability, automatic feeds, routing, mandatory dependencies or database migration. Garage/gate control and OpenAutoDiag integration are roadmap additions only; see [roadmap](../ROADMAP.md).

## Changed files

- Backend: `openrf/map_hazards.py`, `openrf/routes/maps.py`, `openrf/router.py`.
- UI: `openrf/static/map-intelligence.js`, `openrf/static/app.css`, `tools/frontend_html/page-map.html`, generated `openrf/static/index.html`.
- Tests: `tests/test_map_facilities_v320.py`, `tests/test_map_hazards_v315.js`, `tests/test_router.py`.
- Documentation: README, changelog, roadmap, expansion roadmap, Map Intelligence, API inventory, release index and synchronized release references.

## Validation

- Four focused Python tests passed; mock vector/raster rendering test passed.
- Actual provider files, rendered browser, physical devices, Windows installation and GitHub CI not verified.
- No OpenAutoDiag source available in the baseline bundle; no integration or garage/gate transmission implemented or tested.
- All 18 router tests and all 244 JavaScript regression suites passed. 428 Python sources compiled and passed best-effort Python 3.11 grammar checks; generated frontend, release identifier, API inventory and historical release checks passed.
- Installed-wheel smoke test passed: 301 wheel package files checked byte-for-byte, authenticated loopback startup, offline assets, credential rotation, shutdown and reduced profile.
