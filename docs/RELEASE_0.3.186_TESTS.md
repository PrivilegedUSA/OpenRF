# OpenRF v0.3.186 — CI inventory regression correction

Corrective cumulative release from v0.3.185; no feature advancement. The owner supplied two GitHub CI logs for v0.3.185, each showing 2,058 tests, three failures and 107 skips. Coverage collection stopped on the nonzero test exit. The C3 recovery endpoint increased the library count from 56 to 57 and the private registry from 432 to 433. F1 added the optional `community-media` extra (`Pillow>=12.0,<13`). The old test expectations were not updated at the time.

## Changes and local verification

- `tests/test_domain_extraction.py`: preserve exact route count and dispatch/body-mode checks; also require the specific early POST recovery route and handler. All four tests passed.
- `tests/test_router.py`: update exact global count to 433; preserve legacy request ceilings, cross-site rejection, dispatch and object validation. All 18 tests passed.
- `tests/test_project_tooling_v320.py`: require the new extra and its exact dependency range while preserving the existing optional-only runtime contract. All three tests passed.
- Six guest recovery integration tests and one release version test passed. Total: 32 targeted Python tests on local Python 3.13.5.
- 694 Python sources passed compilation and best-effort Python 3.11 grammar checks. API inventory, feature register, generated HTML and release version checks passed.
- Release identifiers and documentation updated; no application logic, database, permissions, routes, or dependency requirements changed.

Full suite and coverage, GitHub Python 3.11/3.14 CI, Windows installation and physical hardware acceptance have not been rerun for this release. No new dependencies or pairing changes. Next: H1 mobile guest experience and Companion foundation.
