# OpenRF v0.3.194 — H5 selected shared hike cache and action synchronization design

Cumulative release from v0.3.193. See [route cache](COMPANION_ROUTE_CACHE.md) and [planned synchronization protocol](COMPANION_ACTION_SYNC.md).

## Local verification

- All 126 focused Python tests passed with no failures or skips: H5/H4/H3/H2 Companion, guest pairing/security/recovery/mobile, recording shutdown, survival TLS, router/domain/tooling and all Community integration groups.
- Eight H5 tests cover strict geometry/metadata/source/revision validation (bounds, segment gaps, booleans, nonfinite/oversized inputs, wrong count/distance, malformed timestamps and unknown fields), real pinned HTTPS revision match, H4 v1 compatibility, separate route consent, fixed event-only path, offline route read without any network, scope and event isolation, one selected route, removal/cancellation/replacement including change or 404 during refresh, 5,000-point two-segment geometry, post-fetch suspension, malformed response, cache expiry/tampering and CLI gates.
- All 356 JavaScript regression scripts passed. 708 managed Python sources compiled and passed best-effort Python 3.11 grammar checks. Generated frontend, canonical version markers, private API inventory, feature register and release history passed.
- Deterministic complete ZIP build and verification performed. Local Python 3.12.16; installed Pillow 13.0.0 is outside the current supported optional range. Pinned Ruff/mypy tools were unavailable locally; the quality command stopped on missing Ruff. Full Python suite, backend coverage, GitHub Python 3.11/3.14 CI, Chromium layout, WSL installation, real RF hardware, native phones and physical LAN acceptance were not rerun.

Reproduce new tests: `python3 -m unittest discover -s tests -p 'test_companion_routes_v194.py' -v`. Comprehensive preflight: `bash tools/test-openrf-linux.sh python3`.

Changed: `openrf/shared_route_revision.py`, `openrf/community_events.py`, `openrf/guest_pairing.py`, `openrf/companion_routes.py`, `openrf/companion_cache.py`, `openrf/companion_trust.py`, `tools/companion_cache.py`, `tests/test_companion_routes_v194.py`, documentation and synchronized version metadata. No new server endpoints, database migration, dependencies, browser changes beyond release markers, native app or automatic write behavior. Route revisions are additive fields on existing authorized guest endpoints. Snapshot remains private plaintext and is always historical offline; read limit of 24 hours does not guarantee physical deletion or immediate revocation. Action synchronization is design only, with the capability remaining false; H6 server RSVP idempotency foundation and native integration remain open.
