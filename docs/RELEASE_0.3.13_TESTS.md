# OpenRF v0.3.13 — Phase 3D Network history and integration

See [Network Toolkit](NETWORK_TOOLKIT.md). Additive private SQLite table, no new mandatory dependencies; preserve prior source, Android archive and expansion roadmap. History is per-run opt-in; bounded records, explicit retention, local historical comparison. Full raw structured report is private and not encrypted at rest. No automatic measurement, synchronization or history export. Physical network and authenticated browser validation remain outstanding.

## Validation

- Three new Python history tests passed, including real authenticated HTTP, storage failures, persistence, capacity, search/pagination, retention, malformed consent, scan cooldown and no default persistence.
- New JavaScript history harness passed (explicit consent, comparison bars, safe text, deletion confirmation), along with 18 router tests.
- Broader final validation results below.
- All 242 JavaScript suites passed after updating the legacy field-network assertion to distinguish the unchanged passive topology code from explicitly opted-in inventory saving. New history UI harness verifies separate save consent for all three entry points.
- 12 network Python tests (including the three new tests), four wireless tests, 13 local auth tests, five static resource tests, two frontend bootstrap tests and 15 release tests passed.
- 419 Python source checks; API inventory and version checks; 282 release records and 873 local documentation links verified.
- Isolated Chromium history panel at 800 and 1280 pixels: comparisons, literal untrusted text, expanding details and confirmed deletion passed with mocked responses. Real HTTP preflight passed. Authenticated rendered smoke attempted using installed Chromium but loopback navigation was blocked by administrator policy; managed Playwright executable absent. Added authenticated inventory save/list/delete exercise for CI.
- Clean wheel: 298 package files verified, default and reduced startup profiles passed. Synthetic v0.3.12 upgrade: 14 snapshot sections, six databases per stage, two restarts. Manual additive migration and encrypted snapshot round trip passed.
- No actual Windows updater execution, physical hardware measurements, fresh CI, coverage or pinned Ruff/mypy result claimed.

Full Python regression: 1,282 tests run, 1,281 passed, zero failures/errors, one Landlock-dependent skip; 219.346 seconds, no ResourceWarnings reported.
