# OpenRF v0.3.23 — Phase 5A validation

Selected-area read-only raster metadata report. No new dependencies, storage migration, downloads or verified coverage.

Changed: `openrf/offline_area_manager.py`, `openrf/routes/maps.py`, `openrf/offline_maps.py`, `openrf/static/offline-area-workspace.mjs`, `openrf/static/events-offline.mjs`, generated runtime/HTML, map HTML source, targeted tests, router/event regression expectations, version references, README, roadmap, changelog and documentation indexes.

Reproduce with `bash tools/test-openrf-linux.sh` and `python3 tools/check_python_package.py`. Native hardware, rendered browser, real datasets, Windows installation and GitHub CI not verified.

- Focused final Python regression: 60 tests passed (new area manager, existing raster/area/terrain-related workflows, map jobs, SQLite lifetime and router). Earlier focused run exposed a test helper parsing a plain-text 401 as JSON; fixed helper and reran. Final review also identified legacy default zoom metadata; added explicit declaration flag and confirmed unknown classification. Existing raster inspection behavior retained.
- All 246 JavaScript regression suites passed, including safe text, selection, failure and delayed-response isolation. Shell/JS syntax, generated frontend, synchronized version, API inventory (334 routes), release history and 433 Python source checks passed.
- Final installed-wheel smoke passed: 303 package files verified byte-for-byte; authenticated loopback server, credential rotation, offline assets, reduced profile and clean shutdown.

- Full Python regression started before the final zoom-metadata correction: 1,316 tests run in 237.068 seconds, zero failures/errors, one skipped. Final-code focused suite (60 tests), source checks and installed wheel rerun successfully after correction; full suite not repeated after correction.
