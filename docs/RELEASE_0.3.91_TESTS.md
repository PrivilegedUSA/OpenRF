# OpenRF v0.3.91 — Phase 13B

Base: repackaged v0.3.90, operator reported GitHub CI passed. No independent GitHub inspection in this session.

## Changed files

- `openrf/vehicle_diagnostics/__init__.py`, `protocol.py`: native read-only protocol data types, request allowlist and bounded normalized-response parser.
- `tests/test_vehicle_protocol_v391.py`: synthetic protocol cases.
- README, roadmap, integration documentation, documentation index, changelog, release metadata and generated versioned HTML.

## Scope and validation

No actual adapter, vehicle, live values, Android source/data, new dependencies, API, database migration or UI. No write/control commands. Public protocol definitions referenced in the integration plan. Transport framing and VIN remain deferred. Next: 13C.

Completed locally (Python 3.13.5, Node 22.16.0):

- 38 focused Python tests passed (10 new protocol tests, 14 previous CI/frontend contracts, 14 release builder/history checks).
- JavaScript release identifier test passed.
- 541 Python sources compile and pass the best-effort Python 3.11 grammar check; generated HTML, API inventory and release identifiers synchronized.
- Release history check: 360 validation records, 304 archived changelog entries, 1267 local documentation links.
- Installed wheel verification: 356 package files verified byte-for-byte, metadata and licenses, authenticated loopback startup, default/reduced CLI smoke and rejected unsafe startup cases.

Full Python/JavaScript regression, coverage floors, pinned lint/type checks, rendered browser, Windows extraction and GitHub matrix for this version were not run here. No physical adapter or vehicle has been tested. Release archive validation is performed separately at packaging.
