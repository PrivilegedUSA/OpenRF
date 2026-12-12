# OpenRF v0.3.127 — Phase 15N

Base v0.3.126. Final initial Platform Improvements batch; retained acceptance gates in the [platform plan](PLATFORM_IMPROVEMENTS.md). Persistent sidebar above 900 CSS pixels regardless of pointer type; selected Settings/map/search targets enlarged; no schema, API, service, privacy or hardware changes.

## Validation

- 313 JavaScript regression suites passed; updated historical layout assertions for the deliberate breakpoint change.
- Synthetic upgrade from v0.3.126 preserved 14 snapshot sections and six SQLite databases per stage across two verified restarts. Windows updater was not run.
- Isolated Chromium layout/controller matrix: 16/16 combinations (1280×800 touch and fine pointer, 1920×1080 fine pointer, 390×700 touch; four themes). Actual generated markup, CSS, selected shell/map positioning functions and Settings/appearance/search controllers; synthetic API failures and no real backend connection. Eight Settings tabs, selected tab state and keyboard, no horizontal document overflow, drawer inert state, map sheet bounds, selected 44px targets, cleared diagnostics and private search focus/clearing tested. No native input or live map claim.
- Authenticated HTTP preflight passed: anonymous/invalid credentials denied, cross-origin/frame refusal, authorized shell/observations, CSP headers, bundled vector status/style/tile/font HTTP contracts.
- Authenticated Chromium attempt stopped at first loopback navigation with `ERR_BLOCKED_BY_ADMINISTRATOR` (managed browser policy). No authenticated browser rendering or full smoke pass claimed. New optional `python tools/check_browser.py --platform-only` must be run in a suitable environment. Run `python tools/check_platform_layout.py` for isolated checks.

- 596 Python source compilation and best-effort 3.11 grammar checks; generated frontend and theme CSS, canonical versions, API route inventory and 1,550 local documentation links checked. Pinned Ruff/mypy checks unavailable (Ruff not installed).
- Offline wheel build; 389 package files matched byte-for-byte; authenticated loopback startup and default/reduced CLI profiles passed.
- Isolated layout matrix added to the existing Linux Chromium CI job; GitHub has not run this release.

- Full Python regression: 1,822 tests in 321.786 seconds; 1,818 passed, 3 skipped, 1 error because the suite ran concurrently with the changelog/validation index update. Final release history tests passed after documentation completion; full suite was not rerun. Final CI/preflight and browser guard/polling focused tests also passed.
- Shell and application JavaScript syntax checks passed.
- Final complete archive integrity, deterministic rebuild and baseline preservation checked (1,739 entries; all 1,737 previous entries retained).

## Remaining validation

Actual touchscreen/kiosk, authenticated browser and real disconnected workflows, independent security/privacy review, Windows installation, GitHub CI, external-drive recovery, official signing and installer enforcement, third-party plugin isolation, and physical hardware remain outstanding. No new mandatory dependencies or data migrations. See the closeout gates in the platform plan. Next: Phase 16A standard and scientific calculators.
