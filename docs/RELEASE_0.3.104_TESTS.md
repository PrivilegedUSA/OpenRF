# OpenRF v0.3.104 — Phase 14E

Base v0.3.103. [Integration details](ROAMRF_INTEGRATION.md).

## Scope

Additive private animal history policy and fix tables, opt-in future accepted GPS fixes, retention and global cap, historical review/export/clear, and selected-animal trails on the existing vector/raster map. No separate map, Android code, dependency, automatic uploads, safe zones, alerts or new hardware support. History and export are not encrypted; clearing rows is not secure erasure. Retention is enforced on startup, accepted reports and history operations rather than an independent timer. Default seven days, configurable 1–30, cap 20,000 across animals. Review/map newest 1,000; export all retained records for the selected animal. Dashed segments are illustrative straight links, not reconstructed paths; no connections across conflicts, assignments, policy generations, dateline or gaps greater than 180 seconds. No backfill of cached or pre-opt-in fixes. Historical data is not direct contact or verified location.

## Validation

Python 3.13.5 and Node 22.16.0. Full Python inventory in eight parallel groups: 1,689 tests, 1,684 passed, 3 skipped, two failures. Existing guest ZIM browsing test returned HTTP 503 instead of 200; existing network-history rate-limit test returned 409 instead of 429. Both passed on individual isolated reruns, with no changes to those modules. Parallel timing sensitivity is suspected, not proven. A final additional authenticated-history HTTP test and existing focused animal tests were run after correcting the HTTP test's attempt to parse a non-JSON rejection response: 15 focused tests passed, including all four new history tests. Across distinct tests: 1,690 exercised, 1,687 passed either initially or on rerun, 3 skipped; no unresolved failed tests. Not a single clean parallel run.

All 296 pre-existing JavaScript regression suites passed; the new trail suite and two affected existing animal suites passed again after final frontend edits (297 distinct suites). Mocked trail tests cover vector/raster render, same-map style recreation, renderer replacement, gaps, conflict, generation/assignment boundaries, disable and obsolete response cleanup. No rendered-browser test. 564 Python sources compiled and passed best-effort Python 3.11 grammar checks. Generated HTML/runtime, release identifiers, route inventory and 1,347 documentation links checked. Synthetic upgrade from v0.3.103 passed: 14 snapshot sections, six SQLite databases per stage, two verified restarts; targeted history tests verify new schema persistence independently. Windows updater not executed.

No GitHub CI, physical receiver, actual collar/firmware compatibility, browser rendering, touchscreen, installed wheel, Windows installation or coverage certification claimed. Standalone RoamRF unchanged.

Changed functional files: `openrf/animal_tracking/history.py`, `positions.py`, `profiles.py`, `openrf/routes/animals.py`, `openrf/router.py`, `openrf/static/animal-map.js`, `animal-tracking.js`, `app.css`, generated HTML and two frontend fragments. Added history Python and JavaScript tests; updated route count expectation, API inventory, roadmap, changelog, README, release notes and synchronized version markers.
