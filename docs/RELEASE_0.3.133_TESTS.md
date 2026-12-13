# OpenRF v0.3.133 — Phase 16F

Baseline: complete v0.3.132 release verified (1,756 entries). See [Field Toolkit guide](FIELD_TOOLKIT.md). Additive trip plan table and atomic notification source migration; no mandatory dependencies.

## Validation

- 62 focused Python tests passed on final implementation, including nine new trip tests: authentication, malformed inputs, CRUD, stale revisions, overdue thresholds and deduplication, restart, check-in/cancel, retained location timestamp, full inbox retry, migration, worker lifecycle and isolated backup/recovery. Related inventory, notification, scheduling, router, frontend and release tests passed. Initial static delivery failed because the new script was absent from the allowlist; fixed and rerun. Initial backup fixture used a forbidden destination inside the data root; corrected and rerun.
- All 319 JavaScript test files passed; the final trip message assertions were rerun after the location timestamp refinement.
- All 16 isolated Chromium viewport/theme combinations passed, including draft creation/editing, arming, check-in, unsent message, completion/deletion, tab-exit private data clearing and horizontal bounds (synthetic API, no network). Reproduce `python tools/check_trip_planner_layout.py --chromium /usr/bin/chromium`.
- Synthetic upgrade from 0.3.132 preserved 14 snapshot sections and six SQLite databases across two verified restarts. Separate final trip backup and recovery test preserved trip records and inbox notices.
- 604 Python compilation/grammar checks, 1,602 documentation links, route inventory and version synchronization passed.
- Full Python regression was not run for this release. No independent clock, native GNSS/radio hardware, real mesh/satellite delivery, Windows installation, GitHub CI, installed-wheel rehearsal or full authenticated Chromium session was verified here.
- Main changed files: `openrf/trip_planning.py`, `openrf/storage.py`, `openrf/server.py`, `openrf/routes/automation.py`, `openrf/automation_notifications.py`, `openrf/static/field-trip-planner.js`, `openrf/static/field-toolkit.js`, `openrf/static/app-settings.js`, `openrf/static/app.css`, `openrf/static/feature-search.js`, static manifest and generated HTML/fragments, route and release docs; new tests and browser script. Construction additions in `ROADMAP.md` and `docs/FIELD_EXPANSION_ROADMAP.md`.

## Limits

Local notices only; no remote dispatch or automatic contact delivery, independent home-base monitoring, live navigation route association or automatic GNSS capture. Explicit manual draft handoff. Device clock, backend uptime, inbox capacity and sampled checks constrain alerts. Full production, hardware and offline field acceptance not established. Construction phases 16M–16N are roadmap only. Next: [16G NOAA Weather Radio alerts](FIELD_EXPANSION_ROADMAP.md).
