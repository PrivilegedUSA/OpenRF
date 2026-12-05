# OpenRF v0.2.341 — final Phase 0N validation

Baseline: cumulative v0.2.340. Third of three planned 0N batches. See [completion assessment](PHASE_0_COMPLETION.md) for the milestone gates and [security notes](PHASE_0G_SECURITY.md) for remaining native isolation requirements.

## Changes

- `openrf/server.py`: redact unregistered API path components, unknown HTTP methods and default parser error text from private HTTP request diagnostics. Registered API domain, known method and numeric status remain available. No authentication, route, response policy, schema or dependency change.
- `tests/test_local_auth.py`: cover missing credentials and cross-site requests with valid credentials across the 283 private exact routes and a resolving concrete path for each of the 58 parameterized routes. Dispatch must not execute; include early POST patterns. Add static alias/traversal rejection and request-log redaction checks using synthetic markers. One witness per declaration is not exhaustive path or input fuzzing.
- New completion assessment and updated documentation navigation, security notes, release checklist, roadmap and synchronized release identifiers. Original expansion roadmap and Android archive are unchanged.

## Local evidence

- Linux x86-64 Python 3.13.5: all 13 authentication regression tests passed, including three new test methods and expanded exact-route coverage. All 12 HTTP-only security and offline vector asset checks passed. The same privacy regression fails against the actual v0.2.340 server and passes against this server. Error text redaction intentionally reduces detail in parser diagnostics.
- Clean wheel verification passed: 271 managed application files matched byte-for-byte, metadata and notices checked, authenticated installed startup, four CLI launches and four expected startup rejections, default/reduced services, credential rotation, offline map assets and integrity after shutdown.
- Actual v0.2.340 source to v0.2.341 upgrade in disposable synthetic data passed: 14 snapshot sections preserved over two restarts, six fixture databases checked per stage. No Windows updater execution.
- Rendered Chromium attempted locally; navigation failed with `ERR_BLOCKED_BY_ADMINISTRATOR`. The HTTP preflight is not a rendered-browser pass. Ruff/mypy checks blocked locally by unavailable pinned tools. Fresh GitHub CI remains required.

- Full Python regression with branch coverage and ResourceWarnings enabled: 1,191 tests passed in 193.286 seconds; no ResourceWarnings reported. Combined coverage 84.45%, statement coverage 87.80%; all five floors passed (local auth 97.94%, response security 100%, restore 86.49%, receiver lifecycle 89.61%). Source/3.11 grammar compilation checks passed for all 389 Python files. All 231 JavaScript regression suites and shared shell/JavaScript syntax checks passed. Twelve release tests, eight Debian synthetic fixture tests, and 116 relative documentation links passed.

## Remaining limitations and acceptance

The final planned Phase 0 development batch is delivered, not an unconditional Phase 0 exit. Real Windows updater rollback and installed browser upgrade, native Electron and Kiwix, actual Debian builds/installations, ARM64/Raspberry Pi, optional hardware/dependency combinations, extended real data workloads, battery and third-party redistribution remain outstanding. The native Kiwix listener remains unauthenticated on loopback; disable managed native Kiwix when that boundary is unacceptable. No comprehensive vulnerability scan, penetration test, native sandbox or full privacy certification is claimed. A local source milestone requires fresh CI and operator acceptance; a public/native/field release has additional gates. Do not resume feature expansion merely because a ZIP was built.
