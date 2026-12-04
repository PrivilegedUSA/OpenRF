# OpenRF v0.2.311 — Phase 0H receiver lifecycle

Baseline: v0.2.310 archive manifest and integrity verified; all 1,081 prior project files retained. Eight existing backend modules changed (radio, ham_audio, ham_live, ham_scan, ham_aprs, sdr_capture, weather_rtl433, server); new receive_lifecycle.py helper and test_receiver_shutdown_v311.py. Other source changes are release markers and associated assertions. Bundled maps and Survival Library files unchanged.

## Validation

- First targeted Python run: 79 tests passed. Final targeted run: 89 tests passed (no skips, no ResourceWarning in the log), including receiver, radio, SDR survey, weather decoder, shutdown and frontend HTTP/HTML contracts. Six new tests passed, including an actual synthetic child process and injected unreapable-child, blocked-worker and startup failures. One new test initially used a Mock without __exit__; fixed the fixture and reran successfully.
- All 228 JavaScript suites passed; subsequent implementation changes were Python only. All 103 JavaScript syntax checks and 361 Python 3.11 grammar checks passed (runtime Python 3.13.5).
- Full Python regression suite not rerun. No real receiver, native Kiwix, Electron runtime or GitHub CI verification. Two earlier SQLite warnings remain untraced; absence in focused tests does not resolve them.
- No intentional interface, schema, dependency or authentication changes.
