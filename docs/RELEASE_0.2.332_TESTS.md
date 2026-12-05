# v0.2.332 — Phase 0L final documentation patch

Baseline: v0.2.331. Planned Phase 0L implementation delivered; fresh GitHub CI not independently confirmed. No runtime behavior or schema changes; only synchronized runtime release identifiers. Added contributor, developer, API and route inventory, driver, dependencies/redistribution, and backup/troubleshooting guides; updated indexes, roadmap and changelog. Added `tools/check_api_inventory.py` and a read-only drift check to shared preflight; staged archive includes the new root contributor guide. Existing tests and gates remain unchanged.

## Local validation

- 381 Python source compilation/minimum grammar checks; generated frontend HTML and canonical release identifier checks; shell syntax check; JavaScript release-identifier regression passed.
- 12 release, 18 router and 10 local authentication tests passed. HTTP-only browser preflight passed (authentication, cross-origin/frame restrictions, vector style, local tile and glyph contracts); no rendered browser run in this patch.
- Static route index matches all 284 exact and 58 full-match registered paths in the actual router. All 163 relative link occurrences in nine new/revised navigation and maintenance documents resolve; external URLs, fragment anchors and historical links were not comprehensively audited.
- Full Python/JavaScript regression, coverage, Ruff/mypy and native installer tests were not repeated for this documentation-focused patch. Actual redistribution clearance, full transitive SBOM, native Kiwix isolation, deferred SQLite resource/shutdown issues, optional dependency combinations, ARM64 and physical hardware validation remain outstanding.
- Complete cumulative source archive, including new root contributor guide, verified by deterministic staging and final ZIP comparison. No existing managed file removed; original expansion plan and archived source retained.

Next: Phase 0M performance baselines, after applicable CI validation. Keep optimization separate from feature development.
