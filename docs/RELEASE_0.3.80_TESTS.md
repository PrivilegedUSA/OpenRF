# OpenRF v0.3.80 — Phase 12F

Baseline v0.3.79. Additive SQLite remote profile registry, private GET/POST, dedicated Hardware → Remotes tab, six built-in planning templates, revision checks and bounded storage. No hardware control, discovery, pairing, executable commands or new dependency.

Manual smoke: refresh profiles, select IR, enter TV and non-sensitive notes, confirm and save. Refresh or restart to verify persistence. Edit, reconfirm and save; delete with explicit consent. Verify no device operation is offered.

Changed: remote_profiles.py, storage.py, hardware routes, router, remote-profiles.js, hardware tabs, HTML fragments and generated identifiers, regression tests, documentation and release metadata.

## Validation

- 105 focused Python tests passed (remote profiles, power, hazard, thermal, expansion, hardware manager, router, storage and release versions). An initial new HTTP assertion expected 413; the existing shared decoder intentionally rejects oversize bodies with 400. Corrected assertion and reran successfully.
- 7 additional frontend bootstrap and static-resource tests passed, including serving the actual scripts over HTTP. Fixed inherited missing manifest and script-order entries for thermal.js, hazard.js and power-monitor.js as well as registering remote-profiles.js. Hardware tab grid adjusted to five columns.
- All 284 JavaScript regression suites passed; 522 Python source compilation/grammar checks and generated frontend, API inventory and release history checks passed.
- Installed wheel: 345 package files byte-for-byte verified; authenticated server and installed CLI profiles passed after the manifest correction.
- Full Python suite, actual rendered browser, pinned lint/type checks, Windows updater, GitHub CI and physical hardware remain unverified. A redundant focused run was interrupted and is not counted.
