# OpenRF v0.2.306 — Phase 0H download worker lifecycle

Baseline: cumulative v0.2.305 ZIP. No other subphase started.

## Changed implementation

- `openrf/topographic_download.py`, `openrf/trip_maps.py`: worker ownership, startup recovery, shutdown cancellation, final prepublication cancellation and deep-copy status.
- `openrf/national_alpr.py`, `openrf/national_traffic.py`: failed launch recovery, bounded joins, late cancellation rollback checks, ALPR decompression cancellation.
- `openrf/server.py`: close four managers and log incomplete shutdown waits.
- `tests/test_worker_lifecycle_v306.py`: seven regression tests; release identifiers, generated HTML, version assertions and roadmap updated. No schema or UI changes.

## Validation in Linux container

- Python 3.13.5: 42 targeted tests passed across 11 modules, including the seven new tests, existing topo/trip/national/regional camera suites, frontend HTTP/HTML and weather recording. A separate full weather-family run passed 58 tests (six overlap). No ResourceWarning in these targeted logs, with warnings explicitly enabled. Full Python regression suite not rerun; the two prior full-suite warning origins remain unresolved.
- Node 22.16.0: all 228 JavaScript suites and all 103 application/Electron syntax checks passed. Generated HTML current. All 355 Python files parse with Python 3.11 grammar; actual 3.11 runtime not tested.
- Offline map and Survival Library implementation untouched. Complete cumulative ZIP validated by release builder.

## Limits

Cooperative cancellation is checked before publication/commit, not an atomic cancellation guarantee. A blocked network or SQLite operation may outlive the one-second wait per manager. Regional camera shutdown, other worker lifecycles, diagnostic privacy and residual SQLite allocation tracing remain open. Native Kiwix authentication, real browser/Electron security validation and physical hardware remain deferred. No live provider downloads, hardware tests, installation or GitHub CI verified for this release.
