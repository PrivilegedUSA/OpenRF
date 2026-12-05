# OpenRF v0.2.321 validation

Baseline: complete cumulative v0.2.320 ZIP. Phase 0J only. No feature expansion, data migration, or hardware changes.

- Python 3.13.5 / Node 22.16.0: initial shared preflight compiled sources and ran 1,128 Python tests. 1,127 passed; one frontend module version assertion failed. Corrected the workspace import cache keys and included them in the synchronizer and archive checks. Reran both frontend bootstrap tests successfully and all 12 release-related tests (including six new hardening tests). A second full Python discovery run was not performed after the fix. Two pre-existing unclosed SQLite connection ResourceWarnings recurred; still tracked in 0H.
- Final independent JavaScript checks: all 228 regression suites passed, all 103 application/Electron JS and MJS syntax checks passed, five shell scripts passed syntax checks. Final source preflight compiled 376 Python sources and checked metadata; generated HTML and version synchronization passed. Best-effort 3.11 grammar checks are not actual Python 3.11 execution.
- Final local wheel check passed: 271 application files verified byte-for-byte, metadata and licenses checked, both CLI help entry points and five authenticated/public HTTP expectations verified, clean server shutdown. No wheel distribution or installation into the operator's system.
- Complete staged ZIP build and independent verification passed; repeated builds in the same environment matched SHA-256. All previous managed files retained, including archived Android source. Windows updater execution has not been tested here.
- Ruff and mypy are not installed in this environment; DNS blocked package retrieval. The pinned quality launcher correctly reported missing Ruff instead of skipping silently. CI is configured, but actual lint/type results and dependency resolution are not yet established. Narrow initial lint scope and two strict typed modules are deliberate to avoid unrelated rewrites. No new runtime dependencies.
- Actual GitHub CI, optional SDK combinations, ARM64/Raspberry Pi, Debian installer, hardware, native Kiwix and third-party redistribution checks remain unverified. No 0K work started. 0J remains underway.

## Changed-file groups

- Tooling: `requirements-dev.txt`, `pyproject.toml`, `.github/workflows/openrf-linux.yml`, `tools/check_dev_quality.py`, `tools/sync_release_version.py`, `tools/build_release_zip.py`, `tools/check_release_bundle.py`, `tools/test-openrf-linux.sh`.
- Typing: `openrf/router.py`, `openrf/response_security.py` (annotations/protocol only).
- Version markers: `openrf/__init__.py`, shell fragment and generated index, weather marker, workspace import keys, Electron package/backend/root lockfile, bundle-format example and ZIP manifest.
- Regressions: `tests/release_version.cjs`, `tests/test_release_hardening_v321.py`, release-builder fixtures and current-version asset assertions.
- Documentation: README, changelog, phase 0J, phase 0 roadmap, this validation record.
