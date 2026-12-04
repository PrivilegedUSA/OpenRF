# OpenRF v0.2.308 — Phase 0H weather and mesh worker lifetime

Baseline: cumulative v0.2.307. Only Phase 0H work; no schema, dependency or login changes.

## Implementation files

- `openrf/weather_recording.py`: closed-state guard, thread construction failure recovery, explicit join result, safe finalizer and redacted unexpected failure messages.
- `openrf/mesh_monitor.py`: bounded join result, stop checks and deep-copied status.
- `openrf/coverage_transfer.py`, `openrf/survival_downloads.py`, `openrf/surveillance_schedules.py`: return actual worker completion after existing waits.
- `openrf/server.py`: retain recovery lock for known incomplete cleanup, retry unsuccessful actions on subsequent close and retain an owning reference while lock is held.
- `tests/test_worker_shutdown_v308.py`: five new tests, including real recovery lock retention; update earlier shutdown tests to require retry rather than unconditional lock release. Release identifiers, version-dependent assertions, roadmap and changelog updated.

## Validation

- Final complete targeted Python run: 166 tests, no failures, errors or skips, 33.769 seconds. Includes weather, mesh monitor, Survival Library download, coverage transfer, surveillance, authentication, frontend HTTP/HTML, previous shutdown and five new tests. No ResourceWarning observed with warnings explicitly enabled. Earlier targeted run failed one version assertion, corrected by updating the native import cache version before the complete rerun.
- Full JavaScript rerun: 228 suites passed. Earlier run failed the native workspace version assertion; corrected the module import cache marker. All 103 first-party application and native JS files passed syntax checks (updated import checked again).
- All 357 Python source files parse with Python 3.11 grammar; runtime Python 3.13.5. Generated HTML matches source fragments.
- All 1,075 baseline project files retained; map resources unchanged. No prior archive overwritten.

## Limits and next work

Full Python suite not rerun. The two SQLite warnings from the prior full run remain untraced, not resolved. In-flight HTTP handlers and managers that return None despite active work are not covered by the new completion signal. A bounded join does not bound time spent acquiring a manager lock or stopping a subprocess. Timed-out producers may overlap dependency shutdown; explicit retry is required for an embedded caller, or stop the owning process. The recovery lock protects cooperating operations only. Failed final recording state writes may remain interrupted on the next startup. Native Kiwix authentication and actual browser/Electron/hardware validation remain deferred. User installation and GitHub CI not verified.
