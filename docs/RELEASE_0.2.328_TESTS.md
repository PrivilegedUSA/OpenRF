# OpenRF v0.2.328 validation

Baseline: complete v0.2.327 bundle. Phase 0K third planned implementation batch (settings, scroll and responsive browser checks). The prior rendered CI result has not been supplied or independently confirmed; the public Actions view did not expose the latest run's result. This release does not declare 0K complete.

## Changed files and behavior

- `tools/check_browser.py`: extend existing map workflow to turn online address lookup off through actual controls, verify stored preference and reload restoration without entering a search or contacting a geocoder. Test creation, active selection, persistence and closing of blank optional browser tabs with no loaded website. Assert the actual sandboxed preview's DOM is inaccessible across the opaque origin; do not loosen the iframe policy or suppress page errors.
- Exercise actual Hardware/Radios content at 800×600 in the fine-pointer run, require at least 240 pixels of real scrollable content, verify same-tab scroll restoration after reload, and use End/Home keyboard navigation to verify selected tab, focus, roving tabindex and reset to the top when switching tabs. Verify compact navigation drawer focus, Escape closing, inert state, then permanent navigation on a 1600×900 viewport. Retain both existing 1280×800 runs, including real vector rendering and touch fallback. Additional resolutions are emulated software viewports, not physical device certification.
- Extend independent HTTP preflight to reject invalid bearer credentials. Preserve existing real CSP test, authentication, worker, missing asset, uncaught exception and non-read mutation gates. No external browser requests, searches, writes, or hardware operation intentionally initiated. As previously documented, request interception does not isolate backend subprocesses at OS level.
- Normal release version synchronization plus changelog, roadmap, phase contract and this release document. No runtime behavior, schema, CI workflow, pinned tools or application dependencies changed.

## Local results

- All 379 Python sources compile and pass best-effort Python 3.11 grammar checks. Generated HTML and release identifiers match.
- 30 targeted Python regressions passed (12 release, 10 local authentication, one browser workspace API, seven vector maps). Five targeted JavaScript suites passed (tab scroll, Hardware tabs, browser workspace, shared frontend core, service-worker guard).
- HTTP-only preflight passed, including private endpoint rejection for anonymous and invalid credentials, cross-origin/frame rejection, authorized shell and empty observations, and offline vector status/style/tile/glyph checks.
- The rendered Chromium attempt with system Chromium failed at the initial navigation with `ERR_BLOCKED_BY_ADMINISTRATOR`. The managed browser policy was not modified. No new rendered assertions ran locally; GitHub must confirm them. Full Python regression/coverage and pinned Ruff/mypy were not repeated locally. Two existing SQLite resource warnings remain under 0H; native Kiwix, Debian/Electron, Pi/ARM64 and actual hardware tests remain outstanding.
- Complete cumulative archive integrity, prior-file preservation and repeatability checked at packaging.

## Reproduction

From project root in the pinned development environment, run `python tools/check_browser.py` (rendered gate), or `python tools/check_browser.py --http-only` for independent HTTP diagnostics only. See `PHASE_0K_BROWSER_COVERAGE.md`. Next planned 0K batch: risk-prioritized backend coverage gaps and final validation; correct CI diagnostics first if necessary.
