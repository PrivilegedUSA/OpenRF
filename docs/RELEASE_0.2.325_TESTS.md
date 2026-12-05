# OpenRF v0.2.325 validation

Baseline: complete v0.2.324 cumulative bundle. User reported Chromium dependency installation failed on GitHub Ubuntu 26.04 before browser tests could run.

- Corrective scope only: pin the Python test job matrix to `ubuntu-24.04`; keep optional Debian job, dependency pins, browser install command, actual browser smoke tests and all other gates unchanged. Both Python legs share the same OS baseline. No operator OS change is required.
- Playwright 1.57.0 version-specific documentation: https://github.com/microsoft/playwright/blob/v1.57.0/docs/src/intro-python.md
- GitHub runner labels: https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- Local validation: YAML parsed and compared with the previous workflow; runner label was the only semantic difference. All 379 first-party Python source/test/tool files pass Python 3.11 grammar parsing; 12 release regression tests and JavaScript release identifier test pass. Canonical version synchronization passes. All seven HTTP preflight requests and server cleanup pass (HTTP-only, no rendered browser success claimed).
- Full regression suite not rerun for this runner-only correction; exact Ubuntu 24.04 CI installation, rendered browser tests, Ruff/mypy and full matrix require CI confirmation. No runtime dependency, application logic or schema changes apart from synchronized release identifiers.
- Phase 0K remains underway; planned map, layout and coverage expansion deferred until the first rendered CI run can execute. Earlier native platform, hardware, licensing and security/stability blockers remain.
