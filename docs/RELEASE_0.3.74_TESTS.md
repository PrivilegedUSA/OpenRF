# OpenRF v0.3.74 — Phase 11H

Baseline v0.3.73. One additive local text verification ledger, no new routes or mandatory dependencies. Verification now consumes a sender/nonce record transactionally; preparation remains non-mutating. No text/key persistence, trust, freshness or delivery claim. Fail closed at 4096 records, no eviction. Aggregate count in diagnostics.

Changed: `openrf/device_messages.py`, `openrf/storage.py`, `openrf/device_diagnostics.py`, `openrf/static/app-settings.js`, `tools/frontend_html/page-settings.html`, generated HTML, `tests/test_device_messages_v369.py`, `tests/test_device_messages_v369.js`, `tests/test_device_diagnostics_v373.js`, release metadata and documentation.

Manual smoke: on two disposable installations enroll both cards and exchange one text envelope using a separately shared random test key. Verify once; repeat, restart, remove/re-enroll peer and repeat again; confirm refusal. Verify a new envelope and inspect aggregate diagnostics count. Wrong keys must not consume nonces. A cleared or lost response does not undo successful verification. Journal and sensor import workflows remain separate. Do not use real sensitive data.

Validation: 28 focused ecosystem Python tests and two affected JavaScript suites passed initially. Broader checks recorded below. No independent audit, rendered-browser, Windows, physical Pocket, native networking or GitHub Actions verification. No freshness guarantee; earlier unrecorded envelopes and database rollback/downgrade can bypass duplicate history.

Final validation: 85 focused Python tests passed (including 28 ecosystem tests, four new replay tests, router/auth/request boundary, release and storage regression); all 279 JavaScript suites passed. Source validation: 511 Python files; generated HTML, version synchronization, 365-route inventory and release history passed. Installed-wheel smoke passed with 336 packaged files verified byte-for-byte, authenticated startup and shutdown. Full Python regression, pinned lint/type checks, rendered browser, independent audit, Windows, physical hardware and GitHub Actions not run.
