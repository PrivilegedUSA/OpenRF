# OpenRF v0.3.60 — Phase 10C

Baseline v0.3.59. Changed shared orbital parser/propagator, new satellite_passes module, private hardware route, existing satellite JS/HTML, optional SGP4 CI job, tests, roadmap and generated release metadata. No new mandatory dependencies or database migration. 30-second sampled geometric passes, manual observer and bounded 1–24-hour window. Automatic alerts deliberately deferred. Real SGP4 absent locally; the two real-engine tests skip. Analytic cardinal geometry and mock schedule validation are not independent numerical pass verification. Full Python regression, rendered browser, native hardware, Windows installation and GitHub Actions not tested.

Local checks: initial focused run 32 tests, 30 passed and 2 optional-engine skips. New frontend test passed. Remaining release checks recorded below.

Final focused Python regression: 41 tests run, 39 passed, 2 skipped (real SGP4 reference and historical pass integration). All 266 JavaScript suites passed. 487 Python sources compiled; generated HTML, synchronized version, 350-route API inventory and release-history checks passed. Installed-wheel smoke passed with 324 package files verified and authenticated startup/shutdown. Archive built using the project release builder and compared to baseline; no managed files removed.
