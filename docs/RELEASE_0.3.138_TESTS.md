# OpenRF v0.3.138 — Phase 16K

Initial NOAA station-year prediction downloads and offline daily views. See [guide](OFFLINE_TIDE_TABLES.md). Adds three private weather routes and one additive SQLite table. No new mandatory dependency or background service. Live NOAA network and physical navigation acceptance outstanding.

## Local validation

- 36 focused Python tests passed (tide pack backend, router, bootstrap, static resources, frontend HTML and release history; 619 subtests). 77 weather-related Python tests passed (104 subtests; includes the seven new tide tests, so counts overlap). Synthetic NOAA responses only. Full Python regression not rerun.
- All 323 JavaScript test files passed. All 16 isolated Chromium viewport/theme tests passed, exercising confirmation, station-year download against fixture API, daily high/low display, hourly curve, solar/lunar context and favorite. Not full authenticated browser acceptance or physical touchscreen testing.
- 617 Python sources compiled and passed best-effort Python 3.11 grammar checks. Release identifier, private API inventory, generated HTML/runtime and release history checks passed (407 validation records, 1,642 local links).
- Synthetic upgrade from v0.3.137 passed (14 snapshot sections, six SQLite databases per stage, two verified restarts). A separate stopped-app backup and isolated recovery rehearsal preserved the synthetic tide pack and its favorite flag.
- Reconciled a pre-existing missing weather-storm entry in the startup-script contract, and registered the new tide script. Related bootstrap/static-resource tests passed.
- Existing map vector/raster hooks are reused; new marker interaction is not validated against a live map or physical navigation. No live NOAA API request, actual full-year coverage, hardware, Windows install, GitHub CI or independent security review verified. Times are UTC only. No bulk regional station catalog, automatic downloads, or current water level measurement.

Changed feature sources: `openrf/tide_tables.py`, `openrf/storage.py`, `openrf/routes/weather.py`, `openrf/static/weather-tides.js`, weather tab integration, existing map hooks and layer controls, CSS and generated frontend/runtime, static manifest, startup contract, search keywords, version identifiers, API index, roadmap/changelog and documentation. New tests: `tests/test_tide_tables_v3138.py`, `tests/test_weather_tides_v3138.js`, `tools/check_tide_layout.py`; updated router count.

Next: 16M construction geometry and material estimators. 16L remains deferred.
