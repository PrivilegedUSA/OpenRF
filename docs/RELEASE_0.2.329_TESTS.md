# OpenRF v0.2.329 validation

Baseline: complete v0.2.328 source ZIP. Fourth and final planned 0K implementation batch; completion requires CI confirmation. No runtime logic or database schema changes (only normal version identifiers).

## Changes

- `tools/check_backend_coverage.py`: enforce initial overall and module combined branch/statement floors after the existing single regression pass; no new runtime dependencies or CI job. Reject missing required modules, empty or invalid counts, and non-branch reports. Use unrounded counts for comparisons and remove coverage data/JSON at exit.
- `tests/test_coverage_quality_v329.py`: 19 tests for coverage enforcement, malformed authentication, credential publication/cleanup faults, report/error CSP, SQLite rollback and connection closure, database recovery rejection/rollback/safety-copy/preview, and receiver shutdown failure ownership. Real SQLite files are disposable. Encryption decoding and receiver processes are mocked for the fault-path tests; existing optional encrypted-backup integration tests remain unchanged.
- `docs/PHASE_0K_BROWSER_COVERAGE.md`, `docs/PHASE_0_ROADMAP.md`, changelog and release metadata: completion criteria, scope and limitations. All previously implemented browser checks retained unchanged.

## Baseline review and gate decisions

Python 3.13.5 / coverage 7.13.3, all 1,140 v0.2.328 tests passed. Combined statement/branch coverage 84.31% (21,416 statements, 7,814 branch destinations). Lower coverage includes serial diagnostics (23.81%), coverage-cache tooling (65.52%), recovery (65.77%), nationwide coverage compiler (70.75%) and deletion routes (72.94%). Prioritize actual database recovery, authentication and receiver ownership failure paths in this patch, not artificial line-count targets. CLI entrypoint, serial hardware and optional integration gaps remain for later targeted validation.

| Gate | Initial minimum combined coverage |
|---|---:|
| First-party total | 80% |
| `openrf/local_auth.py` | 90% |
| `openrf/response_security.py` | 95% |
| `openrf/restore.py` | 75% |
| `openrf/receive_lifecycle.py` | 85% |

The 80% overall floor is deliberately below the measured optional-dependency-rich baseline, since optional GIS/crypto and system tooling availability vary. Do not install runtime extras just to pass coverage; tighten the floor using measured comparable CI baselines. These gates are regression indicators, not a guarantee of correctness or security. Coverage excludes vendored QR code and does not measure JavaScript or native hardware paths.

## Local results

- Full optional-dependency-rich Python regression run: all 1,159 tests passed in 186.121 s, combined coverage 84.42% (statement coverage 87.78%). All critical-module floors and the stronger provisional 84% total floor passed. The final aggregate floor is 80%; the final 19 tests were separately rerun after this threshold was adjusted. Two previously tracked SQLite ResourceWarnings remain deferred to 0H.
- Lean Python 3.13.5 virtual environment containing coverage 7.13.3 but no optional GIS/crypto packages: 1,159 tests run, 11 skipped, 1,148 passed, 82.50% combined coverage. This is not the exact GitHub Python 3.11 environment.
- All 19 new tests passed. Targeted 35-test authentication/receiver/recovery run passed (without requiring optional encryption tests); combined module results 97.94% local authentication, 100% response policy, 86.49% recovery and 89.61% receiver lifecycle.
- All 380 Python sources compile and pass best-effort Python 3.11 grammar checks. Frontend generated HTML and release versions synchronized. All 229 JavaScript suites and application/Electron JS and shell syntax checks passed.
- HTTP-only preflight passed (12 authentication/security/offline map assets checks). Rendered Chromium remains blocked locally by the managed browser policy observed in prior releases; no full browser pass is claimed. Latest v0.2.328 CI result not supplied/verified.
- Local Ruff and mypy unavailable. Native Debian/Electron/ARM64, physical hardware, Kiwix and remaining 0G/0H issues are not validated by this release.

- Complete cumulative archive checked against v0.2.328, retaining all previous managed files; deterministic builds and CRC verification.

## Reproduction and completion

Run `python tools/check_backend_coverage.py` in the pinned development environment, `python tools/check_browser.py` for rendered testing, and `python tools/check_dev_quality.py`. The regular Linux launcher still requires no coverage tool unless `OPENRF_TEST_COVERAGE=1` is selected. CI continues to run coverage, browser and quality checks on its Python 3.11 job and the regular tests on 3.14. Record the actual CI results before declaring 0K fully validated or beginning 0L, unless the operator explicitly approves deferral.
