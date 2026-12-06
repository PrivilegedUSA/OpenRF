# OpenRF v0.2.313 validation

Baseline: complete v0.2.312 source bundle. Phase 0H only. No database schema, authentication or runtime dependency changes.

- Full Python unittest discovery: 1,084 tests, passed (180.630 seconds). This run started before the final schedule stopping/re-arm UI refinement; the final surveillance suite below covers that refinement.
- Final surveillance regression suite: 59 tests, passed, including nine new ownership/failure-path tests.
- Optional Kolibri bridge and library migration suites: 10 and 8 tests, respectively, passed.
- JavaScript regression scripts: 228 passed. The affected schedule frontend test was rerun after the final refinement and passed.
- Python 3.11 grammar validation: 363 files passed under Python 3.13.5; this is not an actual Python 3.11 runtime test. JavaScript syntax: 103 checks passed. Generated frontend HTML check passed.
- Two unclosed SQLite connection ResourceWarnings recurred during the weather-recording tests in full discovery. They were not suppressed, and allocation origins remain unconfirmed.
- Real cameras, serial/RF devices, native Kiwix/Kolibri operation, Electron/Chromium and Raspberry Pi hardware have not been validated in this environment. Subprocess and thread cleanup remains cooperative and does not guarantee a global shutdown deadline or entire child-process-tree termination.

The planned 0H implementation batches are delivered, but residual validation gates remain open. Recommend reviewing those gates before advancing to 0I. See PHASE_0H_RESOURCE_AUDIT.md.
