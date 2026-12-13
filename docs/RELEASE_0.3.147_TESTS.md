# OpenRF v0.3.147 — Phase 17G

Initial offline ham study and Morse trainer. See [guide](HAM_STUDY.md). Next 18A. No new endpoints, database migrations, dependencies or background services. Full official pool distribution, diagram support and verified exam blueprint remain outstanding. Direct source downloads were unavailable. Original examples are explicitly not official questions. Progress is in-memory with explicit JSON export/import. No transmission. Physical audio, Windows installation, GitHub CI, full authenticated browser and full Python regression unverified.

## Validation

Results recorded below.

- Input v0.3.146: 1,834 entries, CRC and manifest verified.
- All 332 JavaScript test files passed; final parser-specific tests passed again after refinements to deleted and duplicate question handling and lowercase headers. The full JS suite was not rerun after these final refinements.
- Nine focused Python tests passed (static resource registration, release version and history). API inventory passed. 633 Python sources compiled with best-effort Python 3.11 grammar checks; generated HTML, versions and appearance checked. 1,705 local documentation links checked.
- All 16 isolated Chromium viewport/theme combinations passed with synthetic plain-text pool inputs, quiz scoring, progress export, local Web Audio scheduling and cancellation when leaving the tab. Run `python tools/check_ham_study_layout.py --chromium /usr/bin/chromium`. No full authenticated browser acceptance, real official pool file import or physical speaker verification. Layout checks preceded final minor parser refinements; focused tests cover those refinements.
- Synthetic upgrade from v0.3.146 preserved 14 snapshot sections and six SQLite databases per stage across two verified restarts.
- Deterministic release packaging and previous archive preservation checked separately.

Changed feature files: `openrf/static/ham-study.js`, Ham Radio HTML and tab controller, stylesheet, startup/static resource inventories, test and isolated layout harness; guide, roadmap, changelog and release metadata. No actual RF transmission or official exam certification.
