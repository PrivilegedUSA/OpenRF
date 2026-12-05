# OpenRF v0.2.338 — Phase 0H stability follow-up

Baseline: v0.2.337. This patch revisits the outstanding software resource-lifetime items before Phase 0N; no schema, runtime dependency, native Kiwix authentication, or feature expansion changes.

## Changed files

- `tests/test_vector_maps.py`: close the two read-only fixture connections explicitly and assert they reject further SQL. A SQLite connection context manager alone only ends a transaction.
- `openrf/survival_library.py`, `openrf/surveillance.py`, `openrf/breadcrumbs.py`, `openrf/emergency.py`, `openrf/surveillance_recording.py`, `openrf/offline_trails.py`: protect connection configuration with explicit cleanup.
- `openrf/survival_catalog.py`, `openrf/cellular_catalog.py`: track workers; reject starts after closing; report bounded join completion; recover from construction/start failures; preserve snapshots if cancellation is observed before commit. Synchronize cellular job status and handle metadata read failure during error reporting.
- `openrf/server.py`: include catalog workers in existing retryable cleanup and recovery-lock ownership.
- `openrf/routes/library.py`: report catalog launch failure as HTTP 503 rather than an unhandled handler failure; existing paths unchanged.
- `tests/test_catalog_shutdown_v338.py`: six new regressions including blocked worker shutdown, duplicate start prevention, transaction rollback, launch failure recovery, recovery-lock retention and six post-connect setup failure injections.
- Update release notes, Phase 0 roadmap and resource audit; synchronize canonical version markers.

## Local validation

- Baseline allocation-traced suite located both recurring SQLite warnings in the regional vector tile and offline HTTP vector tile test fixtures. This diagnostic run is not an ordinary passing full suite: its unguarded diagnostic wrapper interfered with multiprocessing spawn and the Reticulum worker test timed out. No changes to Reticulum were made as a result of this diagnostic artifact.
- Independent seven-test vector-map before/after reproduction with ResourceWarning enabled and explicit garbage collection: baseline two unclosed SQLite warnings, updated zero; both seven-test runs passed. The corrected fixtures also assert explicit closure. No suppression added.
- 398 targeted Python regression tests passed with resource warnings enabled, including the six new tests and twelve release regressions; no ResourceWarning in that run. The separate seven-test final vector-map run was not counted in the 398.
- 231 JavaScript regression suites passed; shell/application JavaScript syntax, 385 Python source compilation/3.11 grammar checks, version synchronization, generated HTML, route inventory and 12 HTTP security/offline-map preflight checks passed.

- Fresh ordinary full Python regression run (Python 3.13.5, ResourceWarning enabled): all 1,183 tests passed in 186.847 seconds, with zero ResourceWarning messages. This run used normal unittest discovery, not the diagnostic wrapper.
- Deterministic complete staged bundle check and eight relative documentation links passed.

## Remaining limits

Cancellation is cooperative; a blocked provider call or a transaction already committing may outlive the shutdown wait. The server retains recovery-lock ownership while a tracked worker is still alive, and an explicit retry can complete cleanup. Do not claim a global shutdown deadline or universal leak-free behavior. The two diagnosed fixture leaks are resolved; further native/target/long-duration validation remains necessary. Native Kiwix troubleshooting, authentication and isolation remain open. No live hardware, native installer or target-device tests; no GitHub success asserted. Fresh rendered browser, coverage and pinned Ruff/mypy validation remain CI gates.

## Installation check

Use the normal cumulative ZIP updater. Confirm app startup and shutdown; if desired, explicitly refresh public catalog metadata in a test installation, then stop while it is active and verify incomplete shutdown is reported rather than silently discarding worker ownership. Avoid exercising interrupted refresh against a valuable installation without backup. Existing data is retained on cancellation observed before commit; no guarantee of interrupting an active network call.
