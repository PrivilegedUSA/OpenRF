# OpenRF v0.3.17 — Phase 4D validation

Regional public land boundaries and campground points. No automatic downloads, live access/availability claims, mandatory dependencies or database migration. See [Map Intelligence](MAP_INTELLIGENCE.md).

## Changed files

- Backend: `openrf/map_hazards.py`, `openrf/routes/maps.py`, `openrf/router.py`.
- UI: `openrf/static/map-intelligence.js`, `openrf/static/app.css`, `tools/frontend_html/page-map.html`, generated `openrf/static/index.html`.
- Tests: new `tests/test_map_land_camp_v317.py`, extended `tests/test_map_hazards_v315.js`, updated `tests/test_router.py`.
- Documentation: README, roadmap, changelog, API inventory, Map Intelligence, release index and this record; standard synchronized version references.

## Validation

- Four new Python tests passed, including independent caches, geometry and metadata validation, preservation on rejected replacements, source age policy, authenticated routes and lock contention.
- Extended JavaScript mock renderer tests passed, including separate emergency and land warnings, colors, details and independent visibility.
- Real provider data, rendered browser, Windows updater, GitHub CI and hardware testing not performed. Manual regional imports only; no automatic data acquisition or campsite availability.

### Release regression results

- Full Python regression: 1,293 tests run in 228.403 seconds; zero failures/errors, one skipped.
- All 244 JavaScript regression suites passed.
- Router regression: 18 tests passed; all 4 new map-land/campground tests passed.
- Python source validation: 425 files passed. Generated frontend HTML/runtime, release version, API inventory and release-history checks passed.
- Installed-wheel smoke test passed (301 files checked byte-for-byte; authenticated startup and reduced profile).
- Complete cumulative ZIP passed the release archive verifier. No hardware, Windows updater, rendered-browser, live provider or GitHub CI validation is claimed.
