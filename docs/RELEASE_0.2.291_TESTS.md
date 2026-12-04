# OpenRF v0.2.291 — Phase 0E navigation and startup separation

Baseline: reconciled v0.2.290. No subsequent subphase started.

## Measured validation

- Python 3.13.5: full `python -m unittest discover -s tests -v` passed all 1,002 tests (155.692 seconds).
- Node 22.16.0: 220 existing JavaScript suites ran; 219 initially passed, one stale bundle-format release marker failed. The documentation marker was corrected and that suite passed on retest. The additional navigation event module suite passed separately (221 distinct suites in total). The entire JavaScript suite was not rerun after that correction.
- New test checks 40 extracted source groups, registration order, GPS/recording consent gates, and startup success/fallback. Native module graph regression passed. Reconstructing the extracted source against the v0.2.290 app matched exactly; generated HTML matches its predecessor after normalizing version markers.
- JavaScript/module syntax checks (95 files), Python compilation, shell syntax, generated HTML consistency and prior source preservation passed. Survival Library/Kiwix/Kolibri/AI and Field Toolkit logic and bundled offline map bytes retained.
- No real browser, Windows updater, GitHub CI, live Kiwix/Ollama/Kolibri or RF/GPS hardware validation performed. Existing SQLite resource warnings remain for 0H. 0E remains open for remaining shell/map/capture modularization and browser validation.

## Reproduce in WSL

```bash
python3 -m unittest discover -s tests -q
for f in tests/*.js; do node "$f" || exit 1; done
python3 tools/build_frontend_html.py --check
bash tools/test-openrf-linux.sh
```

Keep reconciled v0.2.290 and earlier branch archives until installation and local smoke testing are confirmed.
