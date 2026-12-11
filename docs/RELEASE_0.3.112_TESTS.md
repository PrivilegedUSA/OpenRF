# OpenRF v0.3.112 — Phase 14M initial exchange and sidebar fixes

Base v0.3.111. See [integration](ROAMRF_INTEGRATION.md).

## Changes

- Fixed Vehicle Diagnostics routing: `vehicle` was absent from `VALID_PAGES`, so `showPage` fell back to Map. Added regression coverage comparing all sidebar page IDs to the actual registry, plus invocation of the real `showPage` function.
- Replaced the double-paw emoji and generic vehicle glyph with single paw and front-view car SVGs using `currentColor` for consistent themes. No separate map.
- Added `openrf/animal_tracking/exchange.py`, authenticated `/api/animals/exchange`, bounded receipt schema, and private `animal-exchange.js` workspace controls. Source format derived from the supplied RoamRF v0.1.25 `RoamRfProfileStore.kt` and its zone/profile validators. No Kotlin code copied. Import inserts new records atomically, rechecks conflicts/digest under a transaction, and explicitly omits retained fixes. Export excludes credentials, notes, scopes, direct/relay assignments, history and monitoring settings.

## Validation

Python 3.13.5 and Node 22.16.0. Eight parallel regression groups (326 Python test modules): 1,731 tests, 1,728 passed, 3 skipped, zero failures/errors. Six focused tests rerun successfully after requiring canonical Meshtastic receiver scopes. 305 JavaScript suites passed in the broad run; an additional new exchange UI suite and the sidebar suite passed in the final focused run (306 total distinct suites). Focused cases cover read-only preview, shared zones, polygon roundtrip, stale preview, atomic conflict rejection, duplicate persistence after restart, invalid input and authenticated/cross-site API boundaries; UI tests cover consent, invalidation, late responses, cleanup and private export. 577 Python compilation and best-effort Python 3.11 grammar checks passed; generated frontend HTML/runtime, source metadata, shell/JavaScript syntax, API inventory and documentation links checked. Synthetic upgrade from v0.3.111 passed: 14 snapshot sections, six SQLite databases at each stage, two restarts. Windows updater not executed.

Targeted Chromium navigation attempt was blocked before the page loaded (`ERR_BLOCKED_BY_ADMINISTRATOR`); rendered browser behavior remains unverified. The initial mounted RoamRF ZIP copy was incomplete; the original uploaded bytes were recovered and extracted successfully before source inspection. No new hardware, real collar, Android, installed wheel, coverage floor, Windows or GitHub CI validation. User reported v0.3.111 installed and animal tracking appeared to work; their GitHub run was still underway at the time of the report.

## Decisions and outstanding work

Only v5 RoamRF profile-store JSON, at most 2 MiB. Explicit receiver scope in `meshtastic-a1b2c3d4` form for collar enrollment. All-or-nothing import, case-insensitive existing name checks, cross-scope collar conflict refusal, and 4096 durable import-ID receipts surviving profile deletion. Export creates fresh UUIDs and refuses unsupported geometry or profile metadata; no automatic sync or conflict merging. Actual Android file transfer is not implemented by RoamRF v0.1.25. Retained fixes are excluded rather than ingested as current position or receiver evidence; historical position exchange and full backup restoration remain deferred. Existing OpenRF history export is unchanged. Private data is not independently encrypted; use local private files. Phase 14N remains the next integration-validation batch.

Run focused checks: `PYTHONPATH=.:tests python -m unittest test_animal_exchange_v3112 -q`, `node tests/test_animal_exchange_v3112.js`, `node tests/test_vehicle_sidebar_v3112.js`. Full regression: `bash tools/test-openrf-linux.sh`.
