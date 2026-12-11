# OpenRF v0.3.109 — Phase 14J

Base v0.3.108. Experimental manual private gateway exchange only. See [integration](ROAMRF_INTEGRATION.md).

## Validation

Python 3.13.5 and Node 22.16.0. Eight parallel groups, 323 test modules: 1,715 Python tests, 1,712 passed, three skipped, zero failures/errors. All 302 JavaScript regression suites passed. Six new gateway Python tests and one new mocked UI test passed; the latter reran successfully after instructional text changes. Shell and application JavaScript syntax checks passed. 572 Python sources compiled and passed best-effort Python 3.11 grammar checks; generated HTML, release identifiers, API inventory and 1,378 local documentation links checked. Synthetic upgrade from v0.3.108 passed, covering 14 snapshot sections, six SQLite databases at each stage, and two restarts. No Windows updater execution.

Gateway tests cover two independently enrolled repositories, authenticated HTTP boundaries, tampered tags, wrong keys, stale/future timestamps, malformed or duplicate fields, missing peers, scope and assignment retirement, conflict withholding, persistent duplicate handling and original report receipt. The UI test verifies explicit authorization, key clearing, local-only source selection and suppressing late results after leaving the workspace.

## Limitations

No automatic transport, encryption, network listener, telemetry forwarding, remote collar control, failover, real hardware, Windows, rendered-browser, installed-wheel or GitHub CI verification. Dedicated per-operation shared key is not stored by this feature; signed text contains private coordinates. A 15-minute age limit and distinct gateway scope were selected for initial implementation. The destination must be enrolled before the fix was measured. No new dependencies or DB schema.

Functional changes: `openrf/animal_tracking/gateway.py`, `openrf/routes/animals.py`, `openrf/router.py`, `openrf/static/animal-tracking.js`, `openrf/static/animal-map.js`, `tools/frontend_html/page-animal-tracking.html`, generated HTML, gateway Python/JS tests, route expectation and API inventory, documentation and release metadata.
