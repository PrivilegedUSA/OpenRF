# OpenRF v0.2.307 — Phase 0H regional worker and server cleanup

Baseline: complete cumulative v0.2.306 bundle. This release remains within 0H.

## Changed files

- `openrf/camera_jobs.py`: cooperative cancellation, bounded worker join, closed-state guard and controlled error text.
- `openrf/camera_catalog.py`: cancellation checkpoints during processing and before/after SQL writes; preserve transaction rollback and sanitize unexpected provider exceptions.
- `openrf/static/camera-layers.js`: show cancelled regional import separately from failed.
- `openrf/server.py`: close initialized services on startup failure; isolate shutdown exceptions, preserve dependency order, close acquired recovery lock and listener, limit unexpected HTTP failure logs to exception type.
- `tests/test_shutdown_v307.py`: six new regression tests. Release identifiers, generated HTML, version-dependent test assertions and roadmap updated.

## Validation

- Full ordinary Python regression run: 1,047 tests, no failures, errors or skips (180.430 seconds). ResourceWarning explicitly enabled. Two unclosed SQLite connection warnings recurred during `test_live_messaging_owner_blocks_background_weather_usb`; allocation origin remains unknown. These are not established as weather-code leaks.

- Final focused Python run: 47 tests passed, including all six new tests, existing regional import and national/map lifecycle tests, authentication, frontend HTTP assets and generated HTML. No ResourceWarning observed in this run.
- JavaScript: all 228 regression suites passed on the complete rerun after correcting four escaped cache-version assertions. All 103 application/native script syntax checks passed.
- All 356 Python source files parse with Python 3.11 grammar; Python 3.13.5 runtime used here, not actual 3.11.
- Allocation-traced full Python run was interrupted after a subprocess import timeout and a timing-sensitive radio test failure. Both passed in the ordinary configuration. Warning allocation origins remain open.
- All 1,073 prior installable files retained. Survival Library implementation, Field Toolkit and bundled database resources unchanged. No schema or login changes.

## Limits

Cooperative cancellation cannot interrupt a blocked network or SQLite call. Cancellation racing transaction commit may lose. The recovery lock is still released even if a worker outlasts its bounded wait. Other service-specific close methods, in-flight HTTP requests, shutdown dependency coordination and error paths remain open audit items; the new best-effort cleanup is not an assertion of complete graceful shutdown. Native Kiwix authentication and native browser/Electron/hardware validation remain deferred. No user installation or GitHub CI verified for this release.
