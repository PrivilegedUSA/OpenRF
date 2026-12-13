# OpenRF v0.3.141 — Phase 17A

Initial strict saved RF baseline comparisons. See [guide](RF_BASELINE.md). No new API, dependency, database migration or background receiver operation. Next 17B authorized direction finding and fox hunting.

## Local validation

- All 326 JavaScript regression files passed, including the new strict baseline comparisons and existing general spectrum analysis/history suites. Synthetic fixtures exercised all five classifications, threshold bounds, operator confirmation, chronological ordering, capture settings, complete frame grids, malformed data, coordinate omission and markup.
- The initial parallel SDR Python run had one stub-capture timeout (16 of 17 passed); the six-test survey suite passed separately. The final sequential related run passed all 27 tests: 17 SDR tests, one HTML-generation test, one release-version test, three release-history tests and five static-resource tests. No production backend changes or timing-test changes. Full Python regression was not rerun for this frontend-only patch.
- 16 isolated Chromium viewport/theme combinations passed: 1280×800 touch and mouse, 1920×1080 mouse, 390×700 touch, each Classic/Daylight/High Contrast/Night Vision. Tested actual frontend with synthetic capture API/CSV responses, threshold classification, JSON download, mismatched-grid refusal, clearing private setup note and horizontal overflow. Not authenticated browser or physical receiver acceptance.
- 620 Python sources compiled with best-effort 3.11 grammar checks; generated HTML, release identifiers, API inventory and documentation links checked.
- Synthetic upgrade from v0.3.140 passed, preserving 14 snapshot sections and six SQLite databases across two verified restarts; Windows updater was not executed.
- Release ZIP integrity, manifest, deterministic packaging and previous-entry preservation are packaging gates. No official signing key, Windows installation, GitHub CI or physical-device result is claimed.

## Scope and limitations

Comparison is on-demand, pairwise and requires the same saved tuning/duration, exact ordered frame grids, matching frame counts (at least two frames), matching parser/sidecar counts and explicit operator conditions. No multi-sweep statistical baseline, durable named baseline records, continuous anomaly monitoring, automated alerts, calibrated power or verified receiver identity/gain. Strict grid rules may refuse ordinary captures with incomplete frames or overlapping bins. Level crossings are observations, not proof of appearance or disappearance of transmissions. Reports are explicitly exported and include the operator-entered note, which may itself contain sensitive information; no automatic coordinate copying. Full authenticated browser acceptance, physical RF testing and performance on Raspberry Pi remain outstanding.

Changed feature sources: `openrf/static/sdr-history.js`, `tools/frontend_html/page-spectrum.html`, generated HTML, release identifiers, master roadmap, feature inventory, documentation index, changelog and new RF baseline guide. Added `tests/test_sdr_baseline_v3141.js` and `tools/check_rf_baseline_layout.py`.
