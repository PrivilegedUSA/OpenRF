# OpenRF v0.2.318 validation

Baseline: cumulative v0.2.317 ZIP; Phase 0I only.

- A targeted Python run exercised 254 test entries across mesh, Reticulum, emergency, optional features, serial/weather, router, authentication and server tests. 253 passed; one multiprocessing spawn test errored because the runner was launched via stdin. Both tests in that module passed on retest with `python -m unittest discover -s tests -p 'test_reticulum_stamp_worker_v164.py'`. No production code changes were required for that retest.
- Final optional feature suite: 16 passed, including four new tests for disabled transport route guards, partial availability, atomic queue preservation, active serial ownership and all 27 disable IDs together. The last new fixture initially used a nonexistent `/api/device` path; corrected to `/api/device/storage`, then the complete optional suite passed. Thus 255 distinct targeted test entries covered across runs (not a full Python discovery run). No observed ResourceWarning in the completed targeted logs.
- All 228 JavaScript suites passed; 103 first-party static/Electron script syntax checks and 368 Python 3.11 grammar checks passed on Python 3.13.5. Generated HTML verification and source compilation passed. Actual Python 3.11 runtime, GitHub CI, real browser/Electron and physical transport testing remain unverified.
- No new dependencies, schema changes or runtime module toggles. Native Kiwix authentication, intermittent earlier SQLite warnings, subprocess cleanup validation and remaining native service isolation still open. No measured memory reduction.
