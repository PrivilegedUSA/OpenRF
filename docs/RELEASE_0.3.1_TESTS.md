# OpenRF v0.3.1 — Field Toolkit 1B validation

Baseline v0.3.0. This release resumes feature development; location, clock and terrain software integration only. See [Field Toolkit](FIELD_TOOLKIT.md) for operator instructions and limitations. No calibrated compass driver is present; real GNSS/Pi testing remains pending. No new runtime dependencies, DB schema changes or internet lookup. The added terrain route is private, POST-only and no query is saved. The existing GNSS endpoint accepts a separate explicit Field Toolkit consent value.

Tests: `python3 -m unittest discover -s tests -p 'test_field_context_v301.py'`; `node tests/test_field_context_v301.js`. Test-only GNSS responses and synthetic HGT data are not real sensor readings. The JS harness checks no request on load or terrain selection, explicit GPS and terrain actions, fix validity, stale async results and date/offset copying. The HTTP tests check authentication, origin, consent, numeric validation, lock conflict, missing coverage and offline HGT interpolation.

## Completed local checks

- 23 Field Toolkit/field-related Python tests (including 3 new authenticated HTTP tests); 6 existing GNSS tests.
- 233 JavaScript suites, including the new field-context UI harness. Final expanded harness independently passed after adding positive/missing terrain and clear-in-flight assertions.
- 401 Python source compilation/best-effort 3.11 grammar checks; 15 release tests; API route inventory and release history/link validation (270 records, 814 local links).
- HTTP-only authentication and offline map preflight; clean-wheel startup and CLI authentication/credential lifecycle checks (284 application files at time of wheel test); synthetic v0.3.0-to-v0.3.1 upgrade, 14 snapshot sections, six SQLite databases per stage, two restarts. Actual Windows updater not exercised.
- All 1,216 prior managed files retained; original expansion roadmap and archived Android content unchanged.
- Full Python discovery started; final result not yet confirmed at time of this record. No fresh coverage, pinned Ruff/mypy or rendered browser result. Real GPSd/receiver, HGT field accuracy, calibrated compass, Raspberry Pi and native Kiwix remain unverified. Installation and CI confirmation required for this release.

## Launch / authentication

From Windows PowerShell, install the downloaded cumulative ZIP with the existing updater. In Ubuntu: `cd /mnt/c/projects/OpenRF && python3 -m openrf`. In a second Ubuntu terminal, retrieve the current default-port token using `cat "$HOME/.local/share/openrf/runtime/admin-8765.token"`. Open `http://localhost:8765` and sign in as `openrf`; never share or commit the password.
