# v0.2.331 — Phase 0L documentation foundation

Baseline: v0.2.330; operator confirmed its CI passed. This patch reorganizes documentation, preserves historical files, corrects status and includes new root documents in the managed archive check. No runtime or schema changes except synchronized release identifiers. Native Kiwix isolation, SQLite resource warnings, installer/ARM64/physical hardware and redistribution review remain open. Further developer/API/contributor and licensing documentation belongs to the next 0L patch.

Validation: see results appended below. Previous historical release notes remain unchanged.

## Local results

- 380 Python source compilation/minimum grammar checks; generated HTML and canonical version checks passed.
- All 12 Python release regression tests and JavaScript release-identifier check passed.
- 83 relative link occurrences in the six new/current navigation guides resolve to existing paths. This is not a comprehensive historical link or external URL audit.
- Original README, historical architecture, authoritative expansion roadmap and every original Android archive file verified byte-for-byte against baseline.
- Complete staged release archive check passed, including deterministic rebuild. Full regression, rendered browser, Ruff/mypy and native installer testing were not repeated for this documentation-focused patch; fresh GitHub CI remains required.
