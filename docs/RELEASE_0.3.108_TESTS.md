# OpenRF v0.3.108 — Phase 14I

Base v0.3.107. Experimental direct USB configuration only. See [integration](ROAMRF_INTEGRATION.md).

## Validation

Python 3.13.5 and Node 22.16.0. Eight parallel groups covered 322 Python test modules: 1,707 tests, three skipped, no failures or errors. After adding the busy guard and two additional tests, 42 focused tests passed (including nine configuration tests and mesh, router, position and telemetry regressions). Distinct tests across initial and final focused runs: 1,709, of which 1,706 passed and three skipped. All 300 prior JS suites and the new configuration UI suite passed. 570 Python sources compile and pass best-effort 3.11 grammar checks. HTML and release markers synchronized, API inventory and 1,373 local documentation links verified. Synthetic upgrade from v0.3.107 passed twice; 14 snapshot sections, six SQLite databases per stage, two restarts per rehearsal. Final ZIP built and checked with existing deterministic release tooling; no Windows updater execution.

Configuration coverage: target/role validation, missing SDK config, stale/reassigned enrollment, expiry, same-value no-write, range/type checks, one-time review, preservation of other fields, write exception uncertainty, matching/mismatching reconnect comparison, concurrent operation exclusion and authenticated HTTP gates. Mocked SDK and DOM only; actual Meshtastic SDK is not installed here.

## Limitations and decisions

No over-the-air configuration or arbitrary device settings. Direct USB and explicit authorization only. Bound 120–86400 seconds, 60-second review token. SDK writes entire position section; comparison requires explicit reconnect, not same mutable SDK cache. Initial read uses the existing SDK connection snapshot; no separate fresh probe. A single attempted change is retained in process memory until compared or replaced. No automatic retry, verified identity, firmware acceptance, GPS sampling guarantee or RF reachability. A profile revision is checked immediately before dispatch, not throughout the device operation. User must reconnect normal receiver after setup; different reporting intervals can affect alert thresholds. No real SDK/device, rendered-browser, installed-wheel, coverage certification, Windows or GitHub CI verification. No separate tracking map, DB migration or new dependency.

Functional changes: `openrf/animal_tracking/configuration.py`, `openrf/mesh.py`, `openrf/routes/animals.py`, `openrf/router.py`, `openrf/static/animal-tracking.js`, `tools/frontend_html/page-animal-tracking.html`, generated `openrf/static/index.html`. New configuration Python and JS tests, route-count expectation and API inventory updated, plus release markers, README, roadmap and changelog.
