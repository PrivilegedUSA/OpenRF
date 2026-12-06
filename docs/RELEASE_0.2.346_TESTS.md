# OpenRF v0.2.346 — Phase 0P-D route-local follow-up

Baseline v0.2.345. No routes, database schemas, mandatory runtime dependencies or features added. Existing ValueError-based Python contracts remain compatible via the dedicated subclass; expected camera job conflicts retain RuntimeError inheritance and vector resource absence retains ValueError inheritance. The following are changed, not a claim of universally safe domain error messages.

- `request_errors.py`: narrow integer parsing with fixed messages; callers distinguish parsed input from downstream service bugs.
- `routes/library.py`, `survival_*.py`: migrate authored validation rejections in library, catalog, downloads, education, migration, AI, history, models, packs, reading and native reader operations. Reject malformed query integers without echoing input. Missing library directory produces a fixed message. Remove blanket ValueError/TypeError-to-400 catches from library routes. Preserve completed AI response on optional auto-save failure; unexpected save failure emits type-only diagnostic. JSON serialization validation for saved answers is isolated. Kiwix startup cleanup preserves unexpected exception propagation; watchdog closes reader on unexpected verification errors and logs type only. Expected native-reader failure status no longer echoes raw OS exception text. No changes to Landlock or transport policies.
- `routes/weather.py`, `routes/navigation.py`, `routes/surveillance.py`, `surveillance.py`: narrow catches to authored errors and conversion guards; explicit PTZ axis type validation. Trail/track absence remains 404; existing surveillance error status is retained.
- `routes/cellular.py`, `cellular_catalog.py`, `coverage_trip.py`, `coverage_transfer.py`, `coverage_manage.py`: typed geographic and queue validation; validate feature geometry/position shapes and JSON/date/coordinate conversion explicitly. Preserve atomic import behavior; malformed input retains 400, storage errors retain 503, unexpected programming faults reach 500.
- `routes/cameras.py`, `camera_jobs.py`, `routes/maps.py`, `vector_maps.py`, `routes/mesh.py`, `routes/emergency.py`, `routes/deletions.py`, `routes/survey.py`: isolate camera JSON parse, use dedicated camera job and vector resource failure types, narrow mesh settings/emergency/reference/report rejections, isolate observation ID conversion. Preserve partial mesh history result on known storage problems; class-only diagnostic for unexpected ValueError in that optional path.
- `tests/test_request_boundary_v345.py`: three additional live HTTP tests, injecting ValueError/TypeError into nine real handler service calls, and verifying generic 500 with no raw details; malformed inputs and missing trail preserve 400/404.

## Test evidence

- Initial Survival Library run: 161 passed, one failure (completed AI answer lost when mocked optional autosave raised ValueError). Corrected optional containment with type-only logging and reran all 162 successfully. Targeted weather 58, surveillance 59, trail 6, breadcrumb 7, cameras 33, mesh history 4, emergency 16, vector maps 7, resource jobs 3, cellular 11 and coverage trip 4 all passed in development runs. These counts are not additive to a full suite and several preceded final minor amendments. Final HTTP boundary 10, vector map 7, release regression 12 and HTTP-only authentication/asset preflight passed. 395 Python sources compile. 231 JavaScript regression suites passed after version sync; API inventory and generated HTML/version checks passed.
- Full regression result: pending at time of initial documentation; see final run note below.
- Pinned Ruff/mypy, coverage gates and rendered browser tests are not claimed locally. Real hardware, Kiwix kernel enforcement, native installers, LAN and external redistribution validation remain open.

## Residual audit

The broad-catch count alone is not a quality target. There are 66 `except Exception` handlers in first-party Python (three more than v0.2.345: native reader startup cleanup/rethrow, native verification fail-closed and optional answer saving containment). The previous release's inventory is retained. Review of handler purposes identified the following groups:

| Area | Disposition |
|---|---|
| HTTP server, combined camera update, emergency outbox | Keep centralized generic boundary and independent operation containment; type-only logs. |
| Native reader and optional answer persistence | Keep cleanup/rethrow or fail-closed containment; diagnostics redacted and regressions added for route behavior. |
| Backup restore, file sockets, thread/process startup | Keep cleanup, rollback and startup failure contracts. Some adapters classify startup errors as expected failures; continue incremental audit. |
| Radio/mesh/Reticulum/SDR/weather hardware and transports | Preserve disconnect, failed/not-delivered/unknown state and safety cleanup; not validated against physical devices. |
| CLI coverage compilation | Source row diagnostics are operator CLI diagnostics, not automatically equivalent to HTTP error response handling. |
| Optional mesh dashboard/history, guest server, background monitor | Preserve partial results and bounded availability containment; audit remaining typed catch and status-field details. |
| Cellular, coverage transfer, Survival Library catalog/download/migration, national traffic, ham scan, topographic/trip download workers | Residual status-message audit: several retain raw exception text in local status or job records. Avoid claiming complete privacy redaction. Existing detailed transfer guidance is intentionally retained pending typed worker-error migration and tests. |

Some parser and availability boundaries still intentionally translate generic exceptions to fixed messages, including offline raster tile lookup, coverage inventory and mesh history read. They do not echo those arbitrary messages directly, but classification can still mask unexpected faults. The broad domain review is not an exhaustive proof of correctness, and further narrowing/worker-status redaction remains tracked for maintenance and final review. No new dependency or route-policy exceptions were introduced to bypass tests.
