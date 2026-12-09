# OpenRF v0.3.14 — Phase 4A Map Intelligence

See [Map Intelligence](MAP_INTELLIGENCE.md). New bounded regional repeater CSV import and cached local reference overlay. No bundled directory, online provider, radio control or inferred operational status. No new mandatory dependencies. Existing vector/raster renderers reused. Native hardware, Windows updater and live directory validation not performed.

## Validation results

- Final focused Python run: 28 tests passed, including authenticated imports, malformed-input rejection, snapshot preservation, routing and local security checks.
- Full Python discovery: 1,284 tests, one skip and one error in the initial new HTTP test helper (it attempted to decode the non-JSON unauthorized response); that helper was corrected during the run and the corrected test passed in the final focused run. A second complete discovery run was not performed.
- JavaScript: 242 suites passed in the broad run; the remaining shell-capture suite passed on rerun after updating its expected source-boundary length. All 243 suites therefore passed across the runs.
- Installed wheel: 300 package files verified byte-for-byte; authenticated startup, default and reduced CLI profiles, shutdown and offline assets passed.
- Cumulative release archive structure verified. No native Raspberry Pi, actual Windows updater, or external repeater provider test performed.
