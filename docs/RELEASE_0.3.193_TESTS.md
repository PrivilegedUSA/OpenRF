# OpenRF v0.3.193 — H4 offline Companion event snapshot

Cumulative release from v0.3.192. [Cache and explicit synchronization documentation](COMPANION_CACHE.md). Add the read-only reference guest client event-listing operation, a single scoped private schedule cache, and explicit refresh/offline/clear commands. No owner route, migration, dependency, browser UI or native app changes.

## Local verification

- 116 actual focused Python tests passed (H4, H3, H2, pairing/security/recovery/mobile, recording shutdown, router/domain/tooling, and all Community integration groups). The first command had one loader error from an incorrect TLS test module name; the corrected run of H4/H2 and the actual `test_survival_tls_v277` module passed all 15 tests, including two additional TLS tests (118 distinct focused tests, no actual test failures).
- The seven H4 tests exercise real pinned TLS refresh, empty replacement and cancellation, offline reads after server shutdown, IP/participant scoping and changed-port continuity, explicit consent, wrong key/identity, effective grant removal and suspension after fetching, revocation, unavailable transport and malformed data, expiry/clock rollback, bounded Unicode response, file privacy/size and symlinks, interrupted write cleanup, concurrent lock and CLI offline/clear. The event projection excludes check-ins, attendance, RSVP, location geometry, credentials and unrelated fields. A disconnected snapshot cannot establish current authorization.
- All 356 JavaScript regression scripts passed. 705 managed Python sources compiled and passed best-effort Python 3.11 grammar checks; generated frontend, version markers, private API inventory, feature register and release history passed.
- Deterministic complete ZIP build and verification performed. Local Python 3.12.16. Available Pillow 13.0.0 is outside the supported optional range; CI still installs the existing range.
- Pinned Ruff/mypy tools were unavailable locally; the quality command stopped on missing Ruff. The full Python suite, backend coverage, Python 3.11/3.14 GitHub CI, Chromium layout, WSL installation, actual RF hardware, native phones and LAN acceptance were not rerun. Quality configuration unchanged.

Reproduce new tests: `python3 -m unittest discover -s tests -p 'test_companion_cache_v193.py' -v`. Comprehensive CI: `bash tools/test-openrf-linux.sh python3`. Reference cache instructions and warnings: [Companion cache](COMPANION_CACHE.md).

Changed: `openrf/companion_cache.py`, `openrf/companion_trust.py`, `tools/companion_cache.py`, `tests/test_companion_cache_v193.py`, documentation and synchronized version metadata. Reference storage is opt-in private plaintext, one snapshot per dedicated Linux directory; expired unread files may remain until a later operation or clear. Offline route geometry, encrypted native storage, mutation idempotency, and native Companion app/device acceptance remain open.
