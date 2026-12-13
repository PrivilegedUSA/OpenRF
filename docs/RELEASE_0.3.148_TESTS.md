# OpenRF v0.3.148 — Phase 18A

Initial private manual consent-scoped local check-in board and meeting points on existing Map. See [guide](TEAM_CHECKINS.md) and [approved device security plan](DEVICE_SECURITY_PLAN.md), added after Phase 19 before Phase 20. Next 18B. No new API endpoints, mandatory dependencies, migrations, persistent records or background services. No automatic collection, verified identity, participant-to-participant exchange, history or transmission. Current report ages, accuracy and aliases are operator-entered. Real transport, Pocket interoperability, GPS validation, full authenticated browser acceptance, Windows installation, GitHub CI, full Python regression and physical testing remain outstanding. The security plan is not implemented.

## Validation

- Input v0.3.147: 1,839 entries; CRC, manifest and existing structural validation passed.
- Initial JS run: 332 passed, one intentional `showPage` source hash mismatch. Corrected expected hash for the added privacy-clearing hook. Second full JS run: 332 passed, one outdated map layer jump count (new category). Updated the expected count and asserted new category; the affected test and shell hash test passed after correction. No third full run. Final team-check-in arithmetic and integration test passed.
- 11 focused Python tests and 27 subtests passed: static resources, bootstrap, release versions/history. API inventory, generated HTML, release identifiers, generated runtime and appearance checks passed. 634 Python sources compiled with best-effort Python 3.11 grammar checks. Documentation links checked with release history tool.
- 16 isolated Chromium viewport/theme combinations passed with fictional manual reports and map stubs, adding reports, consent reset, recent/last-known labels, vector/raster points, centering, removal, leaving Map and hidden document clearing. No actual map provider rendering or authenticated full application browser test. Run `python tools/check_team_checkins_layout.py --chromium /usr/bin/chromium`.
- Synthetic upgrade from v0.3.147 preserved 14 data sections and six SQLite databases across two verified restarts. Upgrade run preceded final UI refinements; no backend changes.
- Release packaging and source preservation checked separately.

Changed feature files: team-checkins.js, existing map fragment/stylesheet and script inventories, map rendering adapters and app bridge, page exit hook, generated runtime/HTML/appearance as applicable; new JS and browser tests, intentional regression expectations, roadmap, guide, release notes and version metadata. Existing auth and guest boundaries unchanged.
