# OpenRF v0.3.78 — Phase 12D

Baseline v0.3.77. Adds explicit lightning and radiation snapshot protocol, local historical preview, and experimental hardware panel. No calibrated safety assessment, automated alerts, live stream, database migration or new dependency. Actual hardware and firmware not supplied. See HARDWARE_EXPANSION.md for protocol and historical synthetic examples.

Changed: hazard_serial.py, routes/hardware.py, router.py, drivers/expansion.py, static/hazard.js, hardware-tabs.js, hardware HTML and shell, generated HTML/release identifiers, tests, README, roadmap, API inventory and changelog.

Manual smoke: Hardware → USB & Sensors → Lightning & radiation sensors. Save the two synthetic examples as separate files, explicitly confirm and preview. Check historical labels, reported distance, 120 CPM, missing dose, and clear. Read only from compatible authorized bridge after refreshing ports. Validate busy, unplug, timeout, stale timestamps, capability mismatch, detector calibration and real hardware separately. No reliance for life safety.

## Validation results

- Focused Python: 70 tests passed (hazard, thermal, expansion drivers and router).
- JavaScript: 282 suites passed.
- Installed wheel: 341 package files verified byte-for-byte; authenticated loopback startup and CLI profile checks passed.
- Broader request-boundary run did not finish; no result claimed. Full Python regression, browser rendering, pinned lint/type checks, Windows updater, GitHub CI and physical hardware are unverified.
- Roadmap updated to require protected USB power output, including reserve and source/sink management in Phase 12E; this release does not implement power control.
