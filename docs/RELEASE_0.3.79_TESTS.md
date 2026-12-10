# OpenRF v0.3.79 — Phase 12E

Baseline v0.3.78. Read-only power telemetry and conditional energy estimates; no actual power control, USB PD, reserve cutoff, firmware, persistent history, or new dependency.

Changed: power_serial.py, routes/hardware.py, router.py, drivers/expansion.py, static/power-monitor.js, hardware tabs, hardware HTML/shell and generated identifiers, tests, README, roadmap, API inventory, changelog.

Manual smoke: Hardware → USB & Sensors → Battery, solar & USB power. Save the synthetic JSON example from HARDWARE_EXPANSION.md; authorize preview. At 20% reserve expect 40 Wh above reserve and 4 h to reserve, 5 W output, zero USB input, unsupported solar. Change reserve to 70% and preview again; expect zero energy/time to reserve. Clear. Actual controller telemetry, charge/discharge, cable negotiation, off-state output, overload and thermal testing are pending.

## Validation

- Focused Python: 35 tests (power, hazard, thermal parser, expansion and router) plus 8 additional thermal HTTP, hardware manager and version tests passed.
- JavaScript: all 283 suites passed, including power panel and hardware tab regression.
- Python source compilation: 520 files; frontend HTML, runtime, release identifiers, API inventory and history checks passed.
- Installed wheel: 343 package files verified byte-for-byte; authenticated loopback startup and CLI profiles passed.
- Full Python regression, real browser rendering, pinned lint/type checks, Windows updater, GitHub CI and physical hardware not verified. Earlier interrupted broader test invocation is not counted as passed.
