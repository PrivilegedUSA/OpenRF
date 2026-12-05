# Phase 0K — automated browser tests and coverage

## v0.2.324 first batch

The Python 3.11 CI leg installs pinned developer/browser tools and runs the existing unittest discovery once under coverage.py with branch measurement. Python 3.14 retains the normal regression run. JavaScript suites, syntax checks, wheel and archive checks, and Ruff/mypy gates remain. A single Chromium smoke run (two fresh contexts) follows the quality gates on Python 3.11 only. Debian builds are still manual opt-in. No application or runtime dependency is changed.

## v0.2.325 CI runner compatibility correction

The v0.2.324 CI run failed before browser assertions during `playwright install --with-deps chromium`: the floating `ubuntu-latest` image resolved to Ubuntu 26.04, unsupported by pinned Playwright 1.57.0. Both Python test matrix legs now use `ubuntu-24.04` (supported by Playwright 1.57). Keep the pinned tool versions, full browser gate, coverage and quality checks unchanged. The opt-in Debian job retains its existing runner. Revisit the runner pin when deliberately updating the browser toolchain and validating it on a newer image. No operator OS changes are required. Full browser rendering remains pending a successful CI run.

### Local reproduction (Linux/WSL)

Install developer tools into a dedicated virtual environment rather than the operator runtime. From project root:

```sh
python3 -m venv ~/.local/opt/openrf-test-venv
source ~/.local/opt/openrf-test-venv/bin/activate
python -m pip install -r requirements-dev.txt -r requirements-browser.txt
python -m playwright install --with-deps chromium
python tools/check_browser.py
python tools/check_backend_coverage.py
```

`python tools/check_browser.py --chromium /usr/bin/chromium` selects an existing compatible Chromium. `--http-only` runs the independent HTTP preflight without launching a page; it explicitly does **not** establish browser success. CI never uses that option. Use an OS supported by the pinned Playwright version (Ubuntu 24.04 is the CI reference); Ubuntu 26.04 is not supported by 1.57.0. Installing Playwright Chromium and dependencies requires network access and may need system package permissions. Browser testing with the application running in another terminal is unnecessary: the runner creates a separate authenticated server on an ephemeral loopback port with a disposable database and application home. No credentials are published to disk or included in the URL. Native Kiwix is explicitly disabled for this test. Browser network requests outside that server and non-read HTTP methods are blocked; no intentional live hardware operations are part of the test. Browser interception is not an OS-level sandbox for backend subprocesses or network traffic; run on an isolated development machine/CI runner with no connected field equipment. No real operator data or profile is required. Use the default normal local preflight without the optional tools if desired; `OPENRF_TEST_COVERAGE=1 bash tools/test-openrf-linux.sh python3` substitutes coverage for the existing unit-test stage (requires coverage already installed in that interpreter).

### Browser test contract

- HTTP preflight: anonymous health is public, private shell and observations require authentication, authorized cross-origin and embedded shell requests are rejected, authorized shell and empty database load, expected CSP/frame headers present.
- Chromium 1280×800: fresh fine-pointer and touch-emulated contexts; normal Basic authentication; Overview counters, navigation, one active workspace, document horizontal overflow, Hardware/System reload persistence, Emergency/Plans, Ham Radio/Channel Lists, Weather/History, Surveillance/Recordings, Settings module status, Field Toolkit and Saved/Overview transitions. Touch context uses actual Playwright tap events. Existing responsive drawer behavior is not changed; fine pointer and coarse-pointer presentation can differ.
- Uncaught page exceptions, local HTTP errors and failed local static assets, unexpected non-read browser requests, actual inline script CSP blocking. Expected external blocks are not treated as online-map success. No screenshots, traces, browser profiles or coverage databases are retained in the source tree. No real Electron/native bridge, Kiwix reader, live map tiles, WebGL map interaction, physical touchscreen or RF hardware is certified.

### Coverage semantics

The report counts executed first-party Python source statements and branch destinations (combined total), excludes vendored QR source, and includes discovered unexecuted modules. It is a baseline, not a minimum threshold or evidence of tested behavior in every branch. JavaScript and browser coverage, subprocess coverage and optional native modules are not measured by this run. Existing tests may mock dependencies. Temporary coverage database is removed at completion; report is printed in local terminal or CI log. No additional complete test pass is required just to measure coverage. Further work should identify high-risk low-coverage code before selecting realistic thresholds.

### Pending gates

Local system Chromium refuses loopback page navigation with `ERR_BLOCKED_BY_ADMINISTRATOR` due to the environment's managed URL blocking policy. The HTTP preflight passed, but rendered browser test assertions have not yet executed. Do not modify managed browser policy or treat the HTTP pass as a browser pass. CI must run the full test. The first CI browser run may expose existing layout/runtime failures or test assumptions. Expand safe workspace/map/scroll and persistent settings testing only within 0K. Native Electron, Kiwix, Raspberry Pi and physical hardware validation remain separate. Phase 0K remains open.

### v0.2.326 CI harness correction

The operator's v0.2.325 CI log establishes Chromium loaded and exercised the application through navigation, but its uncaught exception gate failed on Playwright 1.57's own service-worker blocking init script in the opaque sandbox. The test-only replacement guard avoids the getter, prevents registration in supported contexts, and asserts zero workers and registrations; it neither filters exceptions nor relaxes the application sandbox. Both pointer modes and rendered CSP checks still require a passing CI run. See `RELEASE_0.2.326_TESTS.md`.

### v0.2.327 map workspace expansion

Add real regional offline vector rendering to the fine-pointer smoke test (software WebGL on CI), and explicit no-WebGL coordinate fallback to the touch smoke test. Require actual rendered geographic features plus local tile responses on initial map entry and reload; the fallback must identify its limitations. Validate essential controls' viewport bounds, destination search, offline tool overlay, layer checkbox persistence across reload, canceling a manual observation dialog without saving, and returning to Map after visiting Overview. Seed only the disposable app's offline vector preference; do not simulate GPS fixes or map assets. Extend HTTP preflight to bundled status/style/tile/glyph endpoints. Preserve existing smoke/security gates and single CI browser job. CI rendering remains required; see `RELEASE_0.2.327_TESTS.md`. No online basemap, route computation, hardware, or real touchscreen certification implied. Further scroll/settings testing and targeted backend coverage improvements remain planned.

### v0.2.328 settings, scroll and responsive browser checks

Exercise the online-address lookup off preference without entering an address, and blank browser tab creation/selection/closure and reload persistence without loading a website. Require the sandboxed blank preview to deny parent DOM access. The fine-pointer run additionally resizes to 800×600, verifies drawer focus/Escape and inert behavior, restores 240 pixels of actual Hardware/Radios scrolling after refresh and resets scroll on keyboard tab switch, then checks the permanent sidebar at 1600×900 and returns to the normal 1280×800 size. Existing touch and vector/fallback tests remain required. Add invalid-credential HTTP rejection. Local targeted checks passed; actual Chromium still cannot navigate in the managed environment. The previous CI browser outcome is not verified here. See `RELEASE_0.2.328_TESTS.md`. Final 0K coverage review and applicable rendered CI validation are still outstanding.


### v0.2.329 backend coverage regression protection

Add 19 deterministic regression tests: coverage gate rejection (including missing critical modules and disabled branch measurement), malformed credentials, token publication failure and cleanup, report/error response policies, real temporary SQLite transaction rollback and connection closure, recovery lock/sidecar rejection, invalid replacement cleanup, post-replacement rollback, successful safety copy and read-only CLI preview, and receive-worker fault paths. Recovery tests mock only the encrypted-backup decoding boundary; SQLite and file replacement are real disposable fixtures, not production data or a substitute for encrypted integration tests. Receiver failure tests use synthetic children, no physical devices.

The existing coverage runner now enforces an initial 80% overall combined statement/branch floor and module floors of 90% for local authentication, 95% for response policy, 75% for recovery, and 85% for receive lifecycle. Coverage is calculated from unrounded counts; missing critical modules or disabled branch coverage fail. The overall floor deliberately allows margin below the optional-dependency-rich v0.2.324 baseline (84.32%); do not require optional GIS/crypto/hardware packages to satisfy a developer gate. Critical modules retain stronger individual thresholds so broad aggregate coverage cannot hide regressions there. The report and JSON remain temporary and no operator data are exported. Existing CI invokes the same runner once, so no duplicate full suite is added to CI. The thresholds are initial engineering choices, not assurances of safety; adjust only using measured CI data and documented reasons. Keep all prior browser and quality gates intact.

The four planned 0K implementation batches are now delivered. Completion remains conditional on a successful full rendered Chromium run, coverage floors and lint/type checks on CI; do not treat the HTTP-only check as rendered success. Outstanding native/physical platform and deferred 0G/0H work remain separate. See `RELEASE_0.2.329_TESTS.md` for exact local results and limitations. Do not advance into 0L without recording applicable 0K gate results or explicitly approving deferral.

### v0.2.330 offline vector worker compatibility

The operator's v0.2.329 CI log shows passing HTTP security and bundled map resource preflight, then a 45-second timeout in the real rendered vector feature gate on the fine-pointer run. This does not establish a successful browser run. The bundled MapLibre 4.7.1 passes tile request URLs to blob workers, which cannot resolve root-relative URLs against their own base. Normalize local `/api/vector/` resource paths to absolute same-origin URLs at the map request boundary; retain existing authentication, CSP, external URLs and actual render requirements. The Node regression verifies this URL-resolution failure and the correction independently. The exact cause of the CI failure remains unconfirmed until Chromium reruns. On map test failure print bounded map state, vector response paths/status, console warnings/errors and uncaught errors, then re-raise. No timeout increase, fake tile data, or bypass. See `RELEASE_0.2.330_TESTS.md`. Phase 0K remains pending rendered validation.

## v0.2.330 CI checkpoint (operator-confirmed)

The operator reported the complete v0.2.330 Actions run passed after the offline vector-worker URL correction. This closes the planned 0K rendered software gate for that baseline, including applicable 0E/0F browser checks. Previous pending statements above are historical. Local browser restrictions remain; native Electron, Kiwix, physical Pi and hardware validation are not implied. Future patches must pass their own CI.
