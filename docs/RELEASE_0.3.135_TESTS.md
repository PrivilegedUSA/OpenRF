# OpenRF v0.3.135 — Phase 16H

Verified baseline v0.3.134 complete archive (1,769 entries). Initial local calendar, scheduling, alarms and timers; see [Field Toolkit](FIELD_TOOLKIT.md). Two additive tables plus atomic compatible inbox-source migration; one bounded local monitor, no new mandatory dependency or remote service.

## Validation

- Related Python tests: 101 passed (636 subtests), including 12 new schedule tests, related inventory, trip, inbox, router, server and worker lifecycle tests. Synthetic tests for recurrence, restart, full-inbox retry, validation, import, inventory authorization, backup/recovery, HTTP auth and shutdown. No full Python regression.
- All 321 JavaScript regression files passed on the final source, including recurrence and limited ICS round-trip tests. An initial invalid-date test accidentally replaced a UID instead of DTSTART; corrected test passed. All 16 isolated viewport/theme checks passed before adding the optional view chime; final recheck completed 13 combinations before execution was interrupted. No audible audio verification. The new view chime is optional and does not affect backend notices. Reproduce the layout checks with `python tools/check_schedule_layout.py --chromium /usr/bin/chromium`.
- Synthetic upgrade from v0.3.134 preserved 14 snapshot sections and six SQLite databases per stage across two restarts. Separate schedule backup/recovery preserved records, armed state, inventory opt-in and inbox history.

Changed: `openrf/field_schedule.py`, storage, server, automation routes and inbox, new schedule frontend, Field Toolkit tabs, Overview widget and search, source HTML fragments/script order and generated index/styles, static resource manifest, route count/inventory, related regression tests and new isolated schedule layout tool. Release metadata and roadmap updated. Existing updater, separate data stores, trip monitor, radio tools and backup formats unchanged.

## Limits and next

Fixed UTC recurrence; no DST-aware wall-clock scheduling, monthly recurrence, full ICS semantics, calendar trip-date overlay, sunrise-relative alarms, multi-person rotation generation or mesh shift reminders. Backend local notices only; optional chime is view-bound and may be blocked or missed. No native alarm audio, screen-off, sleep/shutdown, actual touchscreen, Raspberry Pi, full authenticated browser, Windows updater or GitHub CI validation. Device clock is not independently verified. Next 16I — Emergency Medical ID.

Python compilation/grammar (610 sources), route inventory (418 routes), version and HTML/appearance synchronization and documentation checks (1,619 links) passed. ZIP integrity, manifest and source preservation are verified during final packaging.
