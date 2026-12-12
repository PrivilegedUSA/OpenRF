# OpenRF v0.3.125 — Phase 15L

Base v0.3.124. Initial experimental SDK contract and synthetic driver; see [SDK guide](PLUGIN_SDK.md) and [platform plan](PLATFORM_IMPROVEMENTS.md). Existing adapters, routes, schemas, updater and local data unchanged. No third-party executable plugin runtime or hardware access.

## Validation

- Baseline v0.3.124 validated by the complete release verifier (1,730 entries).
- Final focused SDK suite: 10/10 passed; malformed, oversized, duplicate, unsupported and spoofed descriptors, explicit consent, no-I/O inventory and fixture, finite sample budget, session independence and cleanup on exceptions. Developer example produced three explicitly DEMO-labelled counter samples, then closed.
- Existing expansion/optional-feature integration suite: 17/17 passed, including authenticated hardware manager route and fail-closed unauthorized requests. Final focused suites rerun after the exact-integer version allowlist hardening.
- All 313 JavaScript regression suites, shell and application JavaScript syntax checks passed. Existing frontend inventory regression includes accepted metadata and refusal to advertise SDK with invalid hardware access state.
- Synthetic upgrade from 0.3.124 passed: 14 snapshot sections, six SQLite databases per stage and two verified restarts. No Windows updater execution.
- Isolated Chromium Hardware connection overview: all 12 combinations of 1280x800, 1920x1080 and 390x700 across four themes passed; new text and panel bounds checked with simulated report, no live hardware or full authenticated browser exercise.
- 593 Python sources compile and pass best-effort Python 3.11 grammar checks; generated HTML, appearance CSS, release identifiers, route inventory, 394 release records and 1,531 local documentation links checked. Runtime interpreter Python 3.13.5; pinned Ruff/mypy checks unavailable (Ruff not installed).
- Offline wheel build, 388 byte-matched package files, metadata/licenses, installed authenticated loopback startup and default/reduced CLI checks passed against final implementation.
- Full Python regression: 1,819 tests, 1,816 passed, 3 skipped, zero failures/errors (318.169 seconds). Started before final focused allowlist/test refinements; final 10 SDK and 17 expansion/optional-feature tests separately passed on final code. No second complete run.
- Deterministic release packaging and complete ZIP manifest/CRC checks passed; 1,734 entries, all 1,730 entries from v0.3.124 retained. No updater, data, Git metadata or credentials bundled.

## Limits

The SDK is a source-level developer fixture, not a sandbox or authorization mechanism for arbitrary code. Physical hardware, native Windows installation, GitHub CI, full authenticated browser and independent security review remain unverified. Next: 15M unified offline readiness.
