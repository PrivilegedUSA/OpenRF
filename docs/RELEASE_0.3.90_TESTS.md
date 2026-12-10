# OpenRF v0.3.90 — CI stabilization before Phase 13B

Base v0.3.89. Both supplied GitHub Linux logs (Python 3.11.18 and 3.14.10) report 1,626 tests, four failures, 47 skipped. The same four assertions fail in both jobs. Later CI stages are not established by these logs.

## Changed files

- `tools/frontend_html/script-order.json`: add existing hardware-validation.js in actual shell order; no allowlist expansion.
- `tests/test_local_preflight_v176.py`: scope core preflight checks to core job and require existing optional focused tests; no workflow or test disabling.
- `tests/test_project_tooling_v320.py`: explicitly expect both existing optional extras and their requirements.
- README, changelog, integration checkpoint, release identifiers, generated HTML, bundle metadata and release index.

## Validation

Local checks are recorded below. GitHub matrix, physical hardware, browser and Windows installation are not independently verified. Phase 13B remains next.

Completed locally (Python 3.13.5, Node 22.16.0):

- 14 Python tests across frontend bootstrap, static resources, preflight, metadata and release-version suites passed, including the four reported failures.
- JavaScript release identifier suite passed.
- 538 Python sources compiled; generated HTML, synchronized identifiers, API inventory and release history checks passed.
- Deterministic cumulative release builder check passed.

Full Python discovery was attempted but interrupted by the execution limit; no completed result is claimed. Full JavaScript regression, branch coverage floors, pinned developer tools and rendered browser checks remain unverified. The original CI job definitions and coverage floors are unchanged. Re-run both matrix jobs after installation before advancing to 13B.
