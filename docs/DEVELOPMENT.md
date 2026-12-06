# Developer setup and release workflow

## Source development

Use Ubuntu WSL on Windows or a Linux development machine, Python 3.11+ and Node.js for JavaScript tests (CI uses Node 22). Prefer a clean clone or extracted `project/` source directory. A test checkout must not contain field data. From the source root:

```sh
python3 --version
node --version
python3 tools/check_project_sources.py
bash tools/test-openrf-linux.sh
python3 tools/check_release_bundle.py
```

For isolated interactive tests create a temporary private directory, then launch a disposable main database; note that some services may use additional default/configured paths, so use an isolated test OS user/home rather than a production user's home. Keep the server on loopback, use its current authentication and stop it with Ctrl+C. Do not start native transmit, scan, sharing or network jobs as part of a generic smoke test.

```sh
scratch="$(mktemp -d)"
python3 -m openrf --db "$scratch/test.sqlite3" --port 8766
```

## Optional quality tools

The requirements files are development-only reference sets for Python 3.11, not a general lockfile. Use a separate virtual environment; installation may require internet access. Ubuntu 24.04 is the current CI browser runner for the pinned Playwright release. Browser dependency installation changes system packages; only run it on an authorized development system.

```sh
python3.11 -m venv ~/.local/venvs/openrf-dev
source ~/.local/venvs/openrf-dev/bin/activate
python -m pip install -r requirements-dev.txt -r requirements-browser.txt
python tools/check_dev_quality.py
python tools/check_backend_coverage.py
python -m playwright install --with-deps chromium
python tools/check_browser.py
python tools/check_python_package.py
```

The quality launcher uses the `pyproject.toml` strict mypy file list as the single scope for the broader Ruff pass. As of 0P-G, the six modules are routing, response policy, local authentication, request errors, static resources and Survival Library TLS. The broad pass enables all Pyflakes rules (`F`), the existing `E9` checks and selected Bugbear checks (`B006/B008/B017/B023/B025/B030`) for unsafe defaults, broad exception assertions, loop closure capture, duplicate exception handlers and invalid exception types. The existing project-wide syntax and selected Pyflakes checks remain unchanged. Extend the strict scope only with reviewed diagnostics; do not silently suppress findings or change the pinned tools. The launcher refuses missing/mismatched pins and propagates any nonzero tool exit.

The coverage runner executes the Python suite itself; don't run it twice just to obtain the same coverage. See [0K coverage](PHASE_0K_BROWSER_COVERAGE.md) for thresholds and browser constraints. Do not replace real browser tests with HTTP-only success when declaring completion. Review both Python matrix legs and actual CI logs after pushing. The optional Debian build jobs are manually dispatched; see [0J packaging](PHASE_0J_PACKAGING.md).

## Performance measurements

Use `python3 tools/benchmark_openrf.py` from a source checkout to measure disposable Linux backend workloads. See [performance methodology](PHASE_0M_PERFORMANCE.md) for profiles, units, isolation and comparable workloads. Shared CI checks correctness only, not timing floors.

## Source ownership and release process

Edit HTML fragments in `tools/frontend_html/`, then regenerate with `python3 tools/build_frontend_html.py`. Keep shared frontend state and transport in their established modules; see [architecture](ARCHITECTURE.md). Regenerate the route inventory with `python3 tools/check_api_inventory.py --write` when routes change. Never manually edit generated output alone. Add focused tests alongside existing suites and keep historical records unchanged.

Set the next release in `openrf/__init__.py` and run `python3 tools/sync_release_version.py`, then its `--check` mode. Update the changelog and a release validation record. Stage only reviewed managed source beneath `project/` and place the exact manifest at the staging root; see [bundle format](../BUNDLE_FORMAT.md). Run the disposable stage check above, then build from the clean stage:

```sh
python3 tools/build_release_zip.py --source-root /path/to/stage --output /path/to/OpenRF-vX.Y.Z.zip
python3 tools/build_release_zip.py --verify /path/to/OpenRF-vX.Y.Z.zip
```

The validator is not a signature or proof of absence of every possible secret. Review all new paths and compare against the previous bundle. No build script here commits, pushes or installs this ZIP. The separate Windows updater handles backup/install/commit/push. Keep archived Android code separate, and never imply Linux code was built as an APK.

## Hardware and diagnostics

Use [driver guide](DRIVER_DEVELOPMENT.md), [dependencies](DEPENDENCIES.md) and [backup/troubleshooting](BACKUP_AND_TROUBLESHOOTING.md). Native Pi, installer, radio and other hardware checks remain separate release gates. Record environmental blockers rather than relaxing tests or fabricating readings.
