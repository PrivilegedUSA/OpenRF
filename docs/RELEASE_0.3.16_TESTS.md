# OpenRF v0.3.16 — Phase 4C validation

Regional earthquake event and flood area snapshots; no live feeds, new mandatory dependencies or database migration. See [Map Intelligence](MAP_INTELLIGENCE.md). Physical, Windows updater and provider validation pending.

- Focused Python: 25 tests passed (new earthquake/flood cases, prior hazards/repeaters and router regression), including authorization, rejection of malformed geometry and values, preservation on invalid replacement, independent caches and lock contention.
- JavaScript: all 244 regression suites passed, including extended vector/raster mock rendering, style reset, layer isolation, literal details and non-live warnings. The new test initially needed to await the explicit reload handler; corrected test then passed. No rendered browser run was performed.
- Python source checks: 424 files compiled and passed best-effort Python 3.11 grammar checks; generated HTML/runtime, synchronized versions, API inventory and historical documentation checks passed.
- Installed wheel: 301 package files verified byte-for-byte; authenticated loopback startup, reduced/default profiles, offline assets, credential rotation and shutdown passed.

## Changed files

- Backend: `openrf/map_hazards.py`, `openrf/routes/maps.py`, `openrf/router.py`.
- UI: `openrf/static/map-intelligence.js`, `openrf/static/app.css`, `tools/frontend_html/page-map.html`, regenerated `openrf/static/index.html`.
- Tests: new `tests/test_map_earthquake_flood_v316.py`, extended `tests/test_map_hazards_v315.js`, updated `tests/test_router.py` inventory expectation.
- Documentation: README, roadmap, changelog, bundle format, API inventory, Map Intelligence guide, release index and this record. Canonical version and generated version references synchronized by the standard tool.

- Full Python discovery: 1,289 tests run in 222.249 seconds; 0 failures/errors, 1 skipped.
- Complete cumulative archive checked with the standard release builder/verifier; no Windows updater, GitHub CI, live provider or physical field pass claimed.
