# OpenRF v0.2.299 — Phase 0G response isolation

Baseline: v0.2.298, user reported clean installation; archive CRC and manifest verified. This is a cumulative security-only patch. No 0H changes.

## Changes
- `openrf/response_security.py`: shared response security headers and separate shell, script, inert data, report and sandboxed document-media policies.
- `openrf/server.py`: use shared policy on buffered responses; reject explicit framed/object shell navigations before dispatch, even with valid credentials.
- `openrf/routes/surveillance.py`, `openrf/routes/library.py`: consistent header policy on thumbnail, recording, live and personal-document streaming responses; range and body logic unchanged.
- `openrf/static/survival-library.js`: refuse invalid or administration-port reader URLs; preserve existing reader session behavior and sandbox.
- Tests cover authenticated shell embedding denial, resource headers, map style compatibility, reports, personal documents and camera byte ranges. Existing cache-version assertions updated. Release identifiers and generated index refreshed.

## Validation
- Python 3.13.5: compilation of openrf, tests and tools passed. Targeted suites passed: local authentication (8), browser workspace (1), vector maps (7), reports (7), surveillance v181 (4), personal documents (6): 33 test entries in total.
- Node 22.16: all 227 JavaScript suites passed on complete rerun after correcting four stale escaped version markers. All 97 first-party JavaScript/module syntax checks passed. Generated HTML check passed.
- Baseline file inventory retained; map DBs, Field Toolkit logic and guest-sharing backend unchanged.
- Python 3.11 grammar check (Python 3.13 ast feature_version): all 352 Python source files parsed; this is not a Python 3.11 runtime test.
- Full Python regression: 1,012 test entries run; seven errors in two disconnect test methods (mock path not provided). Restrict path parsing to successful HTML responses, preserving the same HTTP policies for real requests. Both disconnect methods (including all subtests), all eight authentication tests and all seven report tests passed on final targeted reruns. No complete Python rerun after this correction.
- Python 3.11 runtime unavailable in this environment; GitHub matrix remains required. Actual browser rendering of new headers, native Kiwix, Electron, and physical hardware are not tested. Main shell retains the prior HTTPS/loopback frame and inline-style permissions to avoid an unverified compatibility break. A more restrictive preview/reader architecture, credential lifecycle and separate-service audit remain 0G work.

## Install and test
Stop the current server. Install the exact v0.2.299 ZIP using the existing PowerShell updater. Launch with `python3 -m openrf` from the project root and authenticate as before. Check map rendering and layers, browser preview, a local Kiwix archive if available, personal document downloads, camera preview/recording thumbnails and investigation report viewing/printing. Do not publish the login token or private data in logs.
