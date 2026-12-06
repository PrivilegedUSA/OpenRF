# OpenRF v0.2.349 — 0P-G incremental quality checks

Baseline: complete v0.2.348 source archive. This is a focused developer-quality patch, not new feature development. No API paths, database schemas, runtime dependencies, pin versions or coverage floors were removed or relaxed. The expansion roadmap and Android archive are unchanged.

## Scope

- Strict mypy uses Python 3.11 semantics for six first-party modules: `router.py`, `response_security.py`, `local_auth.py`, `request_errors.py`, `static_resources.py`, `survival_tls.py`. The broader Ruff pass derives its explicit file scope from that same configuration, enables `E9,F` and `B006,B008,B017,B023,B025,B030`. The project-wide `E9,F63,F7` baseline is retained; expanding all undefined-name rules or strict typing across the whole repository is deferred until diagnostics can be executed and reviewed.
- Introduce a minimal typed authorization header protocol; type the manifest JSON boundary and duplicate-key callback; type the TLS context factory and replace heterogeneous subprocess kwargs with explicit keyword arguments. No intended security-policy or runtime behavior change. Manifest registration explicitly validates the URL type (JSON object keys are strings).
- Add measured combined statement/branch coverage floors for router (95%), request errors (90%), and static resources (90%). Keep the prior overall and four critical floors. TLS is measured but has no new mandatory threshold because OpenSSL is optional. The added floors are below the measured focused baselines, not based on an arbitrary coverage target.
- Add quality launcher tests for shared scope, strict config, pin mismatch/missing dependencies and fatal tool errors. Extend coverage-gate tests to reject missing or under-covered new modules. Developer documentation describes the incremental policy.

## Local evidence

Environment: Python 3.13.5, Linux, Node 22, actual OpenSSL available for handshake tests. The pinned Ruff and mypy packages are absent; a local pip installation attempt found no available distributions. The real launcher correctly refuses to proceed without the pins. The mock-based launcher tests verify orchestration, not lint/type correctness. The six-module imports were manually inspected for obvious unused imports; an AST name-reference check found no unused-import candidates (not a Ruff substitute). No new suppressions were added.

- 40 focused regression tests: static resources (5), transport policy (7), router (18), HTTP exception boundary (10), all passed under branch coverage. Router 100%, request errors 100%, static resources 93.02%, TLS 97.78% (combined statements/branches, focused run; not total application coverage).
- Quality launcher (3) and coverage/security regression module (20, including the new floor test), passed.
- 398 Python source compilation and best-effort 3.11 grammar checks; API route inventory, generated HTML and synchronized release markers passed. HTTP-only security/offline-map check passed. No rendered browser result inferred.

- All 232 JavaScript suites and 112 first-party/Electron JavaScript syntax checks passed. 12 release regression tests and deterministic disposable archive build passed. Installed wheel (284 files) and default/reduced CLI profile checks passed. Populated-data upgrade from v0.2.348 checked 14 snapshot sections, six SQLite databases per stage and two restarts. 31 local documentation links checked.

- Full branch-instrumented Python discovery: 1,236 tests run in 211.371 seconds, 1,235 passed, one skipped (Landlock unavailable), zero failures/errors. The new coverage-floor guard was added after discovery started and passed in the separately rerun 20-test module. No ResourceWarning text appeared in the run log (not a warnings-as-errors run). All eight coverage gates passed: overall 84.21% (floor 80), auth 97.98% (90), response security 100% (95), restore 86.49% (75), receiver lifecycle 89.61% (85), router 100% (95), request errors 100% (90), static resources 93.02% (90). TLS measured 100% in this environment.

Actual pinned Ruff and strict mypy diagnostics, Python 3.11/3.14 CI, native Kiwix/kernel enforcement, real hotspot and hardware tests remain outstanding. The larger storage, process lifecycle and worker status typing/refactoring, repository-wide lint expansion and domain diagnostic audit remain maintenance tasks rather than claimed completed work.
