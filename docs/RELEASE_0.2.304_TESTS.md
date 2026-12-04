# OpenRF v0.2.304 — Phase 0H SQLite resource lifetime

Baseline: cumulative v0.2.303 ZIP. Phase 0G native security gates deferred by user approval, not closed.

## Changes

Six backend modules: `offline_maps.py`, `map_areas.py`, `weather.py`, `mesh.py`, `reticulum_history.py`, `emergency_backup.py`. Explicit connection closure and setup-failure cleanup; retain transactions, queries, schemas and permissions. Seven new tests in `tests/test_sqlite_lifetime.py`. Release identifiers, generated HTML, cache references, Electron expected version and matching tests updated. See `PHASE_0H_RESOURCE_AUDIT.md`.

## Validation

- Python 3.13.5: full discovery run contained 1,031 test entries, one failure in a module-import version marker because it started before the final cache update. The final targeted run of 11 tests (seven new SQLite tests and four frontend HTTP/HTML tests, including that assertion) passed. No other failures/errors; full suite not rerun after version correction. SQLite ResourceWarnings remain elsewhere and are not suppressed.
- Node 22.16.0: 228/228 JS suites passed on final full rerun; initial failures involved version references. 103 browser/Electron JS files passed syntax checks (final changed files rechecked). Generated HTML and 353 Python files' Python 3.11 grammar checks passed. Python 3.11 runtime and actual hardware/browser/Electron/Kiwix not verified.
- All 1,066 previous project files preserved, including bundled maps and existing Survival Library implementation. ZIP builder validates manifest, CRC, reserved paths and ZIP32 format.

## Manual verification

Install with the existing updater and launch normally with `python3 -m openrf`. Test local raster maps (listing, tile display and authorized map subset creation), weather history and any enabled messaging history. Continue using the current per-launch administrator password. No schema migration is required for this patch. Do not delete data to address warnings. Phase 0H continues with warning origins, remaining resource ownership, thread safety, job cancellation and shutdown. Native Kiwix authentication and actual runtime security validation remain deferred.
