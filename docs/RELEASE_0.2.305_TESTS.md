# OpenRF v0.2.305 — Phase 0H resource ownership and worker recovery

Baseline: cumulative v0.2.304 ZIP. No new subphase or feature expansion.

## Changes

`openrf/mesh_history.py`: close connection on failed setup. `openrf/camera_jobs.py`: recover failed worker launch; isolate nested status snapshots. Eleven test fixture modules now close SQLite connections explicitly while retaining their transaction contexts. Three new regression tests in `tests/test_resource_jobs_v305.py`. Release identifiers, generated HTML, Electron version and matching cache-version checks updated. See `PHASE_0H_RESOURCE_AUDIT.md`.

## Validation

- Python 3.13.5: `python -W always::ResourceWarning -m unittest discover -s tests -v` completed 1,034 tests in 180.403 seconds, OK, no skips. Two SQLite ResourceWarnings appeared during the late weather-recording tests; allocation origins not established. Previous v0.2.304 full-run log contained 71 such warnings under its original warning configuration. This is an observed count comparison, not a controlled measurement or proof that production is leak-free. Warnings not suppressed. Three new tests, two existing regional camera tests and four frontend HTTP/HTML tests also passed in focused runs.
- JavaScript: all 228 suites passed on complete rerun after updating four stale escaped cache-version assertions. All 103 application/Electron scripts passed syntax checks.
- All 354 Python source files parse with Python 3.11 grammar; actual Python 3.11 runtime not tested here.
- All 1,069 baseline project files retained. Offline map and Survival Library implementation unchanged. ZIP builder checks manifest, CRC and reserved paths.

## Manual testing and remaining gates

Install with existing updater and start normally. Check an explicitly requested regional camera import and history functions if enabled. No schema migration required. Remaining 0H: trace the two residual warnings, worker lifecycle/cancellation and shutdown ordering (including topo/trip and national import workers), diagnostic privacy and failure-injection tests. Native Kiwix authentication, actual native browser/Electron security testing and hardware testing remain outstanding. No claims of GitHub CI or installation success until confirmed.
