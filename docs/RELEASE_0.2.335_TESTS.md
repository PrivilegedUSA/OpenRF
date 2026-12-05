# v0.2.335 — Phase 0M frontend efficiency

Baseline v0.2.334. Third of four planned performance batches. No endpoint, database schema, runtime dependency, authentication or CSP change. No new feature, network scan, radio action or transfer initiated by the optimization. Original expansion roadmap and legacy Android archive preserved.

## Changes

- `coverage-downloads.js`: the existing two-second interval calls the read-only job endpoint when a known job is running, pausing or cancelling regardless of visibility, or when the open panel has a rendered rectangle and its document is visible. Hidden idle/paused/failed/review panels no longer generate periodic requests. Existing explicit open/refresh/action requests remain. Reopening or returning to a visible panel resumes polling on the next scheduled tick (normally within two seconds; browser throttling may delay it). A job started independently while the panel is hidden may not be discovered until the panel is shown again; no backend transfer scheduling is changed. Running jobs bypass layout visibility checks. No global polling suspension: message unread tracking, safety/status timers and receiver workers retain their behavior.
- `vector-map-renderer.mjs`, `raster-map-workspace.mjs`, `field-breadcrumbs.js`, `offline-trails.js`: notify overlay owners when a vector renderer is created or removed. Attach immediately on script initialization (covers late listeners), detach old style listeners on replacement, retain style.load restoration and explicit redraws. A genuine style.load event permits overlay source updates even if other sources are still loading; ordinary calls retain the existing isStyleLoaded check. The prior 2.5- and 2.6-second map-attachment intervals are removed. No basemap, map data, source visibility, offline URL, GPS collection or routing behavior is intentionally changed.
- `meshcore.js`: build latest-message ID by thread once per contact sort, retaining previous ordering including unknown senders, no-history contacts and name/key tie breaks. Unread tracking, radio status, send controls and inbox poll cadence are unchanged. No persistent cache.
- `tests/test_frontend_performance_v335.js`: deterministic tests exercise production poll callback and visibility truth table, map attachment/removal/recreation and style restoration, and old/new contact sort equality. `tests/test_offline_trails_ui_v132.js` fixture now supplies the document event registration interface. Existing assertions retained.

## Reproduce operation-count comparison

From the source root: `node tests/test_frontend_performance_v335.js`.

| Operation | Before | After |
|---|---:|---:|
| Open but hidden idle coverage panel, 30 simulated interval ticks | 30 status polls | 0 |
| Visible idle panel, same ticks | 30 | 30 |
| Known running coverage job, same ticks while hidden | 30 | 30 |
| Periodic map attachment callbacks (nominal per minute, both modules combined) | ~47 | 0 |
| MeshCore thread-key inspections (202 synthetic contacts, 1,001 synthetic messages) | 2,506,504 | 1,001 |

Contact ordering matched exactly. Sort inspections count the thread lookup function inside the sorting algorithm only, not other rendering work. The nominal timer count is derived from the old 2.5/2.6-second intervals, not a measured scheduler trace. Poll callback counts are controlled Node fixtures, not real network traffic. No claim of equivalent percentage reduction in CPU, render latency, memory or battery use. Existing frontend initialization and large-map rendering beyond the targeted lifecycle work remain optimization opportunities. No global request caching or blanket lazy initialization introduced.

## Validation

- All 231 JavaScript regression suites passed after final source changes. 384 Python source/grammar checks; 12 release, 7 vector map and 10 local authentication tests passed. Generated HTML, version synchronization and route inventory checks passed. HTTP-only security and offline map asset preflight passed.
- Attempted actual Chromium smoke test with installed Chromium; local navigation failed with `net::ERR_BLOCKED_BY_ADMINISTRATOR`. Rendered tests remain enabled and unchanged in CI, including offline vector features and no-WebGL fallback. Actual browser layout/CPU/memory/power measurements are not available; no frontend browser timing improvement asserted. Full Python regression and coverage were not rerun for this frontend-only patch. Ruff/mypy and fresh CI validation pending. Existing 0G/0H/0J native/security/resource/packaging gaps remain. No physical hardware, nationwide coverage or battery tests.
- Complete archive integrity and previous managed paths verified; original expansion roadmap and archived Android files compared byte-for-byte. No updater execution or GitHub push performed here.
