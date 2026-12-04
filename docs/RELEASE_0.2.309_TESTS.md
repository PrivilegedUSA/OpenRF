# OpenRF v0.2.309 — Phase 0H HTTP drain and surveillance preview shutdown

Baseline: v0.2.308. Four backend logic files changed: `openrf/server.py`, `openrf/routes/surveillance.py`, `openrf/surveillance.py`, `openrf/surveillance_recording.py`. Added `tests/test_http_drain_v309.py` (six cases). Other source changes are release identifiers and version-dependent test assertions. Changelog, roadmap and resource audit updated.

## Validation performed

- Full Python regression run: 1,055 tests, no failures, errors or skips, 177.474 seconds, with ResourceWarning explicitly enabled. This run started before the last preview changes and three additional tests, so it is not a full final-source run. Two SQLite ResourceWarnings recurred during late weather recording tests; allocation origins remain unknown.
- Final-source six new tests all passed (0.965 seconds): actual HTTP request drain and lock retention, failed handler and worker launch, real HTTP with silent substitute child reaped, shared USB viewer cancellation, and preview slot release on header failure.
- Final-source targeted existing tests: surveillance 50, shutdown 11, local authentication 10, router 18, all passed (89 total, no skips or ResourceWarnings). Full final-source Python suite not rerun.
- All 228 JavaScript suites passed; 103 first-party JS/native scripts passed syntax checks. No JS logic changed. Generated HTML check passed; all 358 Python files parse with Python 3.11 grammar (runtime Python 3.13.5).
- All 1,077 previous project files retained; bundled MBTiles and library implementation unchanged. Bundle manifest and ZIP integrity checked after packaging.

## Limitations

Four-second request drain is cooperative; ordinary blocked requests may defer all cleanup, and the CLI still exits after its close attempt. Embedded callers can explicitly retry. This is not a complete subprocess or dependency shutdown audit. Guest HTTP server accounting, remaining manager close contracts, producer/dependency ordering under worker timeouts and the two untraced warnings remain open. Native Kiwix authentication and browser/Electron/hardware testing are deferred. No live camera was used; the new preview test substitutes a real silent child process. Installation and GitHub CI not verified.
