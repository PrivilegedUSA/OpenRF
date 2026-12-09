# OpenRF v0.3.15 — Phase 4B validation

Regional local hazard snapshots only; see [Map Intelligence](MAP_INTELLIGENCE.md). No live feed, routing changes or bundled emergency data. Native hardware, Windows updater and live provider validation pending.

- Focused Python: two hazard tests and two existing repeater tests passed.
- Focused JavaScript: new hazard and previous repeater overlay suites passed.
- All 244 JavaScript suites passed in a separate regression run.
- Source compilation (423 Python files), API inventory, version synchronization, HTML/runtime generation and release history checks passed.
- Installed-wheel smoke test passed; 301 package files verified byte-for-byte, default and reduced CLI profiles, offline assets, authentication and credential rotation checked.
- Rendered Chromium check attempted, but the environment blocked loopback browser navigation (`ERR_BLOCKED_BY_ADMINISTRATOR`) before loading the app. No rendered browser pass claimed.
- Full Python discovery: 1,286 tests, one skip and one failure from the hard-coded route inventory count (308 versus 312 after adding the four hazard endpoints). Updated the expected count; the router suite and focused map tests then passed. Full discovery was not repeated after the test-only correction.
- Cumulative archive passed complete release verification. No native Pi/Windows or live emergency feed validation performed.
