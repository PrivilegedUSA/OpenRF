# OpenRF v0.3.105 — Phase 14F

Base v0.3.104. See [integration](ROAMRF_INTEGRATION.md).

Add private safe-zone definitions, shared assignments and existing-map overlays/editor. No containment notifications or hardware control.

## Validation

Python 3.13.5, Node 22.16.0. Eight parallel Python groups completed: 1,693 tests, 1,690 passed and 3 skipped, no errors or failures. Includes three new safe-zone tests (lifecycle, geometry validation/rollback, authenticated HTTP), and prior profile/history tests. All 297 existing JS suites passed; new safe-zone suite passed, for 298 distinct suites. After final optional crosshair and page-hide cleanup changes, all four animal JS suites passed again. Mocked map tests cover filtering, renderer/style replacement, raster polygons, capture, shared membership and obsolete response cleanup. Source compilation/grammar checks: 566 Python sources. API route inventory, release versions, generated HTML/runtime and 1,353 local documentation links passed. Synthetic upgrade from v0.3.104: 14 snapshot sections, six SQLite databases per stage, two verified restarts; zone tests independently verify persistence and membership cleanup. Windows updater not executed.

## Scope and limits

64 zones maximum; circles 5–100,000 meters with 96-segment visual approximation, polygons 3–64 vertices. Reject out-of-range, crossing/touching edges, duplicate/collinear vertices and antimeridian/polar shapes. Shared membership is revision-checked and local; deletion of a profile cascades its membership only. Optional crosshair capture uses the existing map center, not GPS; no live draft preview, no drag handles, no physical fence control. Boundary display is off by default and not independently encrypted. Safe zones are not evaluated against collar fixes until 14G. The zone editor uses a native multiple-selection field; actual touchscreen ergonomics remain unverified. A confirmed request already sent can complete even if the editor is subsequently closed. No additional dependencies or copied Android code. Standalone RoamRF unchanged. No physical collar tests, actual browser rendering, installed-wheel tests, coverage certification, GitHub CI or Windows installation claims.

Changed functional files: `openrf/animal_tracking/zones.py`, `profiles.py`, `openrf/routes/animals.py`, `openrf/router.py`, `openrf/static/animal-map.js`, `app.js`, `app.css`, `tools/frontend_html/page-map.html` and generated HTML. Added Python and JavaScript zone tests, updated route count and inventory, roadmap, README, changelog and version markers.
