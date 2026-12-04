# OpenRF v0.2.312 — Phase 0H messaging cleanup

Baseline: v0.2.311, verified bundle manifest and ZIP integrity. Preserve all 1,084 baseline project files. Changed backend implementation: mesh.py, meshcore_radio.py, reticulum_lan.py, mesh_connections.py, bluetooth_files.py, routes/mesh.py and server.py. Frontend changes to mesh.js, meshcore.js, reticulum.js and mesh_connections.js expose retryable stopping states; other changes are version markers, generated HTML, tests and release notes. No database schema, authentication or dependency changes.

## Validation

- Initial targeted Python run: 44 tests passed; repeated 44-test run also passed. Final runs: 38 mesh tests, 61 Reticulum tests and 42 focused messaging/Bluetooth/authentication/shutdown/frontend tests, all passed (141 test entries, no skips). No ResourceWarning in the final targeted logs. Five new regression tests (one includes both mesh managers). Test doubles for SDKs and child failures, existing asynchronous fake SDK tests and existing local HTTP/socket-pair tests; not physical RF or Bluetooth testing.
- All 228 JavaScript suites passed, with no corrective rerun required. All first-party static and Electron JavaScript syntax checks passed. All 362 Python files checked against Python 3.11 grammar using Python 3.13.5. Generated index matches fragments.
- Full Python suite not rerun. Two previously observed intermittent SQLite warnings remain untraced. Native Kiwix authentication, Electron runtime, hardware, and GitHub CI validation remain outstanding.
- See PHASE_0H_RESOURCE_AUDIT.md for limitations, including SDK calls that can block and direct child process ownership rather than whole process trees.
