# OpenRF v0.2.315 validation

Baseline: exact cumulative v0.2.314 archive. Phase 0I optional reference services only.

- All 12 registry tests passed, including three added cases exercising all 25 newly guarded routes, disabled factory non-construction, preserved files, authentication and origin protection, and expected cellular initialization failure isolation.
- Targeted final Python run: 73 test entries passed, covering optional services, public mesh directories, cellular catalog/import/downloads/transfer/trip/management, authentication and generated HTML. ResourceWarning enabled; no observed warnings in this run.
- All 228 JavaScript regression suites and 103 first-party static/Electron syntax checks passed. Generated HTML is current.
- All 365 Python files in openrf, tests and tools parse with Python 3.11 grammar under Python 3.13.5; application and tests compile. Actual 3.11 runtime and GitHub CI not verified here.
- Full Python discovery started but not relied upon for this release's acceptance. Prior intermittent SQLite warnings and native hardware/browser/Kiwix/Electron limitations remain open.
- No live public directory fetches, real cellular coverage download, or physical hardware validation claimed. Startup settings only; no runtime switches, new schema, external dependencies or new UI. See PHASE_0I_OPTIONAL_FEATURES.md.
