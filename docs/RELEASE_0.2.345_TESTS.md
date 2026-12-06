# OpenRF v0.2.345 — Phase 0P-D HTTP exception architecture

Baseline: v0.2.344. Fourth planned [external review remediation](PHASE_0P_EXTERNAL_REVIEW.md) batch, central boundary delivered, residual validation/catch migration open.

## Implementation

- `openrf/request_errors.py`: dedicated request rejection class (subclass of ValueError for compatibility with direct Python callers). Only authored client-safe messages are intended for this type. Migrated explicit guards in route modules and selected domain validation functions, retaining status/validation behavior. Do not classify arbitrary Python exceptions by message or treat all ValueError/TypeError as user errors.
- `openrf/server.py`: shared error boundary for GET, DELETE, early and normal POST, after admission in the original handlers. Body decoder rejects malformed length, incomplete data, invalid JSON and unsupported content type with explicit safe messages. The normal POST global generic ValueError/TypeError mapping is removed. Unexpected unhandled errors log class only and return a generic 500; disconnects and responses that already began are closed, not followed by a second response. The local Host, Origin, authentication, response policies and routing order are unchanged.
- `openrf/routes/library.py`: independently registered early sharing start, sharing stop, portable export and portable restore handlers with shared confirmation guard, no path-segment action dictionary. Existing public path/method/response contracts retained, including explicit cleartext consent and no automatic TLS fallback. Unexpected errors in these four handlers reach the new boundary.
- `openrf/routes/cameras.py`, `maps.py`, `emergency.py`: redact unexpected combined camera update failure and emergency send exception; preserve their legitimate partial-result and queue-state containment. Raster tile fallback catches SQLite errors instead of all Exception; selected raw map, terrain and camera binary uploads distinguish authored rejection from storage failure (503 generic) and unexpected unhandled faults. CHIRP parser no longer echoes arbitrary conversion text, while authored validation messages are retained.
- `docs/API_ROUTES.md`: regenerated against the four renamed handler registrations; all 342 declarations retained. No new endpoints, schema or runtime dependency changes.

## Test evidence

- First development-snapshot full Python run: 1,218 tests executed, 4 failures and one skipped (unsupported Landlock kernel); 1,213 passed. The failures exposed expected invalid input still classified as 500 in Bluetooth, CAT and navigation, and a CHIRP validation message inadvertently replaced with a generic parser message. Corrected and reran all four affected test modules successfully (Bluetooth 10, CAT 11, navigation 4, camera/CHIRP 3); geocoder configuration 5 also passed. This was not a fresh full run on final source.
- Seven new real HTTP regression tests passed, including all four dispatch stages with injected ValueError/TypeError/RuntimeError/KeyError, authentication before early dispatch, malformed JSON/length, explicit request rejection, partial-response closure, sharing dispatch separation and actual binary upload storage/programming fault redaction.
- Additional targeted final upload suites: offline maps 4, tile archive 8, terrain API 2, terrain HGT 4, terrain/power API 2, national ALPR 7. Router 18, authentication 13 and release 12 also passed in targeted runs.
- All 231 JS suites passed after version sync; HTTP-only security and map-asset preflight passed. 395 Python source grammar/compilation checks, API route inventory and release sync passed. Pinned Ruff/mypy, coverage, and real rendered Chromium not run here. No full-suite pass on the amended release claimed.

## Broad exception audit and remaining work

The HTTP-facing bare `except Exception` boundaries were reviewed. Keep server cleanup (retain lock/retry cleanup), centralized request translation (fault isolation), combined camera jobs (independent partial result) and emergency outbox finalization (preserve not-delivered status), with class-only diagnostics. Removed the broad raster tile fallback in favor of a SQLite-specific catch. These are not proof that all application errors are correctly classified. Legacy route-local catches around Survival Library, surveillance, cellular, weather, mesh, navigation and other input/data parsers still need incremental migration; some may still echo raw errors or report a bug as 4xx. Avoid claiming complete error redaction or replacing every catch mechanically. Explicit domain error messages and raw status fields require further privacy audit. The domain-wide catch inventory below is an index for that audit, not a completed line-by-line safety classification. Worker/transport, parser, optional-device, retry and shutdown boundaries have different recovery requirements; retain bounded containment where needed and migrate actual swallowed programming faults to safe diagnostics with regression fixtures.

Current AST inventory: 63 bare `except Exception` handlers (excluding vendored QR); 59 outside the four reviewed HTTP/server boundaries.

| File | Count |
|---|---:|
| `openrf/bluetooth_files.py` | 3 |
| `openrf/camera_jobs.py` | 2 |
| `openrf/cellular_catalog.py` | 2 |
| `openrf/coverage_compact.py` | 1 |
| `openrf/coverage_transfer.py` | 1 |
| `openrf/emergency_backup.py` | 1 |
| `openrf/fcc_coverage.py` | 1 |
| `openrf/ham_aprs.py` | 1 |
| `openrf/ham_bluetooth.py` | 1 |
| `openrf/ham_scan.py` | 2 |
| `openrf/mesh.py` | 4 |
| `openrf/mesh_dashboard.py` | 2 |
| `openrf/mesh_monitor.py` | 1 |
| `openrf/meshcore_radio.py` | 8 |
| `openrf/national_alpr.py` | 1 |
| `openrf/national_traffic.py` | 2 |
| `openrf/public_mesh.py` | 1 |
| `openrf/radio.py` | 1 |
| `openrf/restore.py` | 1 |
| `openrf/reticulum_lan.py` | 7 |
| `openrf/reticulum_resources.py` | 1 |
| `openrf/routes/cameras.py` | 1 |
| `openrf/routes/emergency.py` | 1 |
| `openrf/sdr_capture.py` | 1 |
| `openrf/server.py` | 2 |
| `openrf/survival_catalog.py` | 2 |
| `openrf/survival_downloads.py` | 1 |
| `openrf/survival_migration.py` | 1 |
| `openrf/survival_sharing.py` | 1 |
| `openrf/topographic_download.py` | 2 |
| `openrf/trip_maps.py` | 2 |
| `openrf/weather_recording.py` | 4 |
| `openrf/weather_rtl433.py` | 1 |

## Acceptance limits

Full final-source CI and remaining local-catch migration/audit are still needed before describing 0P-D as fully complete. Native Kiwix filesystem enforcement/authentication, real LAN sharing and hardware tests from earlier batches are unchanged and open. Expansion roadmap and archived Android code are preserved. Do not infer deployment readiness from this patch.
