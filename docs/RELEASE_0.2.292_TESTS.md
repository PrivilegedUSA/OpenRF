# OpenRF v0.2.292 — Phase 0E shell and capture separation

Baseline: reconciled v0.2.291. No subsequent subphase started.

## Measured validation

- Python 3.13.5: full `python -m unittest discover -s tests -q` passed all 1,002 tests (155.465 seconds).
- Node 22.16.0: all 221 existing JavaScript suites passed; additional shell/capture module suite passed separately (222 distinct suites). No corrective retests needed.
- All 97 first-party JavaScript and module syntax checks, Python compilation, shell syntax, generated HTML consistency and HTTP asset/host validation passed.
- Reconstructing all 50 extracted groups (32 functions and 18 event/startup groups, 645 original lines) reproduces the exact v0.2.291 central script. Native module graph exposes 304 bindings; 67 event/startup groups are explicit. New tests verify actual module execution, no implicit save, confirmation, scan-time location and single-use receipt behavior.
- No baseline source files removed. All 65 protected Survival Library/Kiwix/Kolibri/Field Toolkit related files and the offline map archive are byte-for-byte unchanged. Generated HTML differs only by release version markers.
- Real headless Chromium smoke test at 1280x800 was attempted, but browser navigation to the local server was blocked by the environment (`ERR_BLOCKED_BY_ADMINISTRATOR`). No actual browser startup or layout validation, Windows updater, GitHub CI, live Kiwix/Ollama/Kolibri, RF/GPS or physical touchscreen tests claimed. Existing SQLite resource warnings remain scheduled for 0H.
- Phase 0E shell/map/capture extraction is now addressed. Classic feature scripts and the compatibility boundary remain; actual browser validation is outstanding. Shared application state redesign belongs to 0F. Do not mark 0E complete solely on line counts.

## Reproduce in WSL

```bash
python3 -m unittest discover -s tests -q
for f in tests/*.js; do node "$f" || exit 1; done
python3 tools/build_frontend_html.py --check
bash tools/test-openrf-linux.sh
```

Keep the previous reconciled source bundle until the updated application is tested locally.
